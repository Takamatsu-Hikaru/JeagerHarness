"""Trace fixed deck landmarks with reversible optical flow; reject occlusions."""
import json
import numpy as np
from camera_calibrate import HERE, OBL, PX_CENTER, pose
import cv2

# Each seed is a visible junction on the 3040 module or on a spoke foot.
SEEDS = {'outer_pier.north': [250, 81], 'outer_pier.middle': [250,204],
         'outer_pier.south': [258,346], 'utility.roof': [458,300]}
def trace(seed, ref=3040):
    def read(f): return cv2.imread(str(HERE/f'ref/{f}.jpg'),0)
    out={ref:np.float32(seed)}
    for sign in [-1,1]:
        p = np.float32([[seed]])
        a = read(ref)
        for f in range(ref+sign, 2984 if sign<0 else 3090, sign):
            b=read(f)
            arg=dict(winSize=(25,25),maxLevel=4)
            q,ok,_=cv2.calcOpticalFlowPyrLK(a,b,p,None,**arg)
            back,ok2,_=cv2.calcOpticalFlowPyrLK(b,a,q,None,**arg)
            xy=q.ravel()
            if not (ok[0] and ok2[0]) or np.linalg.norm(back-p)>1.4 or not (20<xy[0]<1260 and 10<xy[1]<554): break
            out[f]=xy
            p=q
            a=b
    return out
def ray(f,xy):
    p,q,l=pose(f,1)
    return q.apply([*((np.array(xy)-PX_CENTER)*[1,-1]*36/1280/l),-1])
def solved_point(track):
    equations=[]; rhs=[]
    for f,xy in track.items():
        c,_,_=pose(f,1)
        v=ray(f,xy); v/=np.linalg.norm(v)
        perp=np.eye(3)-np.outer(v,v)
        equations.extend(perp); rhs.extend(perp@(c-OBL['loc']))
    return np.linalg.lstsq(equations,rhs,rcond=None)[0]

if __name__=='__main__':
    tracks={name:{str(f):np.round(xy.astype(float),1).tolist() for f,xy in trace(seed).items()} for name,seed in SEEDS.items()}
    for name,seed in [('well.spindle',[842,338]),('west.tip',[198,378])]:
        tracks[name]={str(f):np.round(xy.astype(float),1).tolist() for f,xy in trace(seed,3080).items()}
    (HERE/'camera_tracks.json').write_text(json.dumps(tracks))
    for n in SEEDS:
        tr=tracks[n]
        t={int(k):v for k,v in tr.items()}
        p=solved_point(t)
        z=22 if n.startswith('utility') else 0
        s=(z-OBL['loc'][2])/p[2]
        w=p*s+OBL['loc']
        print(n,min(t),max(t),'scale',s,'radius',np.linalg.norm(w[:2]),'angle',np.rad2deg(np.arctan2(w[1],w[0])))


