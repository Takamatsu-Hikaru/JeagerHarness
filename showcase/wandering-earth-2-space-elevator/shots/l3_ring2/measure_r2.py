"""Recover the two ring planes from traced joints in multiple solved views."""
from pathlib import Path
import json
import cv2
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.optimize import least_squares

D = Path(__file__).resolve().parent
FP = 52.331654070113345 * 1280 / 36
KEY = {k['f']:k for k in json.loads((D/'sfm/dense_0.json').read_text())}
def pose(f):
    k=KEY[f]
    return np.asarray(k['loc']),Rotation.from_euler('xyz',k['rot'],degrees=True).as_matrix()
def image(f):
    return cv2.imread(str(D/'ref'/f'{f}.jpg'),0)
def project(f,P):
    C,R=pose(f);p=(np.asarray(P)-C)@R
    return np.array([640-FP*p[0]/p[2],282+FP*p[1]/p[2]])

# Independent solves meet at 2036/37. Register orientation and translation using
# the local camera velocities on each side. This also prevents a shutter spike.
C1,R1=pose(2036);C2,R2=pose(2037)
C3,R3=pose(2038);C0,R0=pose(2035)
rot=R2 @ R1.T
scale=np.linalg.norm(C3-C2)/np.linalg.norm(C1-C0)
for f in range(1980,2037):
    c,r=pose(f); KEY[f]['loc']=(C2-(C3-C2)+scale*rot@(c-C1)).tolist()
    KEY[f]['rot']=Rotation.from_matrix(rot@r).as_euler('xyz',degrees=True).tolist()
# Preserve true flow where the endpoint camera solver lost the full background.
# Extrapolate the median last 5 steps of the tracked trajectory in translation.
v=(pose(2114)[0]-pose(2109)[0])/5
omega=Rotation.from_matrix(pose(2114)[1]@pose(2109)[1].T).as_rotvec()/5
for f in range(2116,2130):
    t=f-2115
    KEY[f]['loc']=(pose(2115)[0]+v*t).tolist()
    KEY[f]['rot']=Rotation.from_matrix(Rotation.from_rotvec(omega*t).as_matrix()@pose(2115)[1]).as_euler('xyz',degrees=True).tolist()

# Digitized joints and rim-edge samples. LK propagates the same physical
# intersections, avoiding the changing identity of a projected circle extremum.
star={'right':(832,193),'left':(565,166),'bottom':(689,402)}
rim={'corner':(640,216),'toe':(716,193),'rail':(766,134),'side':(778,77),'lower_lip':(602,215)}
def track(f0, picks, fmin,fmax):
    initial=np.array(list(picks.values()),np.float32).reshape(-1,1,2)
    result={f0:initial[:,0,:].copy()}
    for stop,step in [(fmin,-1),(fmax,1)]:
        prev=image(f0);x=initial.copy()
        for f in range(f0+step,stop+step,step):
            im=image(f)
            q,_,_=cv2.calcOpticalFlowPyrLK(prev,im,x,None,winSize=(27,27),maxLevel=3)
            result[f]=q[:,0,:].copy()
            x=q;prev=im
    return {n:{f:row[i] for f,row in result.items()} for i,n in enumerate(picks)}
def triangulate(observations):
    a=[];b=[]
    for f,xy in observations.items():
        c,r=pose(f);u=r@[(xy[0]-640)/FP,(282-xy[1])/FP,-1];u/=np.linalg.norm(u)
        proj=np.eye(3)-np.outer(u,u)
        a.append(proj);b.append(proj@c)
    x=np.linalg.lstsq(np.vstack(a),np.hstack(b),rcond=None)[0]
    return least_squares(lambda p:np.concatenate([project(f,p)-q for f,q in observations.items()]),x,loss='soft_l1',f_scale=1.2).x
ta=track(2005,star,1994,2027)
tb=track(2085,rim,2070,2105)
A={n:triangulate(tr) for n,tr in ta.items()};B={n:triangulate(tr) for n,tr in tb.items()}
# An affine map keeps all three physical saddles registered. Small shear is
# baked into the shot's placement matrix, never into the library geometry.
c=np.mean(list(A.values()),axis=0);u=(A['right']-c)/40;v=(A['left']-A['bottom'])/(40*3**.5)
w=np.cross(u,v);w=w/np.linalg.norm(w)*(np.linalg.norm(u)+np.linalg.norm(v))*.5
def matrix(c,u,v,w):
    m=np.eye(4);m[:3,:]=np.stack([u,v,w,c],axis=1)
    return m.tolist()
