"""Draw candidate ring circles projected through the SfM camera onto reference frames (analysis)."""
import json, math, os
import numpy as np
from PIL import Image, ImageDraw

ROOT = r"D:\Craft\projects\shot-replica\shots\l3_ring2"
KEYS = json.load(open(os.path.join(ROOT, "sfm", "keys_0.json")))
FP = 52.331654070113345 / 36.0 * 1280.0
W, H = 1280, 564

def keyat(f):
    fs = [q["f"] for q in KEYS]
    i = int(np.searchsorted(fs, f)); i = min(i, len(KEYS) - 1)
    if fs[i] == f:
        return KEYS[i]
    a, b = KEYS[i - 1], KEYS[i]
    t = (f - a["f"]) / (b["f"] - a["f"])
    return {"loc": [x + (y - x) * t for x, y in zip(a["loc"], b["loc"])],
            "rot": [x + (y - x) * t for x, y in zip(a["rot"], b["rot"])], "lens": a.get("lens", 52.33)}

def R_of(rot):
    rx, ry, rz = [math.radians(v) for v in rot]
    cx, sx = math.cos(rx), math.sin(rx); cy, sy = math.cos(ry), math.sin(ry); cz, sz = math.cos(rz), math.sin(rz)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx

def project(f, P):
    q = keyat(f); R = R_of(q["rot"]); C = np.array(q["loc"])
    V = R.T @ (np.asarray(P, float) - C)
    if V[2] >= 0:
        return None
    return 640 + FP * V[0] / (-V[2]), 282 - FP * V[1] / (-V[2])

def circle(c, r, n=96):
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n
        out.append((c[0] + r * math.cos(a), c[1] + r * math.sin(a), c[2]))
    return out

CANDS = [
    ("A_z-40_c27-19_r38", (27, -19, -40), 38, (255, 80, 80)),
    ("A_z-40_c27-19_r48", (27, -19, -40), 48, (255, 180, 60)),
    ("B_z4_c00_r60", (0, 0, 4), 60, (80, 255, 80)),
    ("B_z4_c00_r38", (0, 0, 4), 38, (80, 200, 255)),
    ("B_z4_c00_r25", (0, 0, 4), 25, (255, 80, 255)),
]
for f in (1990, 2010, 2025, 2030, 2040, 2050, 2060, 2075, 2090, 2100, 2110, 2114):
    im = Image.open(os.path.join(ROOT, "ref", f"{f:04d}.jpg")).convert("RGB")
    d = ImageDraw.Draw(im)
    for name, c, r, col in CANDS:
        pts = []
        for p in circle(c, r):
            s = project(f, p)
            if s is not None:
                pts.append(s)
        if len(pts) > 2:
            d.line(pts + [pts[0]], fill=col, width=2)
            d.text((pts[0][0] + 3, pts[0][1]), name.split("_")[0] + ("%.0f" % r), fill=col)
    im.save(os.path.join(ROOT, f"ov_{f:04d}.jpg"), quality=88)
    print(f, "saved")
