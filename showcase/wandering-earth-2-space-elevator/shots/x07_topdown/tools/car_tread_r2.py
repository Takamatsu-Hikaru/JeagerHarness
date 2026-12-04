"""Synthesize the embossed granules, mottling, rubbed corners and stencil chips of a non-slip deck."""
from pathlib import Path
import cv2
import numpy as np
from PIL import Image

HERE=Path(__file__).resolve().parents[1]
W,H=960,1060
rng=np.random.default_rng(279)
def noise(w,h):
    n=rng.normal(0,1,(h,w)).astype('float32')
    return cv2.resize(n,(W,H),interpolation=cv2.INTER_CUBIC)
y,x=np.mgrid[:H,:W]
# Slow patches of oil and brushed aggregate; the footprint is much larger than a grain.
coarse=.55*noise(12,14)+.35*noise(38,41)+.3*noise(85,84)
fine=noise(330,360)*.55+noise(940,1020)*.36
n=np.clip(.43+.026*coarse+.12*fine,0,1)
for i in range(18000):
    xx=int(rng.integers(2,W-4)); yy=int(rng.integers(2,H-4))
    depth=np.clip(rng.normal(.21,.09),.05,.51)
    r=int(rng.choice((1,1,1,2,2,3)));g=int(rng.choice((1,1,2)))
    cv2.ellipse(n,(xx+1,yy+1),(r+1,g+1),float(rng.integers(-35,35)),0,360,float(np.clip(n[yy,xx]-.8*depth,0,1)),-1)
    cv2.ellipse(n,(xx,yy),(r,g),0,0,360,float(np.clip(n[yy,xx]+depth,0,1)),-1)
for i in range(1500):
    xx=int(rng.integers(W)); yy=int(rng.integers(H)); w=int(rng.integers(1,6))
    cv2.line(n,(xx,yy),(xx+w,yy+int(rng.integers(-1,2))),float(np.clip(n[yy,xx]+rng.normal(.16,.11),0,1)),1)
edge=np.minimum.reduce([x,W-1-x,y,H-1-y])
n+=np.exp(-edge/9)*np.maximum(0,noise(55,65)+.7)*.13
Image.fromarray(np.uint8(np.clip(n,0,1)*255)).save(HERE/'tex'/'roof_aggregate_r2.png')
