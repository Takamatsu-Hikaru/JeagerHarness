import cv2, numpy as np, sys
tex=cv2.imread(sys.argv[1]); frame=cv2.imread(sys.argv[2])
h,w=tex.shape[:2]
src=np.float32([[0,0],[w,0],[w,h],[0,h]])
# screen corners in frame: TL TR BR BL
dst=np.float32(eval(sys.argv[3]))
M=cv2.getPerspectiveTransform(src,dst)
out=np.zeros_like(frame)
warped=cv2.warpPerspective(tex,M,(frame.shape[1],frame.shape[0]),flags=cv2.INTER_AREA)
mask=cv2.warpPerspective(np.full((h,w),255,np.uint8),M,(frame.shape[1],frame.shape[0]))
out[mask>0]=warped[mask>0]
x0,y0,x1,y1=map(int,sys.argv[4:8])
a=frame[y0:y1,x0:x1]; b=out[y0:y1,x0:x1]
cv2.imwrite(sys.argv[8], np.vstack([a,b]))
print(sys.argv[8], a.shape)
