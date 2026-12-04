"""Local compare sheet (tools/compare.py does not exist yet).
usage: .venv/Scripts/python shots/x04_clamp/compare_local.py <frames comma> [quality] [outname]
Writes shots/x04_clamp/cmp/cmp_<outname|local_quality>.jpg: reference top / render bottom.
Prints per-frame mean abs luminance difference and edge overlap."""
import os
import sys

import numpy as np
import cv2
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
frames = [int(x) for x in (sys.argv[1] if len(sys.argv) > 1 else "294").split(",")]
quality = sys.argv[2] if len(sys.argv) > 2 else "preview"
tag = sys.argv[3] if len(sys.argv) > 3 else f"local_{quality}"

rows = []
for f in frames:
    refp = os.path.join(HERE, "ref", f"{f:04d}.jpg")
    renp = os.path.join(HERE, "out", quality, f"{f:04d}.png")
    if not (os.path.exists(refp) and os.path.exists(renp)):
        print("missing", refp, renp)
        continue
    ref = Image.open(refp).convert("RGB")
    ren = Image.open(renp).convert("RGB").resize(ref.size, Image.LANCZOS)
    a = cv2.cvtColor(np.array(ref), cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    b = cv2.cvtColor(np.array(ren), cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    mad = float(np.abs(a - b).mean())
    ea = cv2.Canny((a * 255).astype(np.uint8), 60, 140) > 0
    eb = cv2.Canny((b * 255).astype(np.uint8), 60, 140) > 0
    inter = float((ea & eb).sum())
    overlap = inter / max(1.0, float((ea | eb).sum()))
    glare = (ea & cv2.dilate(eb.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0).sum()
    cover = glare / max(1.0, float(ea.sum()))
    print(f"{f}: mad={mad:.3f} edge_overlap={overlap:.3f} ref_edge_covered={cover:.3f}")
    lab = Image.new("RGB", (ref.width, 24), (10, 10, 10))
    ImageDraw.Draw(lab).text((6, 5), f"{f:04d}  reference (top) / render (bottom)", fill=(230, 230, 230))
    rows.append((ref, lab, ren))

if not rows:
    sys.exit(1)
W = rows[0][0].width
H = sum(r[0].height + r[1].height + r[2].height + 6 for r in rows)
sheet = Image.new("RGB", (W, H), (0, 0, 0))
y = 0
for ref, lab, ren in rows:
    sheet.paste(ref, (0, y)); y += ref.height
    sheet.paste(lab, (0, y)); y += lab.height
    sheet.paste(ren, (0, y)); y += ren.height + 6
out = os.path.join(HERE, "cmp", f"cmp_{tag}.jpg")
os.makedirs(os.path.dirname(out), exist_ok=True)
sheet.save(out, quality=88)
print(out, sheet.size)
