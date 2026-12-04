"""Reference | ours crops of the same region, zoomed, with luminance mean / std and mean RGB.
usage: .venv/Scripts/python shots/l1_pullout/tools/croppair.py out.jpg quality f:x0,y0,x1,y1 [f:...] [--dir out_dir]
'ours' is read from shots/l1_pullout/out/<quality>/NNNN.png (or --dir)."""
import sys
from pathlib import Path

import cv2
import numpy as np

SHOT = Path(__file__).resolve().parents[1]
args = [a for a in sys.argv[1:]]
d = None
if "--dir" in args:
    i = args.index("--dir")
    d = Path(args[i + 1])
    del args[i:i + 2]
out, q, specs = args[0], args[1], args[2:]
rows = []
for sp in specs:
    f, box = sp.split(":")
    f = int(f)
    x0, y0, x1, y1 = map(int, box.split(","))
    ref = cv2.imread(str(SHOT / "ref" / f"{f:04d}.jpg"))
    op = (d or SHOT / "out" / q) / f"{f:04d}.png"
    ours = cv2.resize(cv2.imread(str(op)), (1280, 564), interpolation=cv2.INTER_AREA)
    pair = []
    for name, im in (("ref", ref), ("ours", ours)):
        c = im[y0:y1, x0:x1]
        lum = c[..., ::-1].astype(float) @ [0.2126, 0.7152, 0.0722]
        rgb = c[..., ::-1].reshape(-1, 3).mean(0)
        print(f"{f} {name:4s} box {x0},{y0},{x1},{y1}: lum mean {lum.mean():5.1f} std {lum.std():5.1f}  rgb {rgb.round(0)}")
        s = 420 / max(c.shape[1], 1)
        c = cv2.resize(c, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC)
        cv2.putText(c, f"{name} {f} m{lum.mean():.0f} s{lum.std():.0f}", (6, 18), 0, 0.5, (0, 255, 255), 1)
        pair.append(c)
    h = max(p.shape[0] for p in pair)
    pair = [cv2.copyMakeBorder(p, 0, h - p.shape[0], 0, 4, cv2.BORDER_CONSTANT) for p in pair]
    rows.append(np.hstack(pair))
w = max(r.shape[1] for r in rows)
rows = [cv2.copyMakeBorder(r, 0, 4, 0, w - r.shape[1], cv2.BORDER_CONSTANT) for r in rows]
cv2.imwrite(out, np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 88])
