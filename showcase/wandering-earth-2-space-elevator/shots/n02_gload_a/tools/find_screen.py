"""Find physical screen rect in reference frames by flood-fill from a margin seed (dark blue)."""
import cv2, numpy as np, os
ROOT = r"D:\Craft\projects\shot-replica"
cmp = os.path.join(ROOT, "shots", "n02_gload_a", "cmp")

def flood_quad(img, seed, tol):
    h, w = img.shape[:2]
    mask = np.zeros((h + 2, w + 2), np.uint8)
    ff = img.copy()
    cv2.floodFill(ff, mask, seed, (0, 255, 0), (tol,)*3, (tol,)*3,
                  flags=4 | cv2.FLOODFILL_FIXED_RANGE)
    m = mask[1:-1, 1:-1]
    ys, xs = np.where(m > 0)
    if len(xs) < 1000:
        return None, None
    pts = np.stack([xs, ys], 1).astype(np.float32)
    hull = cv2.convexHull(pts)
    peri = cv2.arcLength(hull, True)
    for eps in (0.01, 0.02, 0.03, 0.05):
        a = cv2.approxPolyDP(hull, eps * peri, True)
        if len(a) == 4:
            break
    else:
        a = hull
    return a.reshape(-1, 2), m

def order(pts):
    pts = np.array(pts, np.float32)
    s = pts.sum(1); d = pts[:, 0] - pts[:, 1]
    return np.array([pts[np.argmin(s)], pts[np.argmax(d)], pts[np.argmax(s)], pts[np.argmin(d)]])

tests = [("n02_gload_a", f, (650, 55), 12) for f in (931, 950, 972)] + \
        [("n03_gload_b", f, (650, 35), 12) for f in (1147, 1166, 1184)]
for sh, f, seed, tol in tests:
    p = os.path.join(ROOT, "shots", sh, "ref", f"{f:04d}.jpg")
    img = cv2.imread(p)
    q, m = flood_quad(img, seed, tol)
    if q is None or len(q) != 4:
        print(sh, f, "FAIL", None if q is None else len(q)); continue
    qq = order(q)
    print(sh, f, "TL TR BR BL:", " ".join(f"({x:.0f},{y:.0f})" for x, y in qq))
    vis = img.copy()
    cv2.polylines(vis, [qq.astype(np.int32)], True, (0, 0, 255), 2)
    for i, (x, y) in enumerate(qq):
        cv2.circle(vis, (int(x), int(y)), 4, (0, 255, 0), -1)
    cv2.imwrite(os.path.join(cmp, f"r2_seed_{f}.png"), vis)
    if m is not None:
        cv2.imwrite(os.path.join(cmp, f"r2_seedmask_{f}.png"), m)
