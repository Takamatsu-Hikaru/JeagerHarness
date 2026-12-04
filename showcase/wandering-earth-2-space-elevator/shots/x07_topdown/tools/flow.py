import cv2, numpy as np
a=cv2.imread('shots/x07_topdown/ref/0850.jpg')
b=cv2.imread('shots/x07_topdown/ref/0870.jpg')
ga=cv2.cvtColor(a,cv2.COLOR_BGR2GRAY).astype(np.float32)
gb=cv2.cvtColor(b,cv2.COLOR_BGR2GRAY).astype(np.float32)
# mask out car region (centre)
flow=cv2.calcOpticalFlowFarneback(ga,gb,None,0.5,4,31,5,7,1.5,0)
h,w=ga.shape
yy,xx=np.mgrid[0:h,0:w]
mask=np.ones((h,w),bool)
mask[60:470,230:900]=False   # car area
mask[:, :30]=False; mask[:,-30:]=False
# homography of ground plane (infinite plane approx) using whole background? Estimate via RANSAC on flow vectors
pts=np.argwhere(mask)
sel=pts[::37]
mag=np.linalg.norm(flow[sel[:,0],sel[:,1]],axis=1)
print('median mag',np.median(mag),'p90',np.percentile(mag,90))
print('mean flow dx dy', flow[...,0][mask].mean(), flow[...,1][mask].mean())
# grid medians
for gy in range(0,h,141):
  row=[]
  for gx in range(0,w,213):
    m=mask[gy:gy+141,gx:gx+213]
    f=flow[gy:gy+141,gx:gx+213]
    if m.sum()>100:
      row.append('(%+.0f,%+.0f)'%(np.median(f[...,0][m]),np.median(f[...,1][m])))
    else: row.append('   --   ')
  print(gy, ' '.join(row))
