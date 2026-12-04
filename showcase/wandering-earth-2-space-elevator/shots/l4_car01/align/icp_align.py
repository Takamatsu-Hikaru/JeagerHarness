import numpy as np, json, itertools
from scipy.spatial import cKDTree

def read_points(path):
    with open(path,'rb') as s:
        h=[]
        for line in s:
            h.append(line.decode('ascii').strip())
            if h[-1]=='end_header': break
        n=int(h[2].split()[-1])
        return np.fromfile(s,dtype=[("xyz","<f4",(3,)),("rgb","u1",(3,))])["xyz"].astype(float)

car = np.load('shots/l4_car01/align/car_verts.npy')
# subsample car uniformly-ish
rng=np.random.default_rng(0)
idx=rng.choice(len(car), 12000, replace=False)
C=car[idx]
S=read_points('shots/l4_car01/sfm/points_0.ply')
# drop extreme outliers by distance from median
med=np.median(S,0)
d=np.linalg.norm(S-med,axis=1)
S=S[d < np.percentile(d,97)]
print('S',S.shape)

def umeyama(src,dst,w=None):
    # returns s,R,t s.t. dst ~= s*R@src+t
    if w is None: w=np.ones(len(src))
    sw=w.sum()
    mu_s=(src*w[:,None]).sum(0)/sw; mu_d=(dst*w[:,None]).sum(0)/sw
    a=src-mu_s; b=dst-mu_d
    cov=(b*w[:,None]).T@a/sw
    U,D,Vt=np.linalg.svd(cov)
    S_=np.eye(3)
    if np.linalg.det(U)*np.linalg.det(Vt)<0: S_[2,2]=-1
    R=U@S_@Vt
    var=(w*(a**2).sum(1)).sum()/sw
    s=np.trace(np.diag(D)@S_)/var
    t=mu_d-s*R@mu_s
    return s,R,t

def score(s,R,r,t):
    P=(s*(R@C.T).T)+t  # note use car sampled
    tree=cKDTree(r)
    d,_=tree.query(P)
    return np.percentile(d,60), np.mean(np.sort(d)[:int(len(d)*0.7)])

treeS=cKDTree(S)
# init candidates: PCA axes permutations
def pca(p):
    c=p.mean(0); q=p-c; w,v=np.linalg.eigh(q.T@q/len(q))
    return c, v[:, ::-1]  # columns largest first
cs,vs=pca(C); cp,vp=pca(S)
best=None
results=[]
for perm in itertools.permutations(range(3)):
    for signs in itertools.product([1,-1],repeat=3):
        V=vp[:,list(perm)]@np.diag(signs)
        R=V@vs.T
        if np.linalg.det(R)<0: continue
        # scale from sd ratio
        s=np.sqrt((np.var(S,0).sum())/(np.var(C,0).sum()))
        t=cp-s*R@cs
        for _ in range(3):
            P=(s*(R@C.T).T)+t
            d,ii=treeS.query(P)
            keep=d<np.percentile(d,70)
            s,R,t=umeyama(C[keep].T, S[ii[keep]].T)
        P=(s*(R@C.T).T)+t
        d,_=treeS.query(P)
        sc=np.mean(np.sort(d)[:int(len(d)*0.7)])
        results.append((sc,s,R,t))
results.sort(key=lambda x:x[0])
for sc,s,R,t in results[:5]:
    print('score',round(sc,2),'scale',round(s,3),'det',round(np.linalg.det(R),2))
np.save('shots/l4_car01/align/icp_best.npz', np.array([results[0][1]]))
json.dump({'scale':float(results[0][1]),'R':results[0][2].tolist(),'t':results[0][3].tolist()}, open('shots/l4_car01/align/car2sfm.json','w'), indent=1)
