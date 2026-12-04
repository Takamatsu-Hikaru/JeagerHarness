import cv2, numpy as np
for f in [829,840,850,860,870,880,890,900,910,920,930]:
    im=cv2.imread(f'shots/x07_topdown/ref/{f:04d}.jpg')
    hsv=cv2.cvtColor(im,cv2.COLOR_BGR2HSV)
    m=((hsv[:,:,2]<150)&(hsv[:,:,1]<100)).astype(np.uint8)*255
    # focus region around roof pad
    m[:, :180]=0; m[:, 900:]=0; m[:60,:]=0; m[480:,:]=0
    m=cv2.morphologyEx(m,cv2.MORPH_OPEN,np.ones((7,7),np.uint8))
    m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((21,21),np.uint8))
    n,lab,st,ct=cv2.connectedComponentsWithStats(m)
    if n<2: print(f,'none');continue
    i=1+np.argmax(st[1:,4])
    cnts,_=cv2.findContours((lab==i).astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    c=max(cnts,key=cv2.contourArea)
    peri=cv2.arcLength(c,True)
    ap=cv2.approxPolyDP(c,0.02*peri,True)
    print(f,'area',st[i,4],'quad',ap.reshape(-1,2).tolist())
