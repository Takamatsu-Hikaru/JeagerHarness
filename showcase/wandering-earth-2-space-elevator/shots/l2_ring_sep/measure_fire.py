"""Measure the burning region above the rim, independently of the neutral exhaust."""
import cv2,numpy as np,json
from pathlib import Path
p=Path(__file__).resolve().parent
out={}
for f in range(1862,1980):
 im=cv2.imread(str(p/'ref'/f'{f}.jpg')).astype(float);b,g,r=im.transpose(2,0,1)
 y,x=np.where((r>72)&(r>g*1.15)&(r>b*1.6))
 lo=590 if f>1969 else 642
 ok=(x>lo)&(y>1)&(y<(485 if 1910<=f<=1916 else 422))
 if 1917<=f<=1931:ok&=(x<800)&(y<210)&(y>108)
 if f>=1969:ok&=(x<870)
 x=x[ok]; y=y[ok]
 if len(x)<7:continue
 left,right=np.quantile(x,[.03,.97]); top,bottom=np.quantile(y,[.03,.97])
 out[f]=[round((left+right)/2,1),round((top+bottom)/2,1),round(max(right-left,bottom-top)/2,1)]
(p/'fire_bounds.json').write_text(json.dumps(out,indent=1))
