import cv2, numpy as np
a=cv2.imread('shots/x07_topdown/ref/0829.jpg'); b=cv2.imread('shots/x07_topdown/ref/0930.jpg')
ga=cv2.cvtColor(a,cv2.COLOR_BGR2GRAY).astype(np.float32); gb=cv2.cvtColor(b,cv2.COLOR_BGR2GRAY).astype(np.float32)
flow=cv2.calcOpticalFlowFarneback(ga,gb,None,0.5,3,41,5,7,1.5,0)
mag=np.linalg.norm(flow,axis=2)
for gy in range(0,564,94):
  row=[]
  for gx in range(0,1280,160):
    f=flow[gy:gy+94,gx:gx+160]; m=mag[gy:gy+94,gx:gx+160]
    row.append('%+3.0f,%+3.0f'%(np.median(f[...,0]),np.median(f[...,1])))
  print(row)
print('median mag',np.median(mag))
