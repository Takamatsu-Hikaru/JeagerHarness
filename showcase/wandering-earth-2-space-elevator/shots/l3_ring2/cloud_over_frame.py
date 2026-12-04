"""Project the whole SfM cloud with a chosen camera (possibly from another frame) onto a reference frame."""
import json, math, os, sys
import numpy as np
from PIL import Image, ImageDraw

ROOT = r"D:\Craft\projects\shot-replica\shots\l3_ring2"
KEYS = json.load(open(os.path.join(ROOT, "sfm", "keys_0.json")))
FP = 52.331654070113345 / 36.0 * 1280.0

def read_ply(path):
    with open(path, "rb") as f:
        h = []
        for line in f:
            h.append(line.decode().strip())
            if h[-1] == "end_header":
                break
        d = np.fromfile(f, dtype=[("xyz", "<f4", (3,)), ("rgb", "u1", (3,))])
    return d["xyz"].astype(float), d["rgb"]

PTS, RGB = read_ply(os.path.join(ROOT, "sfm", "points_0.ply"))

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

def project(key, P):
    R = R_of(key["rot"]); C = np.array(key["loc"])
    V = (P - C) @ R
    z = -V[:, 2]
    out = np.full((len(P), 2), np.nan)
    ok = z > 1e-6
    out[ok, 0] = 640 + FP * V[ok, 0] / z[ok]
    out[ok, 1] = 282 - FP * V[ok, 1] / z[ok]
    return out, ok

pairs = [(2036, 2038), (2038, 2036), (2030, 2038), (2038, 2030)]
for target_f, cam_f in pairs:
    im = Image.open(os.path.join(ROOT, "ref", f"{target_f:04d}.jpg")).convert("RGB")
    d = ImageDraw.Draw(im)
    uv, ok = project(keyat(cam_f), PTS)
    n = 0
    for (u, v), k in zip(uv, ok):
        if k and 0 <= u < 1280 and 0 <= v < 564:
            d.ellipse([u - 1, v - 1, u + 1, v + 1], outline=(0, 255, 120))
            n += 1
    d.text((10, 10), f"frame {target_f}, camera {cam_f}, {n} pts", fill=(255, 255, 0))
    im.save(os.path.join(ROOT, f"cc_{target_f}_cam{cam_f}.jpg"), quality=88)
    print(target_f, cam_f, n)
