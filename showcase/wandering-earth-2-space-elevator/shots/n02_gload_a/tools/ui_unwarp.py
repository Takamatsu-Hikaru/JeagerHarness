import cv2, numpy as np, sys
frame=cv2.imread(sys.argv[1]); dst=np.float32(eval(sys.argv[2])); outw,outh=int(sys.argv[3]),int(sys.argv[4])
h,w=frame.shape[:2]
src=np.float32([[0,0],[w,0],[w,h],[0,h]])
Minv=cv2.getPerspectiveTransform(dst,src)  # frame -> texture? no
# M maps texture->frame; build it, invert
Mtex2frame=cv2.getPerspectiveTransform(np.float32([[0,0],[outw,0],[outw,outh],[0,outh]]),dst)
Minv=np.linalg.inv(Mtex2frame)
out=cv2.warpPerspective(frame,Minv,(outw,outh),flags=cv2.INTER_CUBIC)
cv2.imwrite(sys.argv[5], out); print(sys.argv[5], out.shape)
