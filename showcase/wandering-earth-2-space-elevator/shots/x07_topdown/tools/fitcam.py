import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as R

W,H=1280,564
sensor=36.0
PADX,PADY,ZPAD=11.4,12.8,13.95
pts=[
 (( PADX, PADY, ZPAD),(323,157)),
 (( PADX,-PADY, ZPAD),(570,13)),
 ((-PADX,-PADY, ZPAD),(717,180)),
 ((-PADX, PADY, ZPAD),(440,370)),
 ((14.8, 16-0.6*(9.0-7.4), 9.95),(253,213)),   # side_py.UEG
 ((-15.0,16-0.6*(9.05-7.4),10.0),(377,453)),   # side_py.n02
]
P=np.array([p for p,_ in pts]); Q=np.array([q for _,q in pts],float)

def project(params):
    C=params[:3]; rv=params[3:6]; f=params[6]
    Rm=R.from_rotvec(rv).as_matrix()   # world->cam rotation
    pc=(Rm@(P-C).T).T
    u=f*(pc[:,0]/-pc[:,2])+W/2
    v=-f*(pc[:,1]/-pc[:,2])+H/2
    return np.c_[u,v]

def resid(params):
    return (project(params)-Q).ravel()

# init from known pnp cam 870
C0=np.array([-110.7,15.4,124.7])
# camera forward should point toward car
fwd=np.array([-2.39,-6.79,-1.07])-C0; fwd/=np.linalg.norm(fwd)
# build R with -Z = fwd, Y up approx world Z projected
zax=-fwd
xax=np.cross(np.array([0,0,1.0]),zax); xax/=np.linalg.norm(xax)
yax=np.cross(zax,xax)
Rm=np.stack([xax,yax,zax])   # rows
rv=R.from_matrix(Rm).as_rotvec()
f0=59.53/36*W
p0=np.r_[C0,rv,f0]
sol=least_squares(resid,p0,method='trf',max_nfev=20000,xtol=1e-12,ftol=1e-12)
p=sol.x
print('cost',sol.cost,'rms',np.sqrt(np.mean(resid(p)**2)))
print('C',p[:3].round(3))
rm=R.from_rotvec(p[3:6]).as_matrix()
print('euler XYZ deg', (R.from_matrix(rm).as_euler('xyz',degrees=True)).round(3))
print('fwd',rm[2].round(4),'up',-rm[1].round(4))
print('lens',p[6]/W*36)
pr=project(p)
for (pt,q),pp in zip(pts,pr):
    print(pt,q,pp.round(1),np.linalg.norm(pp-q).round(1))
# what 3d anchors project where (pad.n02 etc)
extra={'pad.n02':(0.5,-1.5,ZPAD),'pad.UEG':(1.8,7.0,ZPAD),
       'emblem':(2.4,-9.6,ZPAD)}
PC=np.array(list(extra.values()))
Rm2=rm; C=p[:3]; f=p[6]
pc=(Rm2@(PC-C).T).T
u=f*(pc[:,0]/-pc[:,2])+W/2; v=-f*(pc[:,1]/-pc[:,2])+H/2
for k,(a,b) in zip(extra,zip(u,v)): print(k,(round(a),round(b)))
