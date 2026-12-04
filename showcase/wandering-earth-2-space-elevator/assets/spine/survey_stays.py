"""Follow the three dark foreground stays across the opening camera move."""
import json
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
REF = HERE.parents[1]/"shots/l8_spine/ref"


def main():
    x = [517,581,231]
    widths = (38,22,31)
    velocities = [0,0,0]
    result = []
    last = None
    for f in range(2805,2847):
        current = cv2.imread(str(REF/f"{f}.jpg"),0)
        for i,(u,w) in enumerate(zip(x,widths)):
            if last is None: continue
            matches=[]
            for y in (50,190,280,390):
                slope=(620-u)*(.00034-(f-2805)*.0000028)
                center=round(u+(y-282)*slope)
                if center-w-20<0 or center+w+20>1280: continue
                box=last[y-14:y+14,center-w:center+w]
                search=current[y-14:y+14,center-w-20:center+w+20]
                scores=cv2.matchTemplate(search,box,cv2.TM_CCOEFF_NORMED)[0]
                matches.append((scores.max(),scores.argmax()-20))
            if matches:
                velocities[i]=int(np.median([d for _,d in sorted(matches,reverse=True)[:3]]))
            x[i]+=velocities[i]
        result.append([f,*x])
        last=current
    (HERE/"foreground_stays.json").write_text(json.dumps(result))


if __name__=="__main__":
    main()
