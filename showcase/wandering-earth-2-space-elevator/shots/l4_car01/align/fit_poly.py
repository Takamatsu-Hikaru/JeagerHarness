import json, math
import numpy as np, cv2
from scipy.optimize import differential_evolution, minimize
from scipy.spatial.transform import Rotation as Rot

keys={k['f']:k for k in json.load(open('shots/l4_car01/sfm/keys_0.json'))}
def cam_R(k): return Rot.from_euler('xyz',k['rot'],degrees=True).as_matrix()
W,H=1280,564; lens=52.45; sensor=36.0
POLYS={
 2216:[(20,410),(180,330),(520,262),(820,275),(1060,320),(1280,360),(1280,564),(0,564)],
 2226:[(0,210),(300,175),(700,160),(1000,185),(1280,215),(1280,564),(0,564)],
 2250:[(40,300),(280,190),(700,145),(960,195),(1280,300),(1280,564),(40,564)],
 2286:[(90,330),(300,240),(700,200),(1000,220),(1260,300),(1240,470),(900,520),(300,500),(60,430)],
 2300:[(330,30),(700,0),(1280,0),(1280,180),(1150,300),(900,340),(600,300),(360,220)],
}
# nearest keyed frames
frames=sorted(POLYS)
cam={}
for f in frames:
    kk=keys[min(keys,key=lambda q:abs(q-f))]; cam[f]=(cam_R(kk),np.array(kk['loc']))
mask={}; dt={}
for f,poly in POLYS.items():
    m=np.zeros((H,W),np.uint8); cv2.fillPoly(m,[np.array(poly,np.int32)],255)
    mask[f]=m; dt[f]=cv2.distanceTransform(255-m,cv2.DIST_L2,5)
car=np.load('shots/l4_car01/align/car_verts.npy')
rng=np.random.default_rng(7); car=car[rng.choice(len(car),2500,replace=False)]
CARPTS=car
def project(P,R,loc):
    v=(P-loc)@R; depth=-v[:,2]
    tx=lens/(sensor/2); ty=lens/(sensor/2*(H/W))
    px=W/2+(W/2)*(v[:,0]/np.maximum(depth,1e-6))*tx
    py=H/2-(H/2)*(v[:,1]/np.maximum(depth,1e-6))*ty
    return px,py,depth
def unpack(p): return p[0], Rot.from_rotvec(p[1:4]).as_matrix(), p[4:7]
def loss(p, verbose=False):
    s,R,t=unpack(p)
    if s<0.2 or s>2.0: return 1e6
    tot=0.0; parts=[]
    for f in frames:
        Rc,loc=cam[f]
        P=s*(CARPTS@R.T)+t
        px,py,dep=project(P,Rc,loc)
        vis=dep>0
        xi=np.clip(px.astype(int),0,W-1); yi=np.clip(py.astype(int),0,H-1)
        inside=(mask[f][yi,xi]>0)&vis
        outside=~inside
        d=dt[f][yi,xi]
        l_out=np.sum(np.minimum(d,80.0)[outside])/len(CARPTS)
        # bbox match
        if inside.sum()>10:
            x0,x1=px[inside].min(),px[inside].max(); y0,y1=py[inside].min(),py[inside].max()
        else:
            x0=x1=y0=y1=0
        my,mx=np.where(mask[f]>0)
        bw=(mx.max()-mx.min()); bh=(my.max()-my.min())
        cbw=(x1-x0); cbh=(y1-y0)
        l_box=(abs(cbw-bw)/bw + abs(cbh-bh)/bh)*40.0
        # coverage of polygon: fraction of car points inside (should be high)
        l_cov=(1.0-inside.sum()/max(vis.sum(),1))*120.0
        parts.append(l_out*0.6+l_box+l_cov)
    up=R@np.array([0,0,1.0]); l_up=(1.0-up[2])*300.0
    val=sum(parts)/len(parts)+l_up
    if verbose: print(f, parts, l_up)
    return val
c=json.load(open('shots/l4_car01/align/fit_side.json'))
R0=np.array(c['R']); s0=c['scale']; t0=np.array(c['t'])
p0=np.concatenate([[s0],Rot.from_matrix(R0).as_rotvec(),t0])
print('init loss',loss(p0))
bounds=[(0.35,1.3),(-3.2,3.2),(-3.2,3.2),(-3.2,3.2),(-300,300),(-300,300),(-300,300)]
res=differential_evolution(loss,bounds,x0=p0,popsize=18,maxiter=120,tol=0.002,seed=3,polish=True,workers=1)
print('de',res.fun,res.x.round(3))
r=minimize(loss,res.x,method='Nelder-Mead',options={'maxiter':4000,'xatol':1e-4,'fatol':1e-4})
print('nm',r.fun,r.x.round(3))
s,R,t=unpack(r.x)
print('scale',s,'euler xyz',Rot.from_matrix(R).as_euler('xyz',degrees=True).round(2),'t',t.round(2))
print('up',(R@np.array([0,0,1.0])).round(3))
loss(r.x,verbose=True)
json.dump({'scale':float(s),'R':R.tolist(),'euler_b':Rot.from_matrix(R).as_euler('xyz',degrees=True).tolist(),'t':t.tolist(),'loss':float(r.fun)},open('shots/l4_car01/align/fit_poly.json','w'),indent=1)
