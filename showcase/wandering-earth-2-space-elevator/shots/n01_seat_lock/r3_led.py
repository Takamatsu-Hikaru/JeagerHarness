import cv2, numpy as np
S=r"D:\Craft\projects\shot-replica\shots\n01_seat_lock"
boxes={"Rled":(0.760,0.812,0.540,0.664),"Lled":(0.280,0.330,0.555,0.675),"badgeR":(0.638,0.680,0.058,0.192)}
for tag,p in (("ref","ref/0254.jpg"),("ours","out/final/0254.png")):
    im=cv2.imread(S+"\\"+p)
    print("==",tag)
    for n,(x0,x1,y0,y1) in boxes.items():
        r=im[int(y0*564):int(y1*564), int(x0*1280):int(x1*1280)].reshape(-1,3)
        b,g,rr=r[:,0],r[:,1],r[:,2]
        red=(rr.astype(int)-np.maximum(g,b)).astype(int)
        idx=np.argsort(red)[-8:]
        print(f" {n}: mean rgb=({rr.mean():.0f},{g.mean():.0f},{b.mean():.0f}) max R={rr.max()} hottest rgb=", [tuple(int(v) for v in r[i][::-1]) for i in idx[-3:]])
