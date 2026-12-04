import numpy as np
from scipy.spatial.transform import Rotation as R
W,H=1280,564
C=np.array([-95.635,15.17,110.044])
Rm=R.from_euler('xyz',[11.262,39.297,127.041],degrees=True).as_matrix()
f=51.3905/36*W
# camera center: x right, y up, z back; ray dir world = R^T @ (dx,dy,-1)
Rinv=Rm.T
def ground(px,py,z0):
    d=np.array([(px-W/2)/f,(H/2-py)/f,-1.0])
    dw=Rinv@d
    t=(C[2]-z0)/-dw[2] if dw[2]<0 else None
    P=C+dw*t
    return P, t
for z0 in (-250,-450,-800):
    print('=== ground z',z0)
    for name,(px,py) in {'top-left':(20,20),'top-right':(1260,20),'bottom-left':(60,540),'bottom-right':(1220,540),'left-mid':(30,300),'right-mid':(1250,300),'bottom-center':(640,540),'below-car':(640,470)}.items():
        P,t=ground(px,py,z0)
        print('%-13s'%name, 'world xy=(%.0f,%.0f)'%(P[0],P[1]),'dist from C=%.0f'%np.linalg.norm(P-C))
