"""Follow the equipment, pressure case and module lip independently through the handoff."""
import json
from pathlib import Path
import cv2
import numpy as np

HERE = Path(__file__).resolve().parents[1]
L5 = HERE.parent / "l5_eva"
REGIONS = {
    "sled": (2474, 2489, [(700, 250),(864, 117),(1063, 155),(1111, 394),(973, 460),(764, 485)]),
    "wall": (2474, 2490, [(78, 65),(551, 87),(572, 227),(415, 287),(65, 285)]),
    "module": (2475, 2448, [(15, 330),(460, 343),(506, 450),(481, 490),(14, 489)]),
}

def gray(f):
    return cv2.imread(str((L5 if f < 2475 else HERE) / "ref" / f"{f}.jpg"), 0)

def track(first, last, poly):
    im = gray(first)
    poly = np.array(poly,np.float32)
    origin = poly.mean(0)
    transform = np.eye(3)
    output = {}
    step = 1 if last > first else -1
    for f in range(first, last+step, step):
        center = transform @ [*origin,1]
        output[f] = [*center[:2], np.linalg.norm(transform[:2,0]),
                     np.arctan2(transform[1,0], transform[0,0])]
        if f == last:
            break
        following = gray(f + step)
        mask = np.zeros_like(im)
        cv2.fillPoly(mask, [np.int32(cv2.transform(poly[None], transform[:2])[0])], 255)
        mask[494:]=0
        p = cv2.goodFeaturesToTrack(cv2.equalizeHist(im),250,.008,4,mask=mask)
        if p is None or len(p)<4:
            break
        opts=dict(winSize=(31,31), maxLevel=4)
        q,ok,_ = cv2.calcOpticalFlowPyrLK(im,following,p,None,**opts)
        back,ok2,_ = cv2.calcOpticalFlowPyrLK(following,im,q,None,**opts)
        use=(ok[:,0]>0)&(ok2[:,0]>0)&(np.linalg.norm((back-p)[:,0],axis=1)<1.2)
        if use.sum()<4: break
        affine,_=cv2.estimateAffinePartial2D(p[use],q[use],ransacReprojThreshold=1.8)
        if affine is None: break
        transform=np.vstack((affine,[0,0,1]))@transform
        im=following
    return output

if __name__=='__main__':
    tracks={name:track(*params) for name,params in REGIONS.items()}
    for name, keys in tracks.items():
        print(name, [(f,np.round(keys[f],2).tolist()) for f in keys if f%3==0 or f in (2474,2475)])
    (HERE/'stitch_tracks.json').write_text(json.dumps(tracks,indent=1))

