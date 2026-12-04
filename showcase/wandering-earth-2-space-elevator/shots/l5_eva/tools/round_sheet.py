"""Place the original, first detailed build and delivered scene side by side."""
from pathlib import Path
import cv2,numpy as np
P=Path(__file__).resolve().parents[1]
selection=[2320,2340,2380,2400,2430,2452,2460,2474]
first=cv2.imread(str(P/'cmp/round2_structure.jpg'))
rows=[]
for f in [2340,2380,2400,2430,2452,2474]:
    y,x=divmod(selection.index(f),4);y=y*590+282;x=x*644
    before=first[y:y+282,x:x+640].copy()
    images=[cv2.imread(str(P/'ref'/f'{f}.jpg')),before,cv2.imread(str(P/'out/final'/f'{f}.png'))]
    imgs=[cv2.resize(im,(480,212)) for im in images]
    band=np.full((27,1440,3),21,np.uint8)
    for i,caption in enumerate([f'Film  {f}','First detailed build','Delivered scene']):
        cv2.putText(band,caption,(8+i*480,18),0,.53,(220,220,220),1,cv2.LINE_AA)
    rows.append(np.vstack([band,np.hstack(imgs)]))
cv2.imwrite(str(P/'cmp/before_after.jpg'),np.vstack(rows),[cv2.IMWRITE_JPEG_QUALITY,92])