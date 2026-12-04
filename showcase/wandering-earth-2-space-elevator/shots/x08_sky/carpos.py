import cv2, numpy as np
W,H=1280,564
def blobs(path):
    img=cv2.imread(path); g=cv2.cvtColor(img,cv2.COLOR_BGR2GRAY).astype(np.float32)
    dark=(g<85).astype(np.uint8)
    dark=cv2.morphologyEx(dark,cv2.MORPH_OPEN,np.ones((3,3),np.uint8))
    n,lab,st,cent=cv2.connectedComponentsWithStats(dark,8)
    out=[]
    for i in range(1,n):
        x,y,w,h,area=st[i]
        if 60<area<40000 and 8<w<220 and 6<h<120:
            out.append((int(area),int(x+w/2),int(y+h/2),int(w),int(h)))
    out.sort(reverse=True)
    return out[:4]
for f in (1069,1085,1101,1117,1130,1146):
    r=blobs(f"shots/x08_sky/ref/{f}.jpg")
    o=blobs(f"shots/x08_sky/out/final/{f}.png")
    print(f,"REF",r[:2],"OURS",o[:2])
