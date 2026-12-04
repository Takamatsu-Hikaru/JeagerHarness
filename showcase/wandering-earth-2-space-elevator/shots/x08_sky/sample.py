import sys, os
import numpy as np
from PIL import Image
HERE=os.path.dirname(os.path.abspath(__file__))
def sample(f, pts):
    im=np.asarray(Image.open(os.path.join(HERE,'ref',f'{f:04d}.jpg')).convert('RGB'))
    H,W=im.shape[:2]
    out=[]
    for name,x,y in pts:
        patch=im[int(y*H)-3:int(y*H)+4, int(x*W)-3:int(x*W)+4].reshape(-1,3).mean(0)
        out.append(f'{name}=({patch[0]/255:.2f},{patch[1]/255:.2f},{patch[2]/255:.2f})')
    print(f, ' '.join(out))
sample(1069,[('sky_top',0.45,0.05),('sky_mid',0.60,0.30),('sky_low',0.62,0.62),('cloud_hi',0.78,0.60),('cloud_base',0.72,0.82),('cable',0.40,0.30),('car_body',0.52,0.53),('car_white',0.50,0.46)])
sample(1110,[('sky',0.40,0.10),('cloud_hi',0.20,0.15),('cloud_base',0.16,0.55),('sky_low',0.70,0.80),('cable',0.66,0.70),('car_body',0.52,0.47)])
sample(1146,[('sky_top',0.45,0.05),('sky_mid',0.30,0.60),('cloud_hi',0.25,0.30),('cloud_base',0.20,0.75),('cable',0.60,0.50),('car_body',0.505,0.49)])
