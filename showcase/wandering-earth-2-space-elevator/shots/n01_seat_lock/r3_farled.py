import cv2, numpy as np, os
S=r"D:/Craft/projects/shot-replica/shots/n01_seat_lock"
for f in (204,214,230,237,244,250,254):
    im=cv2.imread(os.path.join(S,"ref","%04d.jpg"%f))
    b,g,r=im[:,:,0].astype(int),im[:,:,1].astype(int),im[:,:,2].astype(int)
    m=((r-np.maximum(g,b))>40)&(r>60)
    m[:, int(.12*1280):]=0
    n,lab,st,ce=cv2.connectedComponentsWithStats(m.astype(np.uint8),8)
    comps=sorted([(st[i,cv2.CC_STAT_AREA],i) for i in range(1,n)],reverse=True)[:2]
    out=[]
    for a,i in comps:
        if a<20: continue
        x,y,w,h,ar=st[i]
        out.append(f"area {a} bbox ({x/1280:.3f},{y/564:.3f})-({(x+w)/1280:.3f},{(y+h)/564:.3f})")
    print(f, out)
