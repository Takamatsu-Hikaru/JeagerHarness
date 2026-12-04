import cv2, numpy as np, sys
q=sys.argv[1]; f=int(sys.argv[2]); name=sys.argv[3]
x0,x1,y0,y1=[float(v) for v in sys.argv[4:8]]
im=cv2.imread(f"shots/n01_seat_lock/out/{q}/{f:04d}.png")
h,w=im.shape[:2]
c=im[int(y0*h):int(y1*h), int(x0*w):int(x1*w)]
c=cv2.resize(c,None,fx=3,fy=3,interpolation=cv2.INTER_NEAREST)
cv2.imwrite(f"shots/n01_seat_lock/analysis/{name}.png",c)
ref=cv2.imread(f"shots/n01_seat_lock/ref/{f:04d}.jpg")
c2=ref[int(y0*564):int(y1*564), int(x0*1280):int(x1*1280)]
c2=cv2.resize(c2,None,fx=1.5,fy=1.5,interpolation=cv2.INTER_CUBIC)
cv2.imwrite(f"shots/n01_seat_lock/analysis/{name}_ref.png",c2)
print("ok")
