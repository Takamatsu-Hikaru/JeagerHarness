import sys, os
import numpy as np
from PIL import Image
from scipy import ndimage
HERE=os.path.dirname(os.path.abspath(__file__))
frames=[int(x) for x in sys.argv[1].split(',')]
for f in frames:
    im=np.asarray(Image.open(os.path.join(HERE,'ref',f'{f:04d}.jpg')).convert('RGB'),dtype=np.float32)/255.
    lum=im@np.array([0.2126,0.7152,0.0722])
    bg=ndimage.gaussian_filter(lum, 25)
    dark=(lum < bg*0.72) & (lum<0.45)
    dark=ndimage.binary_closing(dark, np.ones((3,3))); dark=ndimage.binary_opening(dark, np.ones((2,2)))
    lab,n=ndimage.label(dark)
    objs=ndimage.find_objects(lab)
    out=[]
    for i,sl in enumerate(objs):
        if sl is None: continue
        h=sl[0].stop-sl[0].start; w=sl[1].stop-sl[1].start
        area=(lab[sl]==i+1).sum()
        if area>=60 and 0.25<w/max(h,1)<4.0 and w<140 and h<140:
            cy=(sl[0].start+sl[0].stop)/2/564; cx=(sl[1].start+sl[1].stop)/2/1280
            out.append((round(cx,3),round(cy,3),w,h,area))
    out.sort(key=lambda o:(o[1]))
    print(f, out)