matA=matrix(c,u,v,w)
# Fit a circle in the triangulated plane. The camera sees the negative axial
# face of the clamp bank, and +Y points toward the unseen opening.
pts=np.array(list(B.values()))
center=pts.mean(0);basis=np.linalg.svd(pts-center)[2];ab=(pts-center)@basis[:2].T
x,y=ab.T;cx,cy,d=np.linalg.lstsq(np.c_[2*x,2*y,np.ones(len(x))],x*x+y*y,rcond=None)[0]
c=center+cx*basis[0]+cy*basis[1];rad=(d+cx*cx+cy*cy)**.5
n=basis[2]
if n@(pose(2085)[0]-c)>0:n=-n
v=c-B['corner'];v-=n*np.dot(v,n);v/=np.linalg.norm(v);u=np.cross(v,n)
matB=matrix(c,u*rad/40,v*rad/40,n*rad/40)
print('A/B matrices',np.round(matA,3),np.round(matB,3))
print('B fit radius',rad)
for f in [1980,1995,2005,2025,2035,2037,2040,2044,2050,2065,2085,2100,2110,2115,2129]:
    print(f,'A-rt,bt',project(f,A['right']).round(),project(f,A['bottom']).round(),'B',project(f,c).round(),project(f,B['corner']).round())
def cleanxy(xy):return np.round(xy,1).tolist()
lines={}
def trace(f,n,kind,points):
    lines.setdefault(str(f),{'anchors':{},'lines':{}})['lines'][n]={'kind':kind,'pts':list(points)}
for f in [1995,2005,2025]:
    q={n:cleanxy(t[f]) for n,t in ta.items()}
    trace(f,'star.saddle_triangle','fold',[q['right'],q['left'],q['bottom'],q['right']])
    lines[str(f)]['anchors']={'star.'+n:v for n,v in q.items() if 0<=v[1]<564}
    if f==2025:
        # Bottom joint has cleared the crop. Only digitize the visible transverse brace.
        lines[str(f)]['lines']['star.saddle_triangle']['pts']=[q['left'],q['right']]
for f in [2075,2085,2100]:
    q={n:cleanxy(t[f]) for n,t in tb.items()}
    trace(f,'clamp.outer_chord','silhouette',[q[n] for n in ['lower_lip','corner','toe','rail','side']])
    lines[str(f)]['anchors']={'clamp.'+n:v for n,v in q.items()}
trace(1983,'fire.rolling_front','silhouette',[(648,116),(699,148),(788,261),(810,322),(760,375),(698,343),(645,258),(614,222)])
trace(2115,'clamp.near_jaw','step',[(968,85),(993,150),(1007,190),(1060,195),(1066,313),(1019,342),(1002,313)])
jaw_tracks=track(2115,{'right_jaw':(1009,200)},2108,2115)
# The lower yoke is a different piece, traced at its wide shot.
jaw_tracks['lower_yoke']=track(2085,{'lower_yoke':(677,240)},2075,2096)['lower_yoke']
for nm,tr in jaw_tracks.items():
    B[nm]=triangulate(tr)
    for f in ([2115] if nm=='right_jaw' else [2085]):
        lines[str(f)]['anchors']['clamp.'+nm]=cleanxy(tr[f])
(D/'LINES.json').write_text(json.dumps({'shot':'l3_ring2','frames':lines,'parts':{'star':{'shape':'three saddles, two chords and spindle'},'clamp':{'shape':'curved sill, yokes and forked jaws'},'fire':{'shape':'rolling fronts and soot'}}},indent=2))
out={'camera':list(KEY.values()),'star':matA,'clamp':matB,'points':{**{'star.'+n:p.tolist() for n,p in A.items()},**{'clamp.'+n:p.tolist() for n,p in B.items()}}}
(D/'layout_r2.json').write_text(json.dumps(out,indent=1))
