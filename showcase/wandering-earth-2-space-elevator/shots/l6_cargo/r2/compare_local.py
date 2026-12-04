"""Local compare sheet for l6_cargo: reference (top) / our render (bottom), same frame number.
usage: .venv/Scripts/python shots/l6_cargo/compare_local.py 2475,2499 [--quality preview] [--out name]
"""
import argparse
import os

import cv2
import numpy as np

ROOT = r"D:\Craft\projects\shot-replica"
SHOT = "l6_cargo"

ap = argparse.ArgumentParser()
ap.add_argument("frames")
ap.add_argument("--quality", default="preview")
ap.add_argument("--out", default=None)
a = ap.parse_args()
frames = [int(x) for x in a.frames.split(",") if x.strip()]

rows = []
stats = []
for f in frames:
    ref = cv2.imread(os.path.join(ROOT, "shots", SHOT, "ref", f"{f:04d}.jpg"))
    out = cv2.imread(os.path.join(ROOT, "shots", SHOT, "out", a.quality, f"{f:04d}.png"))
    if ref is None or out is None:
        print("missing", f, ref is None, out is None)
        continue
    ref = cv2.resize(ref, (1280, 564))
    out = cv2.resize(out, (1280, 564), interpolation=cv2.INTER_CUBIC)
    gr = cv2.cvtColor(ref, cv2.COLOR_BGR2GRAY).astype(np.float32)
    go = cv2.cvtColor(out, cv2.COLOR_BGR2GRAY).astype(np.float32)
    stats.append((f, float(np.mean(np.abs(gr - go))), float(gr.mean()), float(go.mean())))
    band = np.full((26, 1280, 3), 20, np.uint8)
    cv2.putText(band, f"frame {f}", (8, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
    cv2.putText(band, "REF", (1180, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (120, 220, 120), 1, cv2.LINE_AA)
    rows += [band, ref, out]
    sep = np.full((3, 1280, 3), 40, np.uint8)
    rows.append(sep)
sheet = np.vstack(rows)
name = a.out or "cmp_" + a.quality
os.makedirs(os.path.join(ROOT, "shots", SHOT, "cmp"), exist_ok=True)
p = os.path.join(ROOT, "shots", SHOT, "cmp", name + "_" + "_".join(f"{f}" for f in frames) + ".jpg")
cv2.imwrite(p, sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])
print("wrote", p)
for f, d, rm, om in stats:
    print(f"frame {f}: mean|d|={d:.1f}  ref_mean={rm:.1f}  ours_mean={om:.1f}")
