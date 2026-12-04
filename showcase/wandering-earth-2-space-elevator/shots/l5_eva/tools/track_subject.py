"""Propagate hand-picked case corners with bidirectional optical flow; reconstruct their scale."""
from pathlib import Path
import json,cv2
import numpy as np
from solve_space import Camera,SHOT
cam=Camera()
# Left, shared, and right upper corners; lower corners in the same order.
SEEDS={
    "case_near":(2380,[(168,308),(300,201),(405,225),(184,415),(323,318),(428,338)]),
    "case_far":(2340,[(670,150),(758,142),(794,156),(666,208),(756,201),(791,215)]),
    "suit_near":(2380,[(553,328),(625,351),(575,18),(555,183),(617,206)]),
    "suit_follow":(2440,[(1073,232),(1115,217),(1067,22),(1069,142),(1105,150)]),
}
def track(seed,pixels):
    pixels=np.float32(pixels).reshape(-1,1,2)
    result={seed:pixels[:,0].tolist()}
    for inc in (-1,1):
        a=pixels.copy()
        for f in range(seed+inc,2310-1 if inc<0 else 2474+1,inc):
            p,ok,_=cv2.calcOpticalFlowPyrLK(images[f-inc],images[f],a,None,winSize=(21,21),maxLevel=3)
            q,ok2,_=cv2.calcOpticalFlowPyrLK(images[f],images[f-inc],p,None,winSize=(21,21),maxLevel=3)
            bad=np.linalg.norm(a-q,axis=2)[:,0]>1.5
            if bad.sum()>len(p)//2: break
            result[f]=p[:,0].tolist()
            a=p
    return result
images={f:cv2.imread(str(SHOT/'ref'/f'{f}.jpg'),0) for f in range(2310,2475)}
result={}
for name,(seed,ps) in SEEDS.items():
    tracks=track(seed,ps); result[name]=tracks
    print(name, min(tracks),max(tracks))
    for j in range(len(ps)):
        subset={f:xy[j] for f,xy in tracks.items() if abs(f-seed)<=14 and f%2==0}
        p=cam.triangulate(subset); errs=[np.linalg.norm(cam.project(f,p)[:2]-xy) for f,xy in subset.items()]
        print(j, np.round(p,2), 'depth',np.round(cam.project(seed,p)[2],1),'median err',np.median(errs).round(2))
(SHOT/'tools/subject_tracks.json').write_text(json.dumps(result,separators=(',',':'))) 