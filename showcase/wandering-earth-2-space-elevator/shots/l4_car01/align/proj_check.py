import numpy as np, json, math
from PIL import Image, ImageDraw
from scipy.spatial.transform import Rotation as Rot

def read_points(path):
    with open(path,'rb') as s:
        h=[]
        for line in s:
            h.append(line.decode('ascii').strip())
            if h[-1]=='end_header': break
        n=int(h[2].split()[-1])
        return np.fromfile(s,dtype=[("xyz","<f4",(3,)),("rgb","u1",(3,))])["xyz"].astype(float)
keys={k['f']:k for k in json.load(open('shots/l4_car01/sfm/keys_0.json'))}
car=np.load('shots/l4_car01/align/car_verts.npy')
rng=np.random.default_rng(1); car=car[rng.choice(len(car),4000,replace=False)]

def euler_xyz_deg(r):
    # Blender euler XYZ: R = Rz @ Ry @ Rx
    return Rot.from_euler('XYZ', r, degrees=True).as_matrix()

def project(P, loc, Reul, lens=52.45, sensor=36.0, W=1280, H=564):
    R=euler_xyz_deg(Reul)
    v=(P-loc)@R  # world->camera: R^T (P-loc)
    depth=-v[:,2]
    tx=(lens/(sensor/2))
    ty=(lens/(sensor/2*(H/W)))
    px=W/2 + (W/2)*(v[:,0]/np.maximum(depth,1e-9))/tx
    py=H/2 - (H/2)*(v[:,1]/np.maximum(depth,1e-9))/ty
    return px,py,depth

def load_tr(path):
    d=json.load(open(path)); return d['scale'],np.array(d['R']),np.array(d['t'])

cands=json.load(open('shots/l4_car01/align/candidates.json')) if False else None
# recompute candidates by rerunning ICP quickly
import itertools
from scipy.spatial import cKDTree
S=read_points('shots/l4_car01/sfm/points_0.ply')
med=np.median(S,0); d=np.linalg.norm(S-med,axis=1); S=S[d<np.percentile(d,97)]
def umeyama(src,dst):
    mu_s=src.mean(0); mu_d=dst.mean(0)
    a=src-mu_s; b=dst-mu_d
    cov=b.T@a/len(src)
    U,D,Vt=np.linalg.svd(cov); Sm=np.eye(3)
    if np.linalg.det(U)*np.linalg.det(Vt)<0: Sm[2,2]=-1
    R=U@Sm@Vt
    s=np.trace(np.diag(D)@Sm)/((a**2).sum()/len(src))
    t=mu_d-s*R@mu_s
    return s,R,t
def pca(p):
    c=p.mean(0); q=p-c; w,v=np.linalg.eigh(q.T@q/len(q)); return c,v[:,::-1]
cs,vs=pca(car); cp,vp=pca(S); tree=cKDTree(S)
results=[]
for perm in itertools.permutations(range(3)):
    for signs in itertools.product([1,-1],repeat=3):
        V=vp[:,list(perm)]@np.diag(signs); R=V@vs.T
        if np.linalg.det(R)<0: continue
        s=np.sqrt(np.var(S,0).sum()/np.var(car,0).sum()); t=cp-s*R@cs
        for _ in range(6):
            P=(s*(R@car.T).T)+t
            dd,ii=tree.query(P); keep=dd<np.percentile(dd,65)
            s,R,t=umeyama(car[keep], S[ii[keep]])
        P=(s*(R@car.T).T)+t
        dd,_=tree.query(P); sc=np.mean(np.sort(dd)[:int(len(dd)*0.7)])
        results.append((sc,s,R,t))
results.sort(key=lambda x:x[0])
json.dump([{'score':float(a),'scale':float(b),'R':c.tolist(),'t':d.tolist()} for a,b,c,d in results[:8]], open('shots/l4_car01/align/candidates.json','w'))
frames=[2200,2222,2250,2266,2285,2305]
W,H=1280,564
for ci,(sc,s,R,t) in enumerate(results[:8]):
    sheet=Image.new('RGB',(W, H*len(frames)//2), (10,10,10))
    for k,f in enumerate(frames[:4]):
        im=Image.open(f'shots/l4_car01/ref/{f:04d}.jpg').convert('RGB')
        dr=ImageDraw.Draw(im)
        Ps=(s*(R@car.T).T)+t
        kk=keys[min(keys,key=lambda q:abs(q-f))]
        px,py,dep=project(Ps, np.array(kk['loc']), kk['rot'])
        ok=(dep>0)&(px>=0)&(px<W)&(py>=0)&(py<H)
        for x,y,dd in zip(px[ok],py[ok],dep[ok]):
            c=int(np.clip(1-dd/120,0.2,1)*255)
            dr.ellipse((x-1,y-1,x+1,y+1),fill=(c,255-c//2,50))
        dr.text((10,10),f'cand {ci} f{f} score {sc:.2f}',fill=(255,255,0))
        sheet.paste(im,( (k%2)*W//2, (k//2)*H//2 ))
    # scale sheet to half
    sheet=sheet.resize((W, H*len(frames)//2//2*1))
    sheet.save(f'shots/l4_car01/align/proj_cand{ci}.jpg',quality=85)
print('done')
