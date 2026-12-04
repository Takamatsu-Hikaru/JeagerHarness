import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as R
W,H=1280,564
PADX,PADY,ZPAD=11.4,12.8,13.95
pts=[
 (( PADX, PADY, ZPAD),(323,157),1.0),
 (( PADX,-PADY, ZPAD),(570,13),1.0),
 ((-PADX,-PADY, ZPAD),(717,180),1.0),
 ((-PADX, PADY, ZPAD),(440,370),1.0),
 ((-40,-13.6,13.0),(913,313),0.7),   # pod C fan (film)
]
P=np.array([p for p,_,_ in pts]); Q=np.array([q for _,q,_ in pts],float); Wt=np.array([w for _,_,w in pts])
def project(p):
    C=p[:3]; Rm=R.from_rotvec(p[3:6]).as_matrix(); f=p[6]
    pc=(Rm@(P-C).T).T
    return np.c_[f*(pc[:,0]/-pc[:,2])+W/2, -f*(pc[:,1]/-pc[:,2])+H/2]
def resid(p):
    r=project(p)-Q
    return (r*np.sqrt(Wt)[:,None]).ravel()
C0=np.array([-95.635,15.17,110.044]); f0=51.3905/36*W
rm0=R.from_euler('xyz',[11.262,39.297,127.041],degrees=True).as_matrix()  # world->cam (from fit)
rv0=R.from_matrix(rm0).as_rotvec()
sol=least_squares(resid,np.r_[C0,rv0,f0],max_nfev=50000,xtol=1e-14,ftol=1e-14)
p=sol.x
print('rms',np.sqrt(np.mean(resid(p)**2)),'lens',p[6]/W*36)
print('C',p[:3].round(2))
print('cam->world euler',R.from_matrix(R.from_rotvec(p[3:6]).as_matrix()).inv().as_euler('xyz',degrees=True).round(4))
for (pt,q,w),pp in zip(pts,project(p)):
    print(pt,q,pp.round(1),'%.1f'%np.linalg.norm(pp-q))
