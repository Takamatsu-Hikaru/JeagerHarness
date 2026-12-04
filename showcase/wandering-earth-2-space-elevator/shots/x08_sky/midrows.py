import cv2, numpy as np
W,H=1280,564
for f in range(1069,1147,4):
    img=cv2.imread(f"shots/x08_sky/ref/{f}.jpg")
    g=cv2.cvtColor(img,cv2.COLOR_BGR2GRAY).astype(np.float32)
    row=g[282]
    bg=cv2.GaussianBlur(row[:,None],(1,61),0)[:,0]
    dark=(row-bg)<-16
    runs=[]; i=17
    while i<W-17:
        if dark[i]:
            j=i
            while j<W-17 and dark[j]: j+=1
            if j-i>=2: runs.append(round((i+j-1)/2/W,3))
            i=j
        else: i+=1
    print(f, " ".join(f"{x:.3f}" for x in runs))
