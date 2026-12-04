import cv2, numpy as np, sys
# dark pad mask per frame -> minAreaRect angle/size/centre
for f in [829,840,850,860,870,880,890,900,910,920,930]:
    im = cv2.imread(f'shots/x07_topdown/ref/{f:04d}.jpg')
    hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
    # dark, desaturated grey pad
    m = ((hsv[:,:,2] < 120) & (hsv[:,:,1] < 90)).astype(np.uint8)*255
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((9,9),np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((15,15),np.uint8))
    n,lab,stats,cent = cv2.connectedComponentsWithStats(m)
    if n<2: print(f,'none'); continue
    i = 1+np.argmax(stats[1:,4])
    cnts,_ = cv2.findContours((lab==i).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    c = max(cnts,key=cv2.contourArea)
    (cx,cy),(w,h),ang = cv2.minAreaRect(c)
    print(f, 'area%5d'%stats[i,4], 'c=(%.0f,%.0f)'%(cx,cy), 'wh=(%.0f,%.0f)'%(w,h), 'ang=%+.1f'%ang)
