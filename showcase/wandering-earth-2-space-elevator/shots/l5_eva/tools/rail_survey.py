from pathlib import Path
import json,numpy as np
from scipy.spatial.transform import Rotation
from functools import lru_cache
from PIL import Image,ImageDraw
p=Path(__file__).resolve().parent.parent
foc=1280*35.71/36
@lru_cache(None)
def keys(m):
 return {k['f']:k for k in json.loads((p/f'sfm/keys_{m}.json').read_text())}
def pose(m,f):
 k=keys(m)[f]
 return np.array(k['loc']),Rotation.from_euler('xyz',k['rot'],degrees=True).as_matrix()
def proj(m,f,pts):
 c,r=pose(m,f); local=(pts-c)@r
 d=-local[...,2]
 return np.column_stack((640+local[...,0]*foc/d,282-local[...,1]*foc/d)),d
def ray(m,f,x,y):
 c,r=pose(m,f); return c,r@[(x-640)/foc,(282-y)/foc,-1]
def triang(m,obs):
 ps,rs=zip(*(ray(m,f,*xy) for f,xy in obs.items()));rs=np.array(rs);rs/=np.linalg.norm(rs,axis=1)[:,None]
 A=np.eye(3)-rs[:,:,None]*rs[:,None,:];return np.linalg.solve(A.sum(axis=0),np.einsum('nij,nj->i',A,ps))
def depths(m,frame,probes):
 pp=p/f'sfm/points_{m}.ply'
 with open(pp,'rb') as h:
  while h.readline().strip()!=b'end_header': pass
  pts=np.fromfile(h,dtype=[('xyz','<f4',(3,)),('rgb','u1',(3,))])['xyz']
 xy,z=proj(m,frame,pts)
 for u,v in probes:
  dst=np.linalg.norm(xy-[u,v],axis=1);dst[z<0]=1e6;i=np.argsort(dst)[:4]
  print((u,v),'off',dst[i].round(1),'depth',z[i].round(1),'world',pts[i[0]].round(1))
if __name__=='__main__':
 for m in [0,1]:
  for f,probes in [(2400,[(1160,336),(1180,273),(885,203),(840,299),(651,169)]),(2440,[(395,225),(430,312),(349,151),(244,385),(544,220),(735,447),(243,556),(994,306)]),(2474,[(165,185),(455,196),(228,436),(790,280),(1130,117),(524,322)])]:
   print('MODEL',m,f);depths(m,f,probes)
