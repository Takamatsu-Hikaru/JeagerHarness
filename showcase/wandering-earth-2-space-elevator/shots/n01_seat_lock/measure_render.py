import cv2, numpy as np, sys, os
q=sys.argv[1] if len(sys.argv)>1 else "preview"
frames=[int(x) for x in (sys.argv[2] if len(sys.argv)>2 else "254").split(",")]
for f in frames:
    im=cv2.imread(f"shots/n01_seat_lock/out/{q}/{f:04d}.png")
    if im is None: print("missing",f); continue
    h,w=im.shape[:2]; g=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
    m=(g>230).astype(np.uint8)
    n,lab,stats,cent=cv2.connectedComponentsWithStats(m,8)
    bl=[]
    for i in range(1,n):
        x,y,ww,hh,a=stats[i]
        if a>40: bl.append((a,x/w,y/h,(x+ww)/w,(y+hh)/h))
    bl.sort(reverse=True)
    print(f, "size",w,h, ["a%d %.3f,%.3f-%.3f,%.3f"%b for b in bl[:4]])
    # red blobs
    bgr=im.astype(np.int16); ex=bgr[:,:,2]-bgr[:,:,1]
    m2=((ex>70)&(bgr[:,:,2]>120)).astype(np.uint8)
    n,lab,stats,cent=cv2.connectedComponentsWithStats(m2,8)
    rl=[]
    for i in range(1,n):
        x,y,ww,hh,a=stats[i]
        if a>30: rl.append((a,x/w,y/h,(x+ww)/w,(y+hh)/h))
    rl.sort(reverse=True)
    print("   red:", ["a%d %.3f,%.3f-%.3f,%.3f"%b for b in rl[:4]])
