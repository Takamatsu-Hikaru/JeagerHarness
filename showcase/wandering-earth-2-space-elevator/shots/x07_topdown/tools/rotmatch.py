import cv2, numpy as np
def pad_of(f):
    im=cv2.imread(f'shots/x07_topdown/ref/{f:04d}.jpg')
    return im, im[150:400, 280:700]
base, basep = pad_of(870)
bp = cv2.cvtColor(basep, cv2.COLOR_BGR2GRAY).astype(np.float32)
best=None
for f in [829,860,900,930]:
    im,_=pad_of(f)
    g=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY).astype(np.float32)
    roibest=None
    for ang in np.arange(-8,8.01,0.5):
        M=cv2.getRotationMatrix2D((bp.shape[1]/2,bp.shape[0]/2),ang,1.0)
        t=cv2.warpAffine(bp,M,(bp.shape[1],bp.shape[0]),borderValue=0)
        # search region
        res=cv2.matchTemplate(g[100:460,230:760],t,cv2.TM_CCOEFF_NORMED)
        mn,mx,mnl,mxl=cv2.minMaxLoc(res)
        if roibest is None or mx>roibest[0]: roibest=(mx,ang,mxl)
    print(f,'score %.3f ang %+.1f loc'%roibest[0:2],roibest[2])
