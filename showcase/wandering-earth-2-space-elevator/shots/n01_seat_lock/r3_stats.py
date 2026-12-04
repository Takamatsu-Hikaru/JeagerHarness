import cv2, numpy as np
S=r"D:\Craft\projects\shot-replica\shots\n01_seat_lock"
regions={"gap":(0.52,0.62,0.10,0.50),"houseR":(0.63,0.77,0.20,0.50),"lowerMid":(0.42,0.62,0.72,0.95),
 "leftBol":(0.02,0.16,0.20,0.60),"gapLow":(0.52,0.67,0.55,0.70),"whole":(0.0,1.0,0.0,1.0)}
for tag,path in (("ref","ref/0254.jpg"),("ours","out/final/0254.png")):
    im=cv2.imread(S+"\\"+path); g=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
    print("==",tag)
    for name,(x0,x1,y0,y1) in regions.items():
        r=im[int(y0*564):int(y1*564), int(x0*1280):int(x1*1280)]
        b,gg,rr=r[:,:,0].mean(),r[:,:,1].mean(),r[:,:,2].mean()
        q=g[int(y0*564):int(y1*564), int(x0*1280):int(x1*1280)]
        print(f" {name:8s} rgb=({rr:.1f},{gg:.1f},{b:.1f}) gray mean {q.mean():.1f} p50 {np.median(q):.0f} p95 {np.percentile(q,95):.0f}")
