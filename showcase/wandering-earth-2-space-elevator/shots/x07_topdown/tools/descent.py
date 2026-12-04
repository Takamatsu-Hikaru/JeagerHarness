import numpy as np
from scipy.spatial.transform import Rotation as R
W,H=1280,564
C=np.array([-95.635,15.17,110.044])
Rm=R.from_euler('xyz',[11.262,39.297,127.041],degrees=True).as_matrix()
f=51.3905/36*W
Rinv=Rm.T
def unproj(px,py,z0):
    d=np.array([(px-W/2)/f,(H/2-py)/f,-1.0]); dw=Rinv@d
    t=(C[2]-z0)/-dw[2]; return C+dw*t
def proj(P):
    pc=Rm@(P-C); z=-pc[2]; return np.array([f*pc[0]/z+W/2,-f*pc[1]/z+H/2])
# deck: at 829 top face position -> treat top face z0, move down v per frame
for z0 in (-80,-120,-160,-250):
    P=unproj(959,19,z0)
    # find v such that image at 838 (9 frames later) = (899,98)
    best=None
    for v in np.arange(0.2,12,0.05):
        q=proj(P+np.array([0,0,-v*9]))
        e=np.linalg.norm(q-[899,98])
        if best is None or e<best[0]: best=(e,v,q)
    print('deck z0',z0,'best v %.2f m/frame err %.1f px ->'%best[1::2] if False else ('deck z0 %d best v %.2f err %.1f q %s'%(z0,best[1],best[0],best[2].round(0))))
# island: 856 (950,120) -> 928 as function of depth and v
for z0 in (-400,-800,-1500):
    P=unproj(950,120,z0)
    for v in (0.3,0.6,1.0,2.0):
        q=proj(P+np.array([0,0,-v*72]))
        print('island z0 %d v %.1f (72f) -> %s  start %s'%(z0,v,q.round(0),proj(P).round(0)))
