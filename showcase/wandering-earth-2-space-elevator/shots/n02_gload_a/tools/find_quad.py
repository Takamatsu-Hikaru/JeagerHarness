"""Find screen (bluish) quad in reference frames: mask by blue dominance, convex hull, quad fit."""
import cv2, numpy as np, os, sys
ROOT = r"D:\Craft\projects\shot-replica"

def quad_of(img, roi, thr=6):
    x0, y0, x1, y1 = roi
    sub = img[y0:y1, x0:x1].astype(np.int16)
    b, g, r = sub[:, :, 0], sub[:, :, 1], sub[:, :, 2]
    m = ((b - r > thr) & (b > 12)).astype(np.uint8) * 255
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cnts = sorted(cnts, key=cv2.contourArea, reverse=True)
    if not cnts:
        return None
    c = cnts[0]
    hull = cv2.convexHull(c)
    peri = cv2.arcLength(hull, True)
    approx = None
    for eps in (0.01, 0.02, 0.03, 0.05, 0.08):
        a = cv2.approxPolyDP(hull, eps * peri, True)
        if len(a) == 4:
            approx = a
            break
    if approx is None:
        approx = hull
    pts = approx.reshape(-1, 2) + [x0, y0]
    return pts

def order(pts):
    pts = np.array(pts, np.float32)
    s = pts.sum(1); d = pts[:, 0] - pts[:, 1]
    tl = pts[np.argmin(s)]; br = pts[np.argmax(s)]
    tr = pts[np.argmax(d)]; bl = pts[np.argmin(d)]
    return np.array([tl, tr, br, bl])

for sh, frames, roi in (
        ("n02_gload_a", (931, 950, 972), (250, 0, 1010, 564)),
        ("n03_gload_b", (1147, 1166, 1184), (200, 0, 1120, 564))):
    for f in frames:
        p = os.path.join(ROOT, "shots", sh, "ref", f"{f:04d}.jpg")
        img = cv2.imread(p, cv2.IMREAD_COLOR)
        q = quad_of(img, roi)
        if q is None or len(q) != 4:
            print(sh, f, "FAILED", None if q is None else q.tolist())
            continue
        qq = order(q)
        print(sh, f, "TL TR BR BL:",
              " ".join(f"({x:.1f},{y:.1f})" for x, y in qq))
        # size
        wtop = np.linalg.norm(qq[1] - qq[0]); wbot = np.linalg.norm(qq[2] - qq[3])
        hl = np.linalg.norm(qq[3] - qq[0]); hr = np.linalg.norm(qq[2] - qq[1])
        print("   width top/bot %.1f/%.1f height L/R %.1f/%.1f" % (wtop, wbot, hl, hr))
