import cv2, numpy as np, sys
for f in (1069,1085,1100,1117,1130,1146):
    img=cv2.imread(f"shots/x08_sky/ref/{f}.jpg")
    H,W=img.shape[:2]
    g=cv2.cvtColor(img,cv2.COLOR_BGR2GRAY).astype(np.float32)
    print(f"=== {f} {W}x{H}")
    for yf in (0.05,0.2,0.35,0.5,0.65,0.8,0.95):
        y=int(yf*H)
        row=g[y]
        # sky is fairly smooth; cables are darker than local median. use local background via big blur
        bg=cv2.GaussianBlur(row[:,None],(1,41),0)[:,0]
        rel=row-bg
        dark=rel<-18
        runs=[]
        i=0
        while i<W:
            if dark[i]:
                j=i
                while j<W and dark[j]: j+=1
                runs.append((i,j-1,(i+j-1)/2,j-i))
                i=j
            else: i+=1
        runs=[r for r in runs if r[3]>=2]
        s=" ".join(f"{r[2]/W:.3f}" for r in runs)
        print(f" y={yf:.2f}: {s}")
