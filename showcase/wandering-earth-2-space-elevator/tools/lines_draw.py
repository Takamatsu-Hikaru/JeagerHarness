"""Draw a shot's tracing: shots/<shot>/lines/NNNN.jpg = reference frame + every traced line (coloured by
kind) + anchor names from shots/<shot>/LINES.json, so tracers can check their own tracing.
usage: .venv/Scripts/python tools/lines_draw.py <shot> [--frames a,b]"""
import argparse
import os
import sys

import cv2

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import ROOT, parse_frames, ensure_ref, die  # noqa: E402
import _lines  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("shot")
ap.add_argument("--frames")
a = ap.parse_args()
doc, fr = _lines.load(a.shot)
frames = sorted(fr)
if a.frames:
    want = set(parse_frames(a.frames))
    frames = [f for f in frames if f in want]
    if not frames:
        die("none of --frames are traced in LINES.json")
refs = ensure_ref(a.shot, frames)
odir = os.path.join(ROOT, "shots", a.shot, "lines")
os.makedirs(odir, exist_ok=True)
for f, rp in zip(frames, refs):
    img = cv2.imread(rp)
    if img.shape[:2] != (564, 1280):
        img = cv2.resize(img, (1280, 564))
    img = (img * 0.75).astype("uint8")               # dim the frame so lines stand out
    _lines.draw_lines(img, fr[f]["lines"])
    for n, (x, y) in fr[f]["anchors"].items():
        p = (int(round(x)), int(round(y)))
        cv2.circle(img, p, 6, (0, 0, 255), 2, cv2.LINE_AA)
        cv2.circle(img, p, 1, (0, 0, 255), -1)
        _lines.text(img, n, (p[0] + 8, p[1] + 14), (80, 80, 255), 0.42)
    _lines.legend(img)
    _lines.text(img, f"{a.shot}  frame {f:04d}  lines {len(fr[f]['lines'])}  anchors {len(fr[f]['anchors'])}", (8, 18), (255, 255, 255), 0.5)
    out = os.path.join(odir, f"{f:04d}.jpg")
    cv2.imwrite(out, img, [cv2.IMWRITE_JPEG_QUALITY, 92])
    print(f"[lines] {out}")
