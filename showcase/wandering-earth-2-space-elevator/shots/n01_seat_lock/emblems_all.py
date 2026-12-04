import cv2, numpy as np
D="shots/n01_seat_lock/ref"
for f in [204,208,212,216,220,224,228,232,236,240,244,250,254]:
    im=cv2.imread(f"{D}/{f:04d}.jpg"); h,w=im.shape[:2]
    g=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
    m=((g>150)).astype(np.uint8)
    n,lab,stats,cent=cv2.connectedComponentsWithStats(m,8)
    out=[]
    for i in range(1,n):
        x,y,ww,hh,a=stats[i]
        if a>=80 and y<0.4*h and ww<0.25*w:
            out.append((a,x/w,y/h,(x+ww)/w,(y+hh)/h))
    out.sort(reverse=True)
    print(f, ["a%d (%.3f,%.3f)-(%.3f,%.3f)"%o for o in out[:5]])
