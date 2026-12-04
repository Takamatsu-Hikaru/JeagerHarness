import sys, os
import numpy as np
from PIL import Image
HERE=os.path.dirname(os.path.abspath(__file__))
def samp(path, pts):
    im=np.asarray(Image.open(path).convert('RGB'),dtype=np.float32)/255.
    H,W=im.shape[:2]
    out=[]
    for name,x,y in pts:
        p=im[int(y*H)-2:int(y*H)+3,int(x*W)-2:int(x*W)+3].reshape(-1,3).mean(0)
        out.append(f'{name}=({p[0]:.2f},{p[1]:.2f},{p[2]:.2f})')
    print(os.path.basename(path), ' '.join(out))
pts=[('sky_top',0.45,0.05),('sky_mid',0.62,0.62),('cloud_hi',0.78,0.60),('cloud_base',0.85,0.85),('cable',0.30,0.30)]
samp(os.path.join(HERE,'ref','1069.jpg'),pts)
samp(os.path.join(HERE,'out','preview','1069.png'),pts)
