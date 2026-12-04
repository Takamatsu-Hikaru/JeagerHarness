import numpy as np
from scipy.spatial.transform import Rotation as R
W,H=1280,564
C=np.array([-95.635,15.17,110.044])
rv=R.from_euler('xyz',[11.262,39.297,127.041],degrees=True).as_rotvec()
f=51.3905/36*W
Rm=R.from_rotvec(rv).as_matrix()
def proj(P):
    P=np.atleast_2d(np.array(P,float))
    pc=(Rm@(P-C).T).T
    z=-pc[:,2]
    u=f*(pc[:,0]/z)+W/2; v=-f*(pc[:,1]/z)+H/2
    return np.c_[u,v,z]
# car landmarks world (asset coords, shifted z+0.95 already for pad; other numbers pre-shift -> +0.95)
pts={
 'pad_c':(0,0,13.95),
 'sleeveA':(27.2,10.8,2.8+9.0+0.95),  # height above pod top? SLEEVE z above? rough
 'podA_top':(32,11,10.6+0.95),
 'podB_top':(-32,11,10.6+0.95),
 'podC_top':(-32,-11,10.6+0.95),
 'podD_top':(32,-11,10.6+0.95),
 'nose_X':(43.2,0,0),
 'tail_X':(-43.2,0,0),
 'glazing':(-26,0,10),
 'under':(0,0,-15),
}
for k,p in pts.items():
    uv=proj(p)[0]
    print('%-10s'%k, p, '->', uv.round(0))
