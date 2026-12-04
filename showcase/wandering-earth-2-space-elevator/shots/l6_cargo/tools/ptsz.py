"""ptsz.py out.jpg frame ymin -- project points with y>ymin colored by z (red high .. blue low) + labels"""
import sys, numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, r"D:\Craft\projects\shot-replica\shots\l6_cargo\tools")
import camlib as C
out, f, ymin = sys.argv[1], int(sys.argv[2]), float(sys.argv[3])
key = sys.argv[4] if len(sys.argv) > 4 else "z"
P, _ = C.points_local()
im = Image.open(rf"D:\Craft\projects\shot-replica\shots\l6_cargo\ref\{f}.jpg").convert("RGB")
im = Image.blend(im, Image.new("RGB", im.size), 0.35)
dr = ImageDraw.Draw(im)
uv, d = C.project(f, P)
idx = {"x": 0, "y": 1, "z": 2}[key]
lo, hi = {"z": (-40, 8), "y": (-25, 25), "x": (-150, 60)}[key]
for (u, v), dd, p in zip(uv, d, P):
    if dd <= 0 or p[1] < ymin or not (0 <= u < 1280 and 0 <= v < 564): continue
    t = min(max((p[idx] - lo) / (hi - lo), 0), 1)
    col = (int(255 * t), int(255 * (1 - abs(t - 0.5) * 2)), int(255 * (1 - t)))
    dr.rectangle((u - 1, v - 1, u + 1, v + 1), fill=col)
for i in range(7):
    t = i / 6; val = lo + t * (hi - lo)
    col = (int(255 * t), int(255 * (1 - abs(t - 0.5) * 2)), int(255 * (1 - t)))
    dr.rectangle((10, 400 - i * 20, 24, 414 - i * 20), fill=col); dr.text((28, 401 - i * 20), "%s=%.0f" % (key, val), fill=(255, 255, 255))
im.save(out, quality=92)
