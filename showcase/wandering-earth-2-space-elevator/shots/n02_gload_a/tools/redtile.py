"""Locate red G tile in reference and render frames to measure content offset."""
import cv2, numpy as np, os, sys
ROOT = r"D:\Craft\projects\shot-replica"
shot = sys.argv[1]
frames = [int(x) for x in sys.argv[2].split(",")]

def red_centroid(img):
    b, g, r = img[:, :, 0].astype(np.int16), img[:, :, 1].astype(np.int16), img[:, :, 2].astype(np.int16)
    m = (r > 70) & (r > g + 25) & (r > b + 25)
    m = m.astype(np.uint8) * 255
    n, lab, stats, cents = cv2.connectedComponentsWithStats(m, 8)
    best = None
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if area < 200:
            continue
        if w > 3 * h or h > 3 * w:
            continue
        if best is None or area > best[0]:
            best = (area, cents[i], (x, y, w, h))
    return best

for f in frames:
    ref = cv2.imread(os.path.join(ROOT, "shots", shot, "ref", f"{f:04d}.jpg"))
    out = os.path.join(ROOT, "shots", shot, "out", "final", f"{f:04d}.png")
    ren = cv2.imread(out)
    a = red_centroid(ref)
    b = red_centroid(ren) if ren is not None else None
    def fmt(t):
        if t is None:
            return "none"
        (area, c, bb) = t
        return "c=(%.1f,%.1f) bb=%s area=%d" % (c[0], c[1], bb, area)
    print(f, "ref", fmt(a))
    if b:
        print(f, "ren", fmt(b))
        print(f, "dxy %.1f %.1f" % (b[1][0] - a[1][0], b[1][1] - a[1][1]))
