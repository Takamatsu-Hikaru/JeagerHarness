"""Project measured deck radii onto the film to diagnose camera registration."""
import numpy as np
from scipy.spatial.transform import Rotation as Rot
from camera_calibrate import HERE, proj, read
import cv2

def polar(r,a,z=0):
    return [r*np.cos(np.deg2rad(a)),r*np.sin(np.deg2rad(a)),z]

def diagnostics():
    keys={k['f']:k for k in read(HERE/'camera_keys.json')}
    out=[]
    for f in [2985,2995,3005,3015,3025,3040,3060,3080,3089]:
        img=cv2.imread(str(HERE/f'ref/{f}.jpg'))
        def line(p,col):
            k=keys[f]
            xy=proj(k['loc'],Rot.from_euler('xyz',k['rot'],degrees=True),k['lens'],p)
            for x,y in zip(xy,xy[1:]):
                if np.isfinite([*x,*y]).all() and np.max(np.abs([*x,*y]))<8000:
                    cv2.line(img,tuple(np.round(x).astype(int)),tuple(np.round(y).astype(int)),col,2,cv2.LINE_AA)
        for r,z,col in [(1000,0,(20,200,255)),(811,6,(0,0,255)),(774,5,(255,0,0)),(623,0,(200,0,200)),(591,30,(120,255,20)),(499,30,(70,250,100)),(366,0,(255,255,0)),(205,39,(255,100,80)),(42,-20,(0,0,255))]:
            line([polar(r,a,z) for a in range(361)],col)
        for a in [-88,36,149]:
            line([polar(220,a,390),polar(750,a,146)],(255,0,255))
        cv2.putText(img,str(f),(30,40),0,1,(200,255,200),2)
        out.append(cv2.resize(img,(500,220)))
    cv2.imwrite(str(HERE/'lines/camera_diagnostic.jpg'),np.vstack([np.hstack(out[i:i+3]) for i in range(0,len(out),3)]))

if __name__=='__main__':
    diagnostics()

