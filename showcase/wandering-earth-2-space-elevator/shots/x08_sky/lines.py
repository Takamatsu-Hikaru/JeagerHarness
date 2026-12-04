import sys, os, numpy as np
from PIL import Image
from scipy import ndimage
HERE=os.path.dirname(os.path.abspath(__file__))
for f in [int(x) for x in sys.argv[1].split(',')]:
    im=np.asarray(Image.open(os.path.join(HERE,'ref',f'{f:04d}.jpg')).convert('RGB'),dtype=np.float32)/255.
    lum=im@np.array([0.2126,0.7152,0.0722])
    H,W=lum.shape
    print('frame',f)
    for yf in (0.12,0.3,0.5,0.7,0.88):
        row=lum[int(yf*H)-1:int(yf*H)+2].mean(0)
        # local background via wide median
        bg=ndimage.median_filter(row, size=61)
        dark=row < bg-0.06
        lab,n=ndimage.label(dark)
        xs=[]
        for i in range(1,n+1):
            idx=np.where(lab==i)[0]
            if len(idx)>=1 and len(idx)<=14:
                xs.append(round(idx.mean()/W,3))
        print('  y=%.2f'%yf, xs)
