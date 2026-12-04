import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as R
W,H=1280,564; f=54.223/36*W
C=np.array([-110.64,21.41,125.04])
Rw=R.from_euler('xyz',[38.118,14.916,-122.36],degrees=True).as_matrix()  # cam->world
Rinv=Rw.T
PADX,PADY,ZPAD=11.4,12.8,13.95
P=np.array([(PADX,PADY,ZPAD),(PADX,-PADY,ZPAD),(-PADX,-PADY,ZPAD),(-PADX,PADY,ZPAD)])
Q=np.array([(323,157),(570,13),(717,180),(440,370)],float)
FAN=np.array([-40,-13.6,13.5]); QF=np.array([922,340.0])
def apply(p, pts):
    # car transform: yaw about Z, uniform scale, translation
    yaw,s,tx,ty,tz = p
    Rz=R.from_euler('z',yaw,degrees=True).as_matrix()
    return (Rz@(pts.T*s)).T + np.array([tx,ty,tz])
def proj(pts):
    pc=(Rinv@(pts-C).T).T; z=-pc[:,2]
    return np.c_[f*pc[:,0]/z+W/2, -f*pc[:,1]/z+H/2]
def resid(p):
    r1=(proj(apply(p,P))-Q).ravel()
    r2=(proj(apply(p,FAN.reshape(1,3)))-QF).ravel()*0.7
    return np.r_[r1,r2]
sol=least_squares(resid,[0,1,0,0,0],bounds=([-8,0.85,-8,-8,-8],[8,1.15,8,8,8]),max_nfev=20000,xtol=1e-14,ftol=1e-14)
p=sol.x
print('yaw %.2f scale %.3f trans %s rms %.1f'%(p[0],p[1],p[2:].round(2),np.sqrt(np.mean(resid(p)**2))))
pp=proj(apply(p,P)); 
for a,b in zip(pp,Q): print('pad',b,a.round(1),np.linalg.norm(a-b).round(1))
print('fan',QF,proj(apply(p,FAN.reshape(1,3)))[0].round(1))
