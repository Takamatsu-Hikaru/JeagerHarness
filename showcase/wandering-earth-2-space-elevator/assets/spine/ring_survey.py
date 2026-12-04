"""Survey station features against multiple solved camera views at 1280 ? 564."""
from pathlib import Path
import json
import numpy as np
from scipy.spatial.transform import Rotation
import cv2
root=Path(__file__).resolve().parents[2]
shot=root/'shots/l8_spine'
keys={k['f']:k for k in json.loads((shot/'sfm/keys_0.json').read_text())}
F=1280*98.61/36
def camera(f):
 k=keys[f]
 R=Rotation.from_euler('xyz',k['rot'],degrees=True).as_matrix()@np.diag([1,-1,-1])
 return np.array(k['loc']),R
def project(f,w):
 c,R=camera(f); v=(w-c)@R
 return v[...,:2]/v[...,2:3]*F+[640,282],v[...,2]
def world(f,p,d):
 c,R=camera(f); return c+np.r_[(np.array(p)-[640,282])/F,1]*d@R.T
from functools import lru_cache
@lru_cache(32)
def pic(f):
 return cv2.imread(str(shot/f'ref/{f}.jpg'),0).astype(np.float32)
def depth_fit(f,p,limits):
 """Stereo match a small textured patch on the epipolar line at multiple solved keys."""
 offsets=np.array([[x,y] for x in range(-9,10,2) for y in range(-9,10,2)],np.float32)
 def sample(j,xy):
  return cv2.remap(pic(j),xy[:,:,0].astype('float32'),xy[:,:,1].astype('float32'),cv2.INTER_LINEAR)
 target=sample(f,(np.array(p)+offsets)[None,:,:]); target-=target.mean()
 depths=np.geomspace(*limits,700); origin,rot=camera(f)
 points=origin+depths[:,None]*((world(f,p,1)-origin)[None,:])
 scores=[]
 for dt in [-6,-4,-2,2,4,6]:
  j=f+dt
  if j not in keys: continue
  xy,z=project(j,points)
  near=sample(j,xy[:,None,:]+offsets[None,:,:])
  near-=near.mean(axis=1,keepdims=True)
  corr=np.sum(near*target,axis=1)/(np.linalg.norm(near,axis=1)*np.linalg.norm(target)+1e-8)
  corr[(z<0)|(xy[:,0]<16)|(xy[:,0]>1264)|(xy[:,1]<13)|(xy[:,1]>547)]=np.nan
  scores.append(corr)
 a=np.array(scores); count=np.isfinite(a).sum(axis=0); score=np.nanmedian(a,axis=0)
 score[count<2]=np.nan
 if not np.isfinite(score).any(): return None
 i=np.nanargmax(score)
 return [round(float(depths[i]),2),round(float(score[i]),2),int(count[i])]

def reconstruct(f,p,limits):
    """Refine an epipolar match by local flow, then intersect the measured rays."""
    fit=depth_fit(f,p,limits)
    if not fit:return None
    seed=world(f,p,fit[0]); obs=[(f,list(p))]; ref=pic(f).astype('uint8')
    for t in [-6,-4,-2,2,4,6]:
        j=f+t
        if j not in keys:continue
        uv,z=project(j,seed)
        if z<0 or np.any(uv<[15,15]) or np.any(uv>[1265,548]):continue
        a=np.float32([[p]]); b=np.float32([[uv]])
        b,ok,_=cv2.calcOpticalFlowPyrLK(ref,pic(j).astype('uint8'),a,b,winSize=(19,19),maxLevel=1,flags=cv2.OPTFLOW_USE_INITIAL_FLOW)
        if not ok.item() or np.linalg.norm(uv-b[0,0])>5:continue
        back,ok,_=cv2.calcOpticalFlowPyrLK(pic(j).astype('uint8'),ref,b,a.copy(),winSize=(19,19),maxLevel=1,flags=cv2.OPTFLOW_USE_INITIAL_FLOW)
        if ok.item() and np.linalg.norm(back[0,0]-a[0,0])<1.5:obs.append((j,b[0,0].astype(float).tolist()))
    if len(obs)<2:return None
    A=[];B=[]
    for j,uv in obs:
        origin,_=camera(j); direction=world(j,uv,1)-origin
        d=direction/np.linalg.norm(direction); projector=np.eye(3)-np.outer(d,d)
        A.append(projector);B.append(projector@origin)
    X=np.linalg.lstsq(np.vstack(A),np.concatenate(B),rcond=None)[0]
    err=[np.linalg.norm(project(j,X)[0]-uv) for j,uv in obs]
    return dict(world=X.round(5).tolist(),depth=round(float(project(f,X)[1]),3),rms=round(float(np.sqrt(np.mean(np.square(err)))),3),matches=obs)
def publish_survey():
    controls=[
      ('rear_deck',2841,[495,110],(360,440)),
      ('rear_pylon',2841,[432,85],(360,440)),
      ('front_deck',2841,[371,336],(303,380)),
      ('port_bend',2841,[24,228],(320,410)),
      ('aft_joint',2841,[1047,150],(360,440)),
      ('near_port',2861,[185,199],(70,115)),
      ('near_rear',2861,[360,220],(70,115)),
      ('can_rib',2889,[551,367],(82,106)),
      ('crown',2889,[562,54],(82,106)),
      ('port_wing',2889,[458,108],(82,106)),
      ('small_clamp',2805,[465,354],(255,370))]
    data={}
    for name,f,p,limits in controls:
        result=reconstruct(f,p,limits)
        if result:data[name]={'frame':f,'pixel':p,**result}
    (Path(__file__).parent/'ring_triangulation.json').write_text(json.dumps(data,indent=1))
if __name__=='__main__':publish_survey()
