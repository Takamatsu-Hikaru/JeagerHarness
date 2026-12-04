"""Create the apron albedo in ground coordinates, keeping every traced road tied to the mesh."""
from pathlib import Path
import json,math
import cv2
import numpy as np
from scipy.interpolate import CubicSpline
ASSET=Path(__file__).resolve().parent
survey=json.loads((ASSET/'survey.json').read_text())
X,Y,R=survey['ring']; A,B,C=survey['plane']; dy=(1+B**2)**.5
N=1600
P=N/32
rng=np.random.default_rng(164)
y,x=np.mgrid[:N,:N];u=(x-N/2)/P;v=(N/2-y)/P
rad=np.hypot(u,v);ang=np.arctan2(v,u)
def noise(n,m):
    return cv2.resize(rng.standard_normal((m,n)).astype(np.float32),(N,N),interpolation=cv2.INTER_CUBIC)
def pixel(pt):return np.round([[N/2+q[0]*P,N/2-q[1]*P] for q in pt]).astype(np.int32)
def line(target,pts,color,width,closed=False):
    cv2.polylines(target,[pixel(pts)],closed,float(color),max(1,round(width*P)),cv2.LINE_AA)
# Tarmac is resurfaced in long radial bays with bands of rubber and soft mineral deposits.
asph=120.+noise(11,11)*4+noise(54,54)*2.8+noise(240,240)*2.6+rng.normal(0,3.8,(N,N))
asph+=np.where((rad>10.15)&(rad<11.03),-11,0)
for lo,hi,drop in [(6.2,7.55,6.),(8.6,9.1,9.),(11.85,12.5,7.)]:
    asph-=drop*np.clip((rad-lo)*12,0,1)*np.clip((hi-rad)*12,0,1)
def ringarc(r,a,b):
    t=np.linspace(a,b,max(8,int((b-a)*60)));return np.stack([r*np.cos(t),r*np.sin(t)],axis=1)
for i in range(32):
    a=2*math.pi*i/32
    for j in range(7):
        r=rng.uniform(6.4,12.72);l=rng.uniform(.02,.12)
        points=np.r_[ringarc(r,a,a+l),ringarc(r+rng.uniform(.09,.53),a,a+l)[::-1]]
        cv2.fillPoly(asph,[pixel(points)],float(rng.uniform(98,146)))
    for j in range(5):
        r=rng.uniform(7.6,12.4);l=rng.uniform(.015,.095)
        line(asph,ringarc(r,a+.02,a+.02+l),rng.uniform(91,107),rng.uniform(.012,.09))
lanes=np.zeros((N,N),np.float32); numbers=np.zeros((N,N),np.uint8)
def stripe(path,offset,width=.022,val=.85):
    tang=np.gradient(path,axis=0);tang/=np.linalg.norm(tang,axis=1)[:,None]
    off=np.stack([-tang[:,1],tang[:,0]],axis=1)*offset
    line(lanes,path+off,val,width)
for key in ('apron.lane','apron.lane_return','apron.outer_lane'):
    world=np.array(survey['structures'][key]['world']);p=(world[:,:2]-[X,Y])*[1,dy]
    t=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
    spline=CubicSpline(t,p,bc_type='natural');path=spline(np.linspace(0,t[-1],90))
    # The two ends continue to neighbouring service bays; sweep gently onto another heading.
    for prefix,sign,base,edge in [('entry',-1,path[0],path[1]-path[0]),('exit',1,path[-1],path[-1]-path[-2])]:
        tt=np.linspace(0,5.7,74);edge=edge/np.linalg.norm(edge)*sign
        perp=np.array([-edge[1],edge[0]])
        extra=base+edge*tt[:,None]+perp*(tt**2*.047)[:,None]
        path=np.r_[extra[:0:-1],path] if sign<0 else np.r_[path,extra[1:]]
    for off in (-.18,0,.15):stripe(path,off,.019,.82 if off==0 else .64)
for i in range(12):
    a=2*math.pi*i/12
    for rr in (6.1,6.26,11.21,11.35,12.77):
        line(lanes,ringarc(rr,a+.008,a+.5),.58,.022)
    for n in range(11):
        t=a+(n+.2)/22
        line(lanes,ringarc(10.57,t,t+.017),.78,.028)
    for j in range(3):
        r=7.85+j*.16
        line(lanes,ringarc(r,a+.08,a+.13),.97,.06)
    p=np.array([np.cos(a),np.sin(a)])*9.77
    ij=pixel([p])[0];cv2.putText(numbers,f'{i:02d}',tuple(ij),cv2.FONT_HERSHEY_SIMPLEX,.38,205,1,cv2.LINE_AA)
lanes=np.maximum(lanes,numbers/255.)
wear=np.clip(.83+noise(130,130)*.19+noise(30,30)*.12,0,1)
gray=asph*(1-wear*lanes)+180.*wear*lanes
# Slight olive-grey cement, oxidised and oil-stained but predominantly neutral.
im=np.clip(np.stack([gray*.925,gray*1.013,gray],axis=2),0,255).astype(np.uint8)
cv2.imwrite(str(ASSET/'apron_albedo.png'),im)

