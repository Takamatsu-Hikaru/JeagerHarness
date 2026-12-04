import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as R
W,H=1280,564
pts=[
 (( 11.4, 12.8, 13.95),(323,157)),
 (( 11.4,-12.8, 13.95),(570,13)),
 ((-11.4,-12.8, 13.95),(717,180)),
 ((-11.4, 12.8, 13.95),(440,370)),
 ((-40,-13.6,13.5),(922,340)),
 ((27.2,10.8,20.55),(216,-7)),
]
P=np.array([p for p,_ in pts]); Q=np.array([q for _,q in pts],float)
C0=np.array([-95.635,15.17,110.044])
rm0=R.from_euler('xyz',[11.262,39.297,127.041],degrees=True).as_matrix()   # world->cam
rv0=R.from_matrix(rm0).as_rotvec(); f0=51.3905/36*W
def project(p):
    C=p[:3]; Rm=R.from_rotvec(p[3:6]).as_matrix(); f=p[6]
    pc=(Rm@(P-C).T).T
    return np.c_[f*(pc[:,0]/-pc[:,2])+W/2, -f*(pc[:,1]/-pc[:,2])+H/2]
def resid(p):
    return (project(p)-Q).ravel()
lo=np.r_[C0-15, rv0-0.25, f0*0.8]; hi=np.r_[C0+15, rv0+0.25, f0*1.2]
sol=least_squares(resid,np.r_[C0,rv0,f0],bounds=(lo,hi),max_nfev=20000,xtol=1e-14,ftol=1e-14)
p=sol.x
print('rms',np.sqrt(np.mean(resid(p)**2)),'lens',p[6]/W*36)
print('C',p[:3].round(2),'euler cam->world',R.from_matrix(R.from_rotvec(p[3:6]).as_matrix()).inv().as_euler('xyz',degrees=True).round(3))
for (pt,q),pp in zip(pts,project(p)):
    print(pt,q,pp.round(1),'%.1f'%np.linalg.norm(pp-q))
