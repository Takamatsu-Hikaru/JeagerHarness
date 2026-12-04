"""UI content bbox (bright pixels) inside the monitor area, ref vs render."""
import cv2, numpy as np, os, sys
ROOT = r"D:\Craft\projects\shot-replica"

def bbox(img, roi, thr):
    x0, y0, x1, y1 = roi
    g = cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
    m = (g > thr).astype(np.uint8)
    # keep only rows/cols with enough bright pixels (content lines)
    ys, xs = np.where(m > 0)
    if len(xs) == 0:
        return None
    return (x0 + xs.min(), y0 + ys.min(), x0 + xs.max(), y0 + ys.max(),
            int(m.sum()))

def rowwidths(img, roi, thr):
    x0, y0, x1, y1 = roi
    g = cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
    m = (g > thr).astype(np.uint8)
    rows = m.sum(1)
    return [(y0 + i, int(v)) for i, v in enumerate(rows)]

shot = sys.argv[1]; frames = [int(x) for x in sys.argv[2].split(",")]
roi = tuple(int(x) for x in sys.argv[3].split(","))
thr = int(sys.argv[4]) if len(sys.argv) > 4 else 80
for f in frames:
    ref = cv2.imread(os.path.join(ROOT, "shots", shot, "ref", f"{f:04d}.jpg"))
    ren = cv2.imread(os.path.join(ROOT, "shots", shot, "out", "final", f"{f:04d}.png"))
    print(f, "ref", bbox(ref, roi, thr))
    print(f, "ren", bbox(ren, roi, thr))
    # top/bottom first and last rows with > 40 bright px
    for tag, im in (("ref", ref), ("ren", ren)):
        rw = rowwidths(im, roi, thr)
        sig = [y for y, v in rw if v > 40]
        if sig:
            print("   ", tag, "rows>40 from", sig[0], "to", sig[-1])
