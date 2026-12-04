"""Recover the unsolved background camera from a tracked lamp end and cable verticals."""
import json,sys
from pathlib import Path
import cv2,numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as R
sys.path.insert(0,str(Path(__file__).parent))
from solve_space import Camera,SHOT

def recover():
 bg=Camera(1);early=Camera(2)
 lamp_obs={2380:(887,240),2390:(1033,253),2400:(1177,263)}
 lamp=bg.triangulate(lamp_obs)
 early_lamp=early.triangulate({2330:(83,109),2340:(244,152),2350:(408,188)})
 C,Q=bg.pose(2376)
 # The lamp is covered by the approaching worker between 2361 and 2375.
 trace={}
 for seq in (range(2340,2325,-1),range(2340,2361)):
  p=np.float32([[[244,152]]]);prev=None
  for f in seq:
   im=cv2.imread(str(SHOT/'ref'/f'{f}.jpg'),0)
   if prev is not None:p,_,_=cv2.calcOpticalFlowPyrLK(prev,im,p,None,winSize=(27,27),maxLevel=3)
   trace[f]=p[0,0].tolist();prev=im
 trace[2310]=[-235,0];trace[2376]=bg.project(2376,lamp)[:2]
 # Visible cable x at image top and drift in x over 564 pixels, excluding specular edge width.
 vert=np.array([(2310,595,-6),(2320,730,12),(2330,909,32),(2340,1046,61),(2350,1205,74),(2360,338,-43),(2376,520,-23)])
 keys=[]
 for f in range(2310,2376):
  uv=np.array([np.interp(f,sorted(trace),[trace[j][i] for j in sorted(trace)]) for i in range(2)])
  if f in early.keys:
   q=early.project(f,early_lamp)[:2]
   if np.linalg.norm(q-uv)<4:uv=uv*.8+q*.2
  x,dx=[np.interp(f,vert[:,0],vert[:,i]) for i in [1,2]]
  def residual(b):
   T=R.from_rotvec(b).as_matrix()@Q
   v=T.T@(lamp-C);s=bg.focal*v[:2]/v[2]+[640,282]
   V=T.T@np.array([0,0,1]);vpx=bg.focal*V[:2]/V[2]+[640,282]
   slope=(vpx[0]-x)/vpx[1]
   return [*(s-uv),564*slope-dx]
  b=least_squares(residual,[0,0,0]).x
  T=R.from_rotvec(b).as_matrix()@Q
  # Ease the surveyed cable roll into the background SfM over the occlusion.
  if f>2360:
   a=1-(2376-f)/16
   # Remove any residual roll at the join while preserving lamp aim.
   v=T.T@(lamp-C);v/=np.linalg.norm(v)
   roll=R.from_matrix(T.T@Q).as_rotvec()@v
   T=T@R.from_rotvec(roll*v*a).as_matrix()
  keys.append(dict(f=f,loc=C.tolist(),rot=R.from_matrix(T@np.diag([1,-1,-1])).as_euler('xyz',degrees=True).tolist(),lens=35.71,interp="LINEAR"))
 (SHOT/'rail_early_keys.json').write_text(json.dumps(keys,indent=1))
if __name__=='__main__':recover()
