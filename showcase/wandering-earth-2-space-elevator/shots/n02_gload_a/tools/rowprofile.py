"""Row/column brightness profile peaks in the screen area: ref vs render."""
import cv2, numpy as np, os, sys
ROOT = r"D:\Craft\projects\shot-replica"
shot = sys.argv[1]; rf, nf = int(sys.argv[2]), int(sys.argv[3])
x0, y0, x1, y1 = [int(v) for v in sys.argv[4].split(",")]

def prof(img):
    g = cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY).astype(np.float32)
    r = g.mean(1)
    return r

def peaks(r, thresh):
    out = []
    for i in range(2, len(r) - 2):
        if r[i] > thresh and r[i] >= r[i-1] and r[i] > r[i+1] and r[i] > r[i-2] + 3 and r[i] > r[i+2] + 3:
            out.append((y0 + i, round(float(r[i]), 1)))
    return out

ref = cv2.imread(os.path.join(ROOT, "shots", shot, "ref", f"{rf:04d}.jpg"))
ren = cv2.imread(os.path.join(ROOT, "shots", shot, "out", "final", f"{nf:04d}.png"))
for tag, img in (("ref", ref), ("ren", ren)):
    r = prof(img)
    p = peaks(r, 22)
    print(tag, "row peaks:", p)
    c = cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY).astype(np.float32).mean(0)
    pc = peaks(c, 22)
    print(tag, "col peaks:", pc)
