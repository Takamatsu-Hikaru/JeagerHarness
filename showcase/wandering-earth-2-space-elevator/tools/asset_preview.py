"""Preview sheet for a built asset.
usage: .venv/Scripts/python tools/asset_preview.py <asset>
Loads build/assets/<asset>.blend, black world, neutral 3-light rig scaled to the bounding box,
renders 8 fixed views at 640x360 and tiles them into assets/<asset>/preview/sheet.jpg with view
labels and the bounding-box size in metres. Takes the global render lock (one render at a time)."""
import json
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import ROOT, bl_run, die  # noqa: E402

if len(sys.argv) != 2 or sys.argv[1].startswith("-"):
    die("usage: .venv/Scripts/python tools/asset_preview.py <asset>", 2)
asset = sys.argv[1]
blend = os.path.join(ROOT, "build", "assets", f"{asset}.blend")
if not os.path.isfile(blend):
    die(f"{blend} not found - build it first: bash tools/bl.sh assets/{asset}/build.py")
pdir = os.path.join(ROOT, "assets", asset, "preview")
os.makedirs(pdir, exist_ok=True)
print(f"[preview] rendering 8 views of '{asset}' (waits for the render lock if busy) ...", flush=True)
rc, out = bl_run(os.path.join(ROOT, "tools", "_bl_asset_preview.py"), ["--asset", asset, "--out", pdir],
                 render_lock=True)
for line in out.splitlines():
    if line.startswith(("[sr]", "[lock]", "[bl]")):
        print(line)
if rc != 0:
    print("\n".join([l for l in out.splitlines() if l.strip()][-25:]), file=sys.stderr)
    die(f"Blender failed (exit {rc})")
info = json.load(open(os.path.join(pdir, "views.json")))
W, H, LAB = 640, 360, 24
sheet = np.full((2 * (H + LAB) + 40, 4 * W, 3), 18, np.uint8)
for i, v in enumerate(info["views"]):
    im = cv2.imread(v["file"])
    if im is None:
        die(f"missing view render {v['file']}")
    r, c = divmod(i, 4)
    y, x = 40 + r * (H + LAB), c * W
    sheet[y:y + H, x:x + W] = cv2.resize(im, (W, H))
    cv2.putText(sheet, v["label"], (x + 8, y + H + 17), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (230, 230, 230), 1, cv2.LINE_AA)
s, mn, mx = info["size"], info["bbox_min"], info["bbox_max"]
title = (f"asset: {asset}    bbox size X {s[0]:.2f} m  Y {s[1]:.2f} m  Z {s[2]:.2f} m    "
         f"min ({mn[0]:.2f}, {mn[1]:.2f}, {mn[2]:.2f})  max ({mx[0]:.2f}, {mx[1]:.2f}, {mx[2]:.2f})")
cv2.putText(sheet, title, (10, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 1, cv2.LINE_AA)
out_p = os.path.join(pdir, "sheet.jpg")
cv2.imwrite(out_p, sheet, [cv2.IMWRITE_JPEG_QUALITY, 90])
print(f"[preview] wrote {out_p}")
