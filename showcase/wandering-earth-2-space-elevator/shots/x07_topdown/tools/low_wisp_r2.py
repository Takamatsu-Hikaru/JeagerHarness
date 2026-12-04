"""Generate translucent low-cloud wisps. Each density map integrates a turbulent field through thin stratus."""
from pathlib import Path
import cv2
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
N=256
def cloud(seed):
    g=np.random.default_rng(seed)
    y,x=np.mgrid[-1:1:complex(N),-1:1:complex(N)]
    def fbm():
        res=np.zeros_like(x)
        for grid,amp in [(4,.44),(9,.27),(18,.15),(32,.08),(65,.04),(120,.02)]:
            z=g.normal(size=(grid,grid)).astype(np.float32);res+=amp*cv2.resize(z,(N,N),interpolation=cv2.INTER_CUBIC)
        return res
    xx=x+.19*fbm();yy=y+.21*fbm()
    envelope=np.zeros_like(x)
    for i in range(14):
        cx=g.normal(0,.36);cy=g.normal(0,.26)+.32*cx
        sx,sy=g.uniform(.12,.35),g.uniform(.1,.28)
        envelope=np.maximum(envelope,g.uniform(.65,1.1)*np.exp(-.55*((xx-cx)/sx)**2-.55*((yy-cy)/sy)**2))
    turb=fbm()+.35*fbm()
    density=np.clip((envelope-.17+.44*turb)*1.5,0,1)*np.clip(envelope*2,0,1)*np.clip((1-np.maximum(abs(x),abs(y)))*5,0,1)
    alpha=cv2.GaussianBlur(density,(3,3),.7)*.72
    tex=np.zeros((N,N,4),np.uint8)
    for i,c in enumerate([196,208,207]):tex[:,:,i]=np.uint8(np.clip((c+24*density+10*turb),0,255))
    tex[:,:,3]=(alpha*255).astype(np.uint8)
    return tex
for i in range(5):
    cv2.imwrite(str(ROOT/'tex'/f'stratus_r2_{i}.png'),cloud(224+i))
