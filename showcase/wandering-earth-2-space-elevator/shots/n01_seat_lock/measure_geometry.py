import cv2, numpy as np, os
D="shots/n01_seat_lock/ref"
def blobs(f):
    im=cv2.imread(os.path.join(D,f"{f:04d}.jpg"))
    g=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
    m=(g>195).astype(np.uint8)
    n,lab,stats,cent=cv2.connectedComponentsWithStats(m,8)
    out=[]
    for i in range(1,n):
        x,y,w,h,a=stats[i]
        if a>=35 and y<160:
            out.append((a,x,y,w,h,*cent[i]))
    out.sort(reverse=True)
    return out[:4], g.mean()
for f in [210,215,220,224,228,232,236,240,244,248,252,254]:
    bl,ml=blobs(f)
    print(f, "meanL=%.1f"%ml)
    for b in bl[:3]:
        a,x,y,w,h,cx,cy=b
        print(f"   area={a:5d} bbox=({x/1280:.3f},{y/564:.3f})-({(x+w)/1280:.3f},{(y+h)/564:.3f}) c=({cx/1280:.3f},{cy/564:.3f})")
