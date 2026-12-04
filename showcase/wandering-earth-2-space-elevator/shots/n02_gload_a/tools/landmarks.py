"""Detect reliable UI landmarks (red tile, orange channel buttons, bottom OPEN icon) in ref/render."""
import cv2, numpy as np, os, sys
ROOT = r"D:\Craft\projects\shot-replica"

def blobs(img, test, roi, minarea=40):
    x0, y0, x1, y1 = roi
    m = test(img[y0:y1, x0:x1]).astype(np.uint8) * 255
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    n, lab, stats, cents = cv2.connectedComponentsWithStats(m, 8)
    out = []
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if area < minarea:
            continue
        out.append((int(area), round(x0 + cents[i][0], 1), round(y0 + cents[i][1], 1), (x, y, w, h)))
    out.sort(key=lambda t: -t[0])
    return out

def is_red(im):
    b, g, r = [im[:, :, i].astype(np.int16) for i in range(3)]
    return (r > 70) & (r > g + 25) & (r > b + 25)

def is_orange(im):
    b, g, r = [im[:, :, i].astype(np.int16) for i in range(3)]
    return (r > 55) & (g > 35) & (r > b + 20) & (g > b + 8) & (r < 190)

shot, f = sys.argv[1], int(sys.argv[2])
ref = cv2.imread(os.path.join(ROOT, "shots", shot, "ref", f"{f:04d}.jpg"))
ren = cv2.imread(os.path.join(ROOT, "shots", shot, "out", "final", f"{f:04d}.png"))
tests = [("redtile", is_red, (400, 80, 1000, 250)),
         ("orange_col", is_orange, (315, 240, 470, 300)),
         ("orange_right", is_orange, (930, 100, 1010, 500))]
for name, test, roi in tests:
    print(name)
    print("  ref", blobs(ref, test, roi)[:6])
    print("  ren", blobs(ren, test, roi)[:6])
