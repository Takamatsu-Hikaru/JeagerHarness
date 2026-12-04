"""Reference-vs-render compare sheet.
usage: .venv/Scripts/python tools/compare.py <shot> --frames 660,700,740 [--quality preview|final] [--out name]
       .venv/Scripts/python tools/compare.py <shot> --all [--quality ...]
-> shots/<shot>/cmp/cmp_<quality>.jpg : per frame a tile [reference on top, render below, label],
   max 4 tiles per row, each tile 640 px wide. Missing reference frames are extracted from
   ref/source.mp4 automatically. Prints per frame: mean abs luminance difference (0-255, at 1/4
   res; lower = closer) and edge IoU (Canny edges dilated, 0..1; higher = closer). Hints only."""
import argparse
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import ROOT, parse_frames, ensure_ref, die  # noqa: E402

TW = 640
TH = int(round(TW * 564 / 1280))   # 282
LAB = 22
MAX_ALL = 24


def load_fit(path):
    im = cv2.imread(path, cv2.IMREAD_COLOR)
    if im is None:
        return None
    return cv2.resize(im, (TW, TH), interpolation=cv2.INTER_AREA)


def metrics(ref, ren):
    a = cv2.cvtColor(ref, cv2.COLOR_BGR2GRAY)
    b = cv2.cvtColor(ren, cv2.COLOR_BGR2GRAY)
    q = (TW // 2, TH // 2)          # tiles are already 1/2 of 1280 -> 1/4 res
    mad = float(np.abs(cv2.resize(a, q, interpolation=cv2.INTER_AREA).astype(np.float32)
                       - cv2.resize(b, q, interpolation=cv2.INTER_AREA).astype(np.float32)).mean())
    k = np.ones((5, 5), np.uint8)
    ea = cv2.dilate(cv2.Canny(cv2.GaussianBlur(a, (3, 3), 0), 50, 150), k) > 0
    eb = cv2.dilate(cv2.Canny(cv2.GaussianBlur(b, (3, 3), 0), 50, 150), k) > 0
    union = np.logical_or(ea, eb).sum()
    iou = float(np.logical_and(ea, eb).sum() / union) if union else 1.0
    return mad, iou


def text(img, s, org, scale=0.5, col=(255, 255, 255)):
    cv2.putText(img, s, org, cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), 3, cv2.LINE_AA)
    cv2.putText(img, s, org, cv2.FONT_HERSHEY_SIMPLEX, scale, col, 1, cv2.LINE_AA)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("shot")
    ap.add_argument("--frames")
    ap.add_argument("--all", action="store_true", help="use every rendered frame present (max 24 tiles)")
    ap.add_argument("--quality", default="preview", choices=["preview", "final"])
    ap.add_argument("--out", help="output file name inside shots/<shot>/cmp/ (default cmp_<quality>.jpg)")
    a = ap.parse_args()
    sdir = os.path.join(ROOT, "shots", a.shot)
    if not os.path.isdir(sdir):
        die(f"no shot folder {sdir}")
    odir = os.path.join(sdir, "out", a.quality)
    if a.all:
        have = sorted(int(p[:4]) for p in os.listdir(odir) if p.endswith(".png") and p[:4].isdigit()) \
            if os.path.isdir(odir) else []
        if not have:
            die(f"--all: no renders in {odir}")
        if len(have) > MAX_ALL:
            idx = np.linspace(0, len(have) - 1, MAX_ALL).round().astype(int)
            have = [have[i] for i in sorted(set(idx))]
        frames = have
    elif a.frames:
        frames = parse_frames(a.frames)
    else:
        die("give --frames a,b,c or --all")
    refs = ensure_ref(a.shot, frames)
    tiles, rows = [], []
    for f, rp in zip(frames, refs):
        ref = load_fit(rp)
        ren = load_fit(os.path.join(odir, f"{f:04d}.png"))
        tile = np.zeros((TH * 2 + LAB, TW, 3), np.uint8)
        tile[:TH] = ref if ref is not None else 40
        if ren is None:
            tile[TH:2 * TH] = (30, 0, 60)
            text(tile, "NO RENDER", (TW // 2 - 60, TH + TH // 2), 0.8, (80, 80, 255))
            msg = f"{f:04d}  no render ({a.quality})"
            print(f"[cmp] {f:04d}  render missing: {os.path.join(odir, f'{f:04d}.png')}")
        else:
            tile[TH:2 * TH] = ren
            mad, iou = metrics(ref, ren)
            rows.append((f, mad, iou))
            msg = f"{f:04d}  lumdiff {mad:5.1f}  edgeIoU {iou:.2f}"
            print(f"[cmp] {f:04d}  lum_diff {mad:6.2f}  edge_iou {iou:.3f}")
        text(tile, "ref", (6, 18), 0.5, (200, 200, 200))
        text(tile, "ours", (6, TH + 18), 0.5, (200, 200, 200))
        text(tile, msg, (6, 2 * TH + 16), 0.5)
        tiles.append(tile)
    ncol = min(4, len(tiles))
    nrow = (len(tiles) + ncol - 1) // ncol
    sheet = np.full((nrow * (2 * TH + LAB + 4), ncol * (TW + 4), 3), 25, np.uint8)
    for i, t in enumerate(tiles):
        r, c = divmod(i, ncol)
        y, x = r * (2 * TH + LAB + 4), c * (TW + 4)
        sheet[y:y + t.shape[0], x:x + TW] = t
    cdir = os.path.join(sdir, "cmp")
    os.makedirs(cdir, exist_ok=True)
    name = a.out or f"cmp_{a.quality}.jpg"
    if not os.path.splitext(name)[1]:
        name += ".jpg"
    out = os.path.join(cdir, os.path.basename(name))
    cv2.imwrite(out, sheet, [cv2.IMWRITE_JPEG_QUALITY, 90])
    if rows:
        print(f"[cmp] mean over {len(rows)} frames: lum_diff {np.mean([r[1] for r in rows]):.2f}  "
              f"edge_iou {np.mean([r[2] for r in rows]):.3f}")
    print(f"[cmp] wrote {out}")


if __name__ == "__main__":
    main()
