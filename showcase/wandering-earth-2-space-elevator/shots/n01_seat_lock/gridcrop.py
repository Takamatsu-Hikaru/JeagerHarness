import cv2, numpy as np, sys
f=250
im=cv2.imread(f"shots/n01_seat_lock/ref/{f:04d}.jpg")
h,w=im.shape[:2]
x0,x1,y0,y1=[float(v) for v in sys.argv[1:5]]
name=sys.argv[5]
sc=float(sys.argv[6]) if len(sys.argv)>6 else 3.0
c=im[int(y0*h):int(y1*h), int(x0*w):int(x1*w)].copy()
c=cv2.resize(c,None,fx=sc,fy=sc,interpolation=cv2.INTER_CUBIC)
c=np.clip(c.astype(np.float32)*1.7,0,255).astype(np.uint8)
H,W=c.shape[:2]
# grid at 0.05 frame steps, labels every 0.1
for gx in np.arange(0.0,1.0001,0.02):
    X=int((x0+gx*(x1-x0)-x0)/(x1-x0)*W)
    X=int(gx*W)
    col=(0,90,0) if abs((x0+gx*(x1-x0))*100 % 10)>1 else (0,200,0)
    cv2.line(c,(X,0),(X,H),col,1)
    if abs((x0+gx*(x1-x0))*100 % 10)<1:
        cv2.putText(c,f"{x0+gx*(x1-x0):.2f}",(X+2,14),cv2.FONT_HERSHEY_SIMPLEX,0.35,(0,255,0),1)
for gy in np.arange(0.0,1.0001,0.02):
    Y=int(gy*H)
    col=(0,90,0) if abs((y0+gy*(y1-y0))*100 % 10)>1 else (0,200,0)
    cv2.line(c,(0,Y),(W,Y),col,1)
    if abs((y0+gy*(y1-y0))*100 % 10)<1:
        cv2.putText(c,f"{y0+gy*(y1-y0):.2f}",(2,Y-2),cv2.FONT_HERSHEY_SIMPLEX,0.35,(0,255,0),1)
cv2.imwrite(f"shots/n01_seat_lock/analysis/{name}.png",c)
print("ok",W,H)
