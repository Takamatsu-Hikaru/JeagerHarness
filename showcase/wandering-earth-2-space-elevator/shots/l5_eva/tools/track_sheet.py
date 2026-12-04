import cv2,json,numpy as np
from solve_space import SHOT
data=json.loads((SHOT/'tools/subject_tracks.json').read_text())
rows=[]
for f in range(2310,2475,5):
    im=cv2.imread(str(SHOT/'ref'/f'{f}.jpg'))
    for name,col in zip(data,[(0,210,245),(195,60,200),(180,220,10),(0,0,240)]):
        for pair in data[name].get(str(f),[]):
            xy=tuple(np.array(pair).astype(int))
            cv2.circle(im,xy,6,col,2)
    im=cv2.resize(im,(384,169));cv2.putText(im,str(f),(2,19),0,.65,(20,160,255),1);rows.append(im)
while len(rows)%4:rows.append(np.zeros_like(rows[0]))
cv2.imwrite(str(SHOT/'cmp/flow.jpg'),np.vstack([np.hstack(rows[i:i+4]) for i in range(0,len(rows),4)]))