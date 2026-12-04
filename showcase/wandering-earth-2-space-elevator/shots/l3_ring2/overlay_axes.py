"""Project world axes through the SfM camera onto reference frames (analysis)."""
import json, math, os
import numpy as np
from PIL import Image, ImageDraw

ROOT = r"D:\Craft\projects\shot-replica\shots\l3_ring2"
KEYS = json.load(open(os.path.join(ROOT, "sfm", "keys_0.json")))
FP = 52.331654070113345 / 36.0 * 1280.0

def keyat(f):
    fs = [q["f"] for q in KEYS]
    i = int(np.searchsorted(fs, f)); i = min(i, len(KEYS) - 1)
    if fs[i] == f:
        return KEYS[i]
    a, b = KEYS[i - 1], KEYS[i]
    t = (f - a["f"]) / (b["f"] - a["f"])
    return {"loc": [x + (y - x) * t for x, y in zip(a["loc"], b["loc"])],
            "rot": [x + (y - x) * t for x, y in zip(a["rot"], b["rot"])]}

def R_of(rot):
    rx, ry, rz = [math.radians(v) for v in rot]
    cx, sx = math.cos(rx), math.sin(rx); cy, sy = math.cos(ry), math.sin(ry); cz, sz = math.cos(rz), math.sin(rz)
    return (np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
            @ np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
            @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]]))

def project(f, P):
    q = keyat(f); R = R_of(q["rot"]); C = np.array(q["loc"])
    V = R.T @ (np.asarray(P, float) - C)
    if V[2] >= 0:
        return None
    return 640 + FP * V[0] / (-V[2]), 282 - FP * V[1] / (-V[2])

for f in (1990, 2010, 2030, 2050, 2090, 2110):
    im = Image.open(os.path.join(ROOT, "ref", f"{f:04d}.jpg")).convert("RGB")
    d = ImageDraw.Draw(im)
    C = np.array(keyat(f)["loc"])
    axes = [("+X", (1, 0, 0), (255, 80, 80)), ("+Y", (0, 1, 0), (80, 255, 80)), ("+Z", (0, 0, 1), (80, 160, 255))]
    for name, ax, col in axes:
        pts = []
        for t in np.linspace(0, 300, 61):
            s = project(f, C + np.array(ax) * t)
            if s is not None:
                pts.append(s)
        if len(pts) > 1:
            d.line(pts, fill=col, width=2)
            d.text((pts[-1][0] - 30, pts[-1][1] - 12), name, fill=col)
    # mark world origin and grid lines on z=0 plane
    o = project(f, (0, 0, 0))
    if o:
        d.ellipse([o[0] - 5, o[1] - 5, o[0] + 5, o[1] + 5], outline=(255, 255, 0), width=2)
        d.text((o[0] + 8, o[1]), "origin", fill=(255, 255, 0))
    for gx in range(-100, 101, 25):
        pts = [project(f, (gx, gy, 0)) for gy in range(-150, 151, 10)]
        pts = [p for p in pts if p]
        if len(pts) > 1:
            d.line(pts, fill=(70, 70, 70), width=1)
    im.save(os.path.join(ROOT, f"ax_{f:04d}.jpg"), quality=88)
    print(f)
