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
car=np.load('shots/l4_car01/align/car_verts.npy'); rng=np.random.default_rng(0)
C=car[rng.choice(len(car),12000,replace=False)]
S=read_points('shots/l4_car01/sfm/points_1.ply')
def umeyama(src,dst):
    mu_s=src.mean(0); mu_d=dst.mean(0); a=src-mu_s; b=dst-mu_d
    cov=b.T@a/len(src); U,D,Vt=np.linalg.svd(cov); Sm=np.eye(3)
    if np.linalg.det(U)*np.linalg.det(Vt)<0: Sm[2,2]=-1
    R=U@Sm@Vt; s=np.trace(np.diag(D)@Sm)/((a**2).sum()/len(src)); t=mu_d-s*R@mu_s
    return s,R,t
def pca(p):
    c=p.mean(0); q=p-c; w,v=np.linalg.eigh(q.T@q/len(q)); return c,v[:,::-1]
cs,vs=pca(C); cp,vp=pca(S); tree=cKDTree(S)
res=[]
for perm in itertools.permutations(range(3)):
    for signs in itertools.product([1,-1],repeat=3):
        V=vp[:,list(perm)]@np.diag(signs); R=V@vs.T
        if np.linalg.det(R)<0: continue
        s=np.sqrt(np.var(S,0).sum()/np.var(C,0).sum()); t=cp-s*R@cs
        for _ in range(6):
            P=(s*(R@C.T).T)+t; dd,ii=tree.query(P); keep=dd<np.percentile(dd,65)
            s,R,t=umeyama(C[keep],S[ii[keep]])
        P=(s*(R@C.T).T)+t; dd,_=tree.query(P)
        res.append((np.mean(np.sort(dd)[:int(len(dd)*0.7)]),s,R,t))
res.sort(key=lambda x:x[0])
for a in res[:6]: print('score',round(a[0],2),'scale',round(a[1],3),'t',a[3].round(1))
json.dump([{'score':float(a),'scale':float(b),'R':c.tolist(),'t':d.tolist()} for a,b,c,d in res[:8]], open('shots/l4_car01/align/candidates_m1.json','w'))
