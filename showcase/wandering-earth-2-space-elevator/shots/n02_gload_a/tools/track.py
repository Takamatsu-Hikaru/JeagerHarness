import cv2, numpy as np, sys
shot, f0, f1 = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
regions = [tuple(map(int, r.split(','))) for r in sys.argv[4:]]  # x0,y0,x1,y1 ...
img0 = cv2.imread(f"shots/{shot}/ref/{f0:04d}.jpg", cv2.IMREAD_GRAYSCALE)
tpls = [img0[y0:y1, x0:x1] for (x0,y0,x1,y1) in regions]
def subpix(res, mx, my):
    if 0 < mx < res.shape[1]-1 and 0 < my < res.shape[0]-1:
        dx = 0.5*(res[my, mx-1]-res[my, mx+1])/(res[my, mx-1]-2*res[my, mx]+res[my, mx+1])
        dy = 0.5*(res[my-1, mx]-res[my+1, mx])/(res[my-1, mx]-2*res[my, mx]+res[my+1, mx])
        return dx, dy
    return 0.0, 0.0
print("frame " + " ".join(f"[{i}]dx dy ncc" for i in range(len(regions))))
allpos=[]
for f in range(f0, f1+1):
    img = cv2.imread(f"shots/{shot}/ref/{f:04d}.jpg", cv2.IMREAD_GRAYSCALE)
    row=[]
    for i,t in enumerate(tpls):
        res = cv2.matchTemplate(img, t, cv2.TM_CCOEFF_NORMED)
        _,mv,_,ml = cv2.minMaxLoc(res)
        dx,dy = subpix(res, ml[0], ml[1])
        row.append((ml[0]+dx - regions[i][0], ml[1]+dy - regions[i][1], mv))
    allpos.append(row)
    print(f, " ".join("%6.2f %6.2f %.3f" % r for r in row))
arr=np.array([[ (r[0],r[1]) for r in row] for row in allpos])
for i in range(len(regions)):
    x=arr[:,i,0]; y=arr[:,i,1]
    print("reg%d: dx mean %.2f std %.2f range %.2f; dy mean %.2f std %.2f range %.2f" % (i, x.mean(),x.std(),x.max()-x.min(), y.mean(),y.std(),y.max()-y.min()))
if len(regions)>1:
    # relative bottom-top: scale/rotation proxy
    d=np.hypot(arr[:,1,0]-arr[:,0,0], arr[:,1,1]-arr[:,0,1])
    print("A-B distance mean %.2f std %.3f (px)" % (d.mean(), d.std()))
