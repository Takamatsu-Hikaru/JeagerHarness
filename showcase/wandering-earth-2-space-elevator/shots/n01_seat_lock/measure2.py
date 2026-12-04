import cv2, numpy as np, os
D="shots/n01_seat_lock/ref"
def bbox(mask):
    ys,xs=np.nonzero(mask)
    if len(xs)<20: return None
    return xs.min()/1280, ys.min()/564, (xs.max()+1)/1280, (ys.max()+1)/564, xs.mean()/1280, ys.mean()/564, len(xs)
print("== left emblem (max>110, region x .30-.56 y 0-.30) ==")
for f in range(204,255,2):
    im=cv2.imread(os.path.join(D,f"{f:04d}.jpg"))
    h,w=im.shape[:2]
    reg=im[int(0*h):int(.30*h), int(.30*w):int(.56*w)]
    mx=reg.max(axis=2)
    m=(mx>110)&(reg[:,:,2]<210)  # exclude red LED
    b=bbox(m)
    if b: print(f, "bbox %.3f %.3f %.3f %.3f c %.3f %.3f n=%d"%(b[0]+.30,b[1],b[2]+.30,b[3],b[4]+.30,b[5],b[6]))
print("== right emblem centroid all frames (max>200) ==")
for f in range(204,255):
    im=cv2.imread(os.path.join(D,f"{f:04d}.jpg")); h,w=im.shape[:2]
    reg=im[:int(.30*h), int(.55*w):]
    m=reg.max(axis=2)>200
    b=bbox(m)
    if b: print(f, "c %.4f %.4f  w %.3f h %.3f n %d"%(b[4]+.55,b[5],b[2]-b[0],b[3]-b[1],b[6]))
    else: print(f,"none")
print("== LED bboxes after 237 (red excess >35) ==")
for f in range(235,255):
    im=cv2.imread(os.path.join(D,f"{f:04d}.jpg")).astype(np.int16); h,w=im.shape[:2]
    ex=im[:,:,2]-np.maximum(im[:,:,1],0)
    m=(ex>40)&(im[:,:,2]>70)
    n,lab,stats,cent=cv2.connectedComponentsWithStats(m.astype(np.uint8),8)
    out=[]
    for i in range(1,n):
        x,y,ww,hh,a=stats[i]
        if a>40:
            out.append((a,x/1280,y/564,(x+ww)/1280,(y+hh)/564))
    out.sort(reverse=True)
    print(f, ["a%d (%.3f,%.3f)-(%.3f,%.3f)"%o for o in out[:4]])
