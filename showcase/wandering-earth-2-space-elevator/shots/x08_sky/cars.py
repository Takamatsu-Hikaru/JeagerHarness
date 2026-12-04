import cv2, numpy as np
W,H=1280,564
for f in (1069,1080,1090,1100,1110,1117,1125,1130,1138,1146):
    img=cv2.imread(f"shots/x08_sky/ref/{f}.jpg")
    g=cv2.cvtColor(img,cv2.COLOR_BGR2GRAY).astype(np.float32)
    # remove thin cable lines with a small opening
    dark=(g<80).astype(np.uint8)
    dark=cv2.morphologyEx(dark,cv2.MORPH_OPEN,np.ones((3,3),np.uint8))
    n,lab,st,cent=cv2.connectedComponentsWithStats(dark,8)
    blobs=[]
    for i in range(1,n):
        x,y,w,h,area=st[i]
        if area<30: continue
        blobs.append((area,x,y,w,h,cent[i][0]/W,cent[i][1]/H))
    blobs.sort(reverse=True)
    print(f"=== {f}")
    for b in blobs[:8]:
        print(f"  area={b[0]:5d} bbox=({b[1]},{b[2]},{b[3]}x{b[4]}) c=({b[5]:.3f},{b[6]:.3f})")
