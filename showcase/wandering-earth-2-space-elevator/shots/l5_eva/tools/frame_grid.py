"""Reference coordinate loupe. Grid spacing given in full-resolution pixels."""
from pathlib import Path
import sys, cv2
import numpy as np
shot=Path(__file__).resolve().parents[1]
frames=[int(s) for s in sys.argv[1:]]
rows=[]
for f in frames:
    im=cv2.imread(str(shot/'ref'/f'{f}.jpg'))
    layer=im.copy()
    for x in range(0,1280,100):
        cv2.line(layer,(x,0),(x,564),(80,140,120),1)
        cv2.putText(im,str(x),(x+2,18),0,.42,(120,230,230),1)
    for y in range(0,564,100):
        cv2.line(layer,(0,y),(1280,y),(80,140,120),1)
        cv2.putText(im,str(y),(4,y+16),0,.45,(120,230,230),1)
    im=cv2.addWeighted(im,.7,layer,.3,0)
    cv2.putText(im,str(f),(1160,540),0,1,(60,210,250),2)
    rows.append(cv2.resize(im,(800,353)))
if len(rows)%2:rows.append(np.zeros_like(rows[-1]))
cv2.imwrite(str(shot/'cmp/grid.jpg'),np.vstack([np.hstack(rows[i:i+2]) for i in range(0,len(rows),2)]))