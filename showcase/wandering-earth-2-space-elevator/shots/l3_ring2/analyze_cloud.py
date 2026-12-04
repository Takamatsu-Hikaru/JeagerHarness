"""Analyse the l3_ring2 SfM landmark cloud: projections + clustering (analysis only)."""
import sys, struct
import numpy as np
from PIL import Image, ImageDraw

PLY = r"D:\Craft\projects\shot-replica\shots\l3_ring2\sfm\points_0.ply"
OUT = r"D:\Craft\projects\shot-replica\shots\l3_ring2\cloud_bounds.txt"

def read(path):
    with open(path, "rb") as f:
        header = []
        for line in f:
            header.append(line.decode().strip())
            if header[-1] == "end_header":
                break
        count = int([h for h in header if h.startswith("element vertex")][0].split()[-1])
        data = np.fromfile(f, dtype=[("xyz", "<f4", (3,)), ("rgb", "u1", (3,))])
    return data["xyz"].astype(float), data["rgb"]

pts, rgb = read(PLY)
print("n", len(pts))
print("min", pts.min(0), "max", pts.max(0))
print("median", np.median(pts, 0))
lines = [f"n={len(pts)}", f"min={pts.min(0)}", f"max={pts.max(0)}", f"median={np.median(pts,0)}"]

def proj(a, b, out, size=900, names=("", "")):
    lo = pts[:, [a, b]].min(0); hi = pts[:, [a, b]].max(0)
    span = max((hi - lo).max(), 1e-6)
    img = Image.new("RGB", (size, size), (0, 0, 0))
    d = ImageDraw.Draw(img)
    for p, c in zip(pts, rgb):
        u = int((p[a] - lo[0]) / span * (size - 20)) + 10
        v = int((p[b] - lo[1]) / span * (size - 20)) + 10
        v = size - v
        d.ellipse([u - 1, v - 1, u + 1, v + 1], fill=tuple(int(x) for x in c))
    d.text((10, 10), f"{names[0]} (h) vs {names[1]} (v)  span {span:.1f}", fill=(255, 255, 0))
    img.save(out)
    print("saved", out, lo, hi)

proj(0, 1, r"D:\Craft\projects\shot-replica\shots\l3_ring2\cloud_xy.png", names=("X", "Y"))
proj(0, 2, r"D:\Craft\projects\shot-replica\shots\l3_ring2\cloud_xz.png", names=("X", "Z"))
proj(1, 2, r"D:\Craft\projects\shot-replica\shots\l3_ring2\cloud_yz.png", names=("Y", "Z"))
open(OUT, "w").write("\n".join(lines))
