import cv2, numpy as np
S=r"D:\Craft\projects\shot-replica\shots\n01_seat_lock"
for tag,p in (("ref","ref/0254.jpg"),("ours","out/final/0254.png")):
    im=cv2.imread(S+"\\"+p); b,g,r=im[:,:,0].astype(int),im[:,:,1].astype(int),im[:,:,2].astype(int)
    m=(r-g>12)&(r>25)&(b<g)
    m[:, :int(.5*1280)]=0; m[:, int(.75*1280):]=0
    n,lab,st,ce=cv2.connectedComponentsWithStats(m.astype(np.uint8),8)
    comps=sorted([(st[i,cv2.CC_STAT_AREA],i) for i in range(1,n)],reverse=True)[:5]
    print("==",tag)
    for a,i in comps:
        if a<40: continue
        x,y,w,h,ar=st[i]
        print(f" warm area {a} bbox ({x/1280:.3f},{y/564:.3f})-({(x+w)/1280:.3f},{(y+h)/564:.3f})")
    # pale strap on left: bright low-sat pixels x<0.35
    m2=(r+g+b)/3>70
    m2[:, int(.35*1280):]=0
    ys,xs=np.where(m2)
    if len(xs): print(" pale-left bbox", (xs.min()/1280,ys.min()/564,xs.max()/1280,ys.max()/564), "count",len(xs))
