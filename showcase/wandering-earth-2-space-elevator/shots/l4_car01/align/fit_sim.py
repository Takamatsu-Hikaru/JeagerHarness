import sys, json, math
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Rot

# observations: (frame, car_point, pixel)
OBS = [
 (2285, (13.6,15.19,2.5),   (750,420)),
 (2285, (0.0,15.26,1.25),   (930,430)),
 (2285, (36.87,17.2,8.98),  (447,362)),
 (2300, (13.6,15.19,2.5),   (635,139)),
 (2300, (0.0,15.26,1.25),   (806,129)),
 (2300, (36.87,17.2,8.98),  (401,75)),
 (2295, (13.6,15.19,2.5),   (665,240)),
 (2295, (0.0,15.26,1.25),   (845,247)),
 (2295, (36.87,17.2,8.98),  (445,110)),
]
keys={k['f']:k for k in json.load(open('shots/l4_car01/sfm/keys_0.json'))}
def knear(f): return keys[min(keys,key=lambda q:abs(q-f))]
def cam_R(k): return Rot.from_euler('XYZ',k['rot'],degrees=True).as_matrix()  # wrong convention maybe
# Use Blender-convention R = Rz@Ry@Rx
def cam_Rb(k):
    rx,ry,rz=[math.radians(v) for v in k['rot']]
    Rx=np.array([[1,0,0],[0,math.cos(rx),-math.sin(rx)],[0,math.sin(rx),math.cos(rx)]])
    Ry=np.array([[math.cos(ry),0,math.sin(ry)],[0,1,0],[-math.sin(ry),0,math.cos(ry)]])
    Rz=np.array([[math.cos(rz),-math.sin(rz),0],[math.sin(rz),math.cos(rz),0],[0,0,1]])
    return Rz@Ry@Rx
W,H=1280,564; lens=52.45; sensor=36.0
def project(P,R,loc):
    v=R.T@(P-loc)  # camera coords, x right y up z back? Blender cam looks -Z, +Y up
    depth=-v[2]
    if depth<=0: return None
    tx=lens/(sensor/2); ty=lens/(sensor/2*(H/W))
    px=W/2 + (W/2)*(v[0]/depth)/tx
    py=H/2 - (H/2)*(v[1]/depth)/ty
    return np.array([px,py])
# verify camera convention against sr.proj for one point later

def make_R(rv): return Rot.from_rotvec(rv).as_matrix()
def unpack(p):
    s=p[0]; rv=p[1:4]; t=p[4:7]
    return s,make_R(rv),t
def resid(p):
    s,R,t=unpack(p); out=[]
    for f,cp,px in OBS:
        k=knear(f); P=s*(R@np.array(cp))+t
        pr=project(P, cam_Rb(k), np.array(k['loc']))
        if pr is None: out += [500,500]
        else: out += list(pr-np.array(px))
    return np.array(out)

# init from candidate 2
c=json.load(open('shots/l4_car01/align/candidates.json'))[2]
R0=np.array(c['R']); s0=c['scale']; t0=np.array(c['t'])
p0=np.concatenate([[s0], Rot.from_matrix(R0).as_rotvec(), t0])
print('init resid', np.sqrt(np.mean(resid(p0)**2)))
r=least_squares(resid,p0,method='lm',xtol=1e-12,ftol=1e-12,max_nfev=20000)
print('fit rmse px', np.sqrt(np.mean(r.fun**2)), 'cost', r.cost)
s,R,t=unpack(r.x)
print('scale',s,'t',t.round(3))
print('R',R.round(4).tolist())
print('euler XYZ deg', np.degrees(Rot.from_matrix(R).as_euler('XYZ')).round(2))
json.dump({'scale':float(s),'R':R.tolist(),'t':t.tolist(),'rmse':float(np.sqrt(np.mean(r.fun**2)))}, open('shots/l4_car01/align/car2sfm_fit.json','w'), indent=1)
for f,cp,px in OBS:
    k=knear(f); P=s*(R@np.array(cp))+t
    pr=project(P,cam_Rb(k),np.array(k['loc']))
    print(f, 'obs',px,'proj',None if pr is None else pr.round(1))
