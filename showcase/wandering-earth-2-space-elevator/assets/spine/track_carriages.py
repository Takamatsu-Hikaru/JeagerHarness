import json
from pathlib import Path
import numpy as np,cv2
from functools import lru_cache
from ring_survey import shot
# Carriage tracks are measured from surrounding image corners; rough keys localize a
# carriage during full occlusions and prevent the tracker jumping to an adjacent cable.
seeds={
 'Small':[(2805,456,371),(2817,538,359),(2829,619,365),(2841,705,373),(2853,785,365),(2861,848,335),(2873,945,301),(2885,1055,288),(2897,1170,250)],
 'High':[(2805,1037,0),(2817,1096,84),(2829,1167,189),(2837,1203,245),(2845,1262,300)],
 'Cross':[(2811,1310,475),(2817,1263,492),(2825,1154,461),(2835,1034,420),(2841,970,427),(2853,760,365),(2865,516,300),(2877,308,239),(2889,143,157),(2895,46,108),(2899,-40,89)],
 'Top':[(2827,930,-28),(2835,950,30),(2841,970,83),(2853,1031,148),(2865,1180,194),(2873,1290,237)],
}
@lru_cache(8)
def frame(f):return cv2.imread(str(shot/f'ref/{f}.jpg'),0)
def sample_keys(rows):
 a=np.array(rows); return {f:np.array([np.interp(f,a[:,0],a[:,1]),np.interp(f,a[:,0],a[:,2])]) for f in range(a[0,0],a[-1,0]+1)}
def track(name,expected):
 half=(43,21) if name=='Small' else (55,25) if name in ['High','Top'] else (89,36)
 out={};pt=None;prev=None
 for f,estimate in expected.items():
  if pt is None:pt=estimate.copy()
  else:
   delta=estimate-expected[f-1]; predicted=pt+delta
   if 15<pt[0]<1260 and 15<pt[1]<540:
    mask=np.zeros_like(frame(f-1));x,y=pt.astype(int);mask[max(8,y-half[1]):min(550,y+half[1]),max(10,x-half[0]):min(1270,x+half[0])]=255
    a=cv2.goodFeaturesToTrack(frame(f-1),100,.012,4,mask=mask)
    if a is not None and len(a)>3:
     b,ok,_=cv2.calcOpticalFlowPyrLK(frame(f-1),frame(f),a,(a+delta).astype('float32'),winSize=(17,17),maxLevel=3,flags=cv2.OPTFLOW_USE_INITIAL_FLOW)
     motions=(b-a).reshape(-1,2);valid=(ok.ravel()>0)&(np.linalg.norm(motions-delta,axis=1)<9)
     if valid.sum()>=3:predicted=pt+np.median(motions[valid],axis=0)
   pt=.94*predicted+.06*estimate
   if np.linalg.norm(pt-estimate)>24:pt=estimate.copy()
  out[str(f)]=pt.round(2).tolist()
 return out
data={name:track(name,sample_keys(rows)) for name,rows in seeds.items()}
(shot/'clamp_tracks.json').write_text(json.dumps(data))
