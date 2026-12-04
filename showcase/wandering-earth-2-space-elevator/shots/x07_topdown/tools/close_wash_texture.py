"""Ray-integrate the near portion of the launch wash with optical depth along the solar direction."""
from pathlib import Path
import numpy as np
import cv2
from PIL import Image
from scipy.ndimage import zoom

SHOT = Path(__file__).resolve().parents[1]
Z,Y,X = 44,270,360
rng=np.random.default_rng(291)
zz,yy,xx=np.ogrid[-1:1:complex(Z),-1:1:complex(Y),-1:1:complex(X)]


def field(shape):
    v=rng.random(shape,dtype=np.float32)
    return zoom(v,np.array((Z,Y,X))/shape,order=1,prefilter=False)-.5


rough=np.zeros((Z,Y,X),np.float32)
for s,w in [(3,.26),(6,.18),(12,.085),(24,.06),(48,.026)]:
    rough+=w*field((max(2,s//2),s,round(s*1.3)))
density=np.zeros_like(rough)
wx=.21*field((6,12,16))+.085*field((13,28,36))
wy=.22*field((6,12,16))+.09*field((13,28,36))
wz=.33*field((6,12,16))+.13*field((13,28,36))
# The edge of the expanding wall has broad rolling lobes and smaller caps.
for i in range(22):
    cx=rng.uniform(-1.22,.92); cy=rng.uniform(-.92,.75); cz=rng.uniform(-.35,.46)
    rx=rng.uniform(.29,.60); ry=rng.uniform(.21,.47); rz=rng.uniform(.48,.82)
    ell=(1-np.sqrt(((xx+wx-cx)/rx)**2+((yy+wy-cy)/ry)**2+((zz+wz-cz)/rz)**2))*.6
    density=np.maximum(density,ell.astype(np.float32))
rho=np.maximum(0,density+rough*1.9-.13)*3.35
# Irradiance in each slice includes attenuation through higher, sun-facing neighbours.
tau=np.zeros((Y,X),np.float32)
sun=np.empty_like(rho)
M=np.float32([[1,0,-4],[0,1,4.8]])
for k in range(Z):
    tau=cv2.warpAffine(tau,M,(X,Y),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT)
    sun[k]=np.exp(-tau*.77)
    tau+=rho[k]
T=np.ones((Y,X),np.float32); light=np.zeros((Y,X),np.float32)
for k,layer in enumerate(rho):
    a=1-np.exp(-layer*.37)
    light+=T*a*sun[k]; T*=1-a
alpha=1-T
light/=np.maximum(.0001,alpha)
# The apron shades the low part of the spray. The rising upper surface still sees the sun.
top=np.clip((.94-np.linspace(-1,1,Y))*.56,0,1)[:,None]
light=np.minimum(1,(light*.69+.39*top)*(.32+.68*top))
dark=np.array([.055,.090,.092]); bright=np.array([1.34,1.35,1.10])
col=dark+(bright-dark)*light[:,:,None]
rgb=np.clip(1.055*np.maximum(col,0)**(1/2.4)-.055,0,1)
# Transparent texture boundaries leave adjoining world-space banks visible.
wy=np.linspace(-1,1,Y)[:,None]; wx=np.linspace(-1,1,X)[None,:]
alpha*=np.clip((1-np.abs(wx))/.17,0,1)*np.clip((1-np.abs(wy))/.16,0,1)
Image.fromarray(np.uint8(255*np.dstack([rgb,alpha]))).save(SHOT/'tex/near_launch_wash.png')
