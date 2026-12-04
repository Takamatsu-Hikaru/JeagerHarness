import cv2, numpy as np
D="shots/n01_seat_lock/ref"
frames=[204,208,212,216,220,224,228,232]
ims=[]
for f in frames:
    im=cv2.imread(f"{D}/{f:04d}.jpg")
    h,w=im.shape[:2]
    c=im[0:int(.35*h), int(.30*w):int(.75*w)]
    c=cv2.resize(c,None,fx=2.2,fy=2.2,interpolation=cv2.INTER_CUBIC)
    c=np.clip(c.astype(np.float32)*1.8,0,255).astype(np.uint8)
    cv2.putText(c,f"{f}",(8,26),cv2.FONT_HERSHEY_SIMPLEX,0.8,(0,255,0),2)
    ims.append(c)
rows=[np.hstack(ims[i:i+2]) for i in range(0,8,2)]
cv2.imwrite("shots/n01_seat_lock/analysis/left_history.jpg",np.vstack(rows))
print("ok")
