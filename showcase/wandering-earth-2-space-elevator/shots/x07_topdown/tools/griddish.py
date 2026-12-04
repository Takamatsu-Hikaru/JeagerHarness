import cv2, numpy as np, sys
f=int(sys.argv[1]); x0,y0,x1,y1=[int(v) for v in sys.argv[2:6]]
im=cv2.imread(f'shots/x07_topdown/ref/{f:04d}.jpg')
c=im[y0:y1,x0:x1].copy()
# grid every 50 px (original coords)
for x in range(x0//50*50, x1, 50):
    xx=x-x0
    if 0<=xx<c.shape[1]:
        col=(0,255,255) if x%100==0 else (0,140,140)
        cv2.line(c,(xx,0),(xx,c.shape[0]-1),col,1)
        if x%100==0: cv2.putText(c,str(x),(xx+2,14),cv2.FONT_HERSHEY_SIMPLEX,0.35,(0,255,255),1)
for y in range(y0//50*50, y1, 50):
    yy=y-y0
    if 0<=yy<c.shape[0]:
        col=(0,255,255) if y%100==0 else (0,140,140)
        cv2.line(c,(0,yy),(c.shape[1]-1,yy),col,1)
        if y%100==0: cv2.putText(c,str(y),(2,yy-3),cv2.FONT_HERSHEY_SIMPLEX,0.35,(0,255,255),1)
cv2.imwrite(f'shots/x07_topdown/tools/g_{f}.jpg',c,[cv2.IMWRITE_JPEG_QUALITY,93])
print(c.shape)
