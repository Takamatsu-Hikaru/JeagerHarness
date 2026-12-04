import cv2, numpy as np, sys
shot, f0, f1 = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
roi = tuple(map(int, sys.argv[4:8]))  # x0 y0 x1 y1
g0 = cv2.imread(f"shots/{shot}/out/preview/{f0:04d}.png", cv2.IMREAD_GRAYSCALE)
mask = np.zeros_like(g0); x0,y0,x1,y1 = roi; mask[y0:y1, x0:x1] = 255
p0 = cv2.goodFeaturesToTrack(g0, 400, 0.005, 6, mask=mask)
prev = g0; pts = p0.copy()
cum = np.zeros(2); rows=[]
for f in range(f0+1, f1+1):
    img = cv2.imread(f"shots/{shot}/out/preview/{f:04d}.png", cv2.IMREAD_GRAYSCALE)
    p1, st, err = cv2.calcOpticalFlowPyrLK(prev, img, pts, None, winSize=(21,21), maxLevel=3,
                                           criteria=(cv2.TERM_CRITERIA_EPS|cv2.TERM_CRITERIA_COUNT,30,0.01))
    st = st.ravel()==1; e = err.ravel()
    good = st & (e < 12)
    d = (p1[good] - pts[good]).reshape(-1,2)
    # robust: median; also spread
    med = np.median(d, axis=0) if len(d) else np.array([0.,0.])
    cum += med
    rows.append((f, med[0], med[1], np.percentile(np.abs(d[:,0]-med[0]),75) if len(d) else 0, len(d)))
    prev = img; pts = p1[good].reshape(-1,1,2)
print("frame  dx     dy    spread_x  n")
for r in rows: print("%d %6.2f %6.2f %6.2f %4d" % r)
dx = np.array([r[1] for r in rows]); dy=np.array([r[2] for r in rows])
print("per-frame step px: dx mean %.2f std %.2f max %.2f | dy mean %.2f std %.2f max %.2f" % (dx.mean(), dx.std(), np.abs(dx).max(), dy.mean(), dy.std(), np.abs(dy).max()))
print("cumulative range dx %.1f..%.1f dy %.1f..%.1f" % (np.cumsum(dx).min(), np.cumsum(dx).max(), np.cumsum(dy).min(), np.cumsum(dy).max()))
