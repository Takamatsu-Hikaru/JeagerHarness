"""Decode the delivered preview and inspect frame-to-frame changes around the SfM handoff."""
from pathlib import Path
import cv2,numpy as np,json
P=Path(__file__).resolve().parents[1]
capture=cv2.VideoCapture(str(P/'cmp/motion_preview.mp4'))
prev=None;diff=[];atlas=[]
for f in range(2310,2475):
    ok,im=capture.read()
    if not ok:raise RuntimeError(f'Unreadable encoded frame {f}')
    a,b=np.split(cv2.cvtColor(im,cv2.COLOR_BGR2GRAY),2,axis=1)
    if prev is not None:
        delta=[round(float(cv2.absdiff(c,p)[5:250,8:631].mean()),3) for c,p in zip((a,b),prev)]
        diff.append((f,*delta))
    prev=(a,b)
    if f in (2353,2354,2355,2356,2357,2358):
        small=cv2.resize(im,(896,198))
        cv2.putText(small,str(f),(4,16),0,.50,(85,205,250),1,cv2.LINE_AA)
        atlas.append(small)
ok,_=capture.read()
assert not ok
capture.release()
cv2.imwrite(str(P/'cmp/camera_handoff.jpg'),np.vstack(atlas))
print('decoded 165 pairs; range around 2355 is (frame, film change, render change)')
print([r for r in diff if 2353<=r[0]<=2358])
print('largest render change',max(diff,key=lambda r:r[2]))
print('zero-change rendered pairs',sum(r[2]==0 for r in diff))
