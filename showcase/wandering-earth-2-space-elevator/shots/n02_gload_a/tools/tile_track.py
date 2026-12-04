"""Track red G tile centroid through a shot's reference frames; print px track + json."""
import cv2, numpy as np, os, sys, json
ROOT = r"D:\Craft\projects\shot-replica"
shot = sys.argv[1]; f0 = int(sys.argv[2]); f1 = int(sys.argv[3])

def red_centroid(img):
    b, g, r = img[:, :, 0].astype(np.int16), img[:, :, 1].astype(np.int16), img[:, :, 2].astype(np.int16)
    m = ((r > 70) & (r > g + 25) & (r > b + 25)).astype(np.uint8) * 255
    n, lab, stats, cents = cv2.connectedComponentsWithStats(m, 8)
    best = None
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if area < 150 or w > 4 * h or h > 4 * w:
            continue
        if best is None or area > best[0]:
            best = (area, (float(cents[i][0]), float(cents[i][1])), (int(x), int(y), int(w), int(h)))
    return best

rows = []
for f in range(f0, f1 + 1):
    img = cv2.imread(os.path.join(ROOT, "shots", shot, "ref", f"{f:04d}.jpg"))
    b = red_centroid(img)
    if b is None:
        rows.append({"f": f, "x": None, "y": None})
        continue
    rows.append({"f": f, "x": round(float(b[1][0]), 2), "y": round(float(b[1][1]), 2),
                 "w": int(b[2][2]), "h": int(b[2][3]), "area": int(b[0])})
xs = [r["x"] for r in rows if r["x"] is not None]
ys = [r["y"] for r in rows if r["y"] is not None]
print("frames", len(rows), "found", len(xs))
print("x mean %.2f std %.2f range %.2f..%.2f" % (np.mean(xs), np.std(xs), min(xs), max(xs)))
print("y mean %.2f std %.2f range %.2f..%.2f" % (np.mean(ys), np.std(ys), min(ys), max(ys)))
print("w mean %.2f h mean %.2f" % (np.mean([r['w'] for r in rows if r['x']]), np.mean([r['h'] for r in rows if r['x']])))
print("frame x y  (dx dy from first)")
x0, y0 = xs[0], ys[0]
for r in rows:
    if r["x"] is None:
        print(r["f"], "MISS"); continue
    print("%d %7.2f %7.2f  (%+5.2f %+5.2f)" % (r["f"], r["x"], r["y"], r["x"] - x0, r["y"] - y0))
out = os.path.join(ROOT, "shots", shot, "cmp", "tile_track.json")
json.dump(rows, open(out, "w"), indent=0)
print("wrote", out)
