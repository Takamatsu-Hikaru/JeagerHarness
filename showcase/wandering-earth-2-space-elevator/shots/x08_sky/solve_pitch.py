import cv2, numpy as np, json
np.random.seed(0)
W,H=1280,564; FX=1088.0
RES={}
for f in range(1069,1147,2):
    img=cv2.imread(f"shots/x08_sky/ref/{f}.jpg")
    g=cv2.cvtColor(img,cv2.COLOR_BGR2GRAY).astype(np.float32)
    bg=cv2.medianBlur(g.astype(np.uint8),31).astype(np.float32)
    m=((g-bg)<-14).astype(np.uint8)*255
    m[:12]=0; m[H-18:]=0; m[:, :16]=0; m[:, W-16:]=0
    lines=cv2.HoughLinesP(m,1,np.pi/720,threshold=100,minLineLength=200,maxLineGap=30)
    if lines is None: continue
    segs=[tuple(int(v) for v in l) for l in np.asarray(lines).reshape(-1,4)]
    segs=[s for s in segs if abs(s[3]-s[1])>80 and abs(s[2]-s[0])/abs(s[3]-s[1])<0.7]
    AB=[]
    for x1,y1,x2,y2 in segs:
        a=(x2-x1)/(y2-y1); c=x1-a*y1
        AB.append((a,c))
    if len(AB)<8: continue
    A=np.array([[1.0,-a] for a,c in AB]); rhs=np.array([c for a,c in AB])
    pa=np.array([a for a,c in AB]); norm=np.sqrt(1+pa**2)
    best=None
    for it in range(8000):
        i,j=np.random.choice(len(AB),2,replace=False)
        M=np.array([[1.0,-AB[i][0]],[1.0,-AB[j][0]]]); r=np.array([AB[i][1],AB[j][1]])
        if abs(np.linalg.det(M))<1e-9: continue
        X,Y=np.linalg.solve(M,r)
        if not (-3000<X<4600 and -30000<Y<300): continue
        d=np.abs(A@np.array([X,Y])-rhs)/norm
        inl=(d<4).sum()
        if best is None or inl>best[0]: best=(inl,X,Y)
    inl,X,Y=best
    d=np.abs(A@np.array([X,Y])-rhs)/norm
    sel=d<5
    if sel.sum()<8: continue
    X2,Y2=np.linalg.lstsq(A[sel],rhs[sel],rcond=None)[0]
    pitch=90-np.degrees(np.arctan2(np.hypot(X2-640,Y2-282),FX))
    yh=282+FX*np.tan(np.radians(pitch))
    RES[f]=dict(vp=[round(float(X2),1),round(float(Y2),1)],pitch=round(float(pitch),3),
                yh=round(float(yh),1),inl=int(sel.sum()))
    print(f"{f}: pitch={pitch:6.2f} vp=({X2:7.1f},{Y2:8.1f}) inl={sel.sum():3d} yh={yh:7.1f}")
json.dump(RES, open("shots/x08_sky/pitch.json","w"), indent=1)
