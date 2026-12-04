import numpy as np, sys
from PIL import Image, ImageDraw
from pathlib import Path
H = Path(__file__).resolve().parents[1]
d = np.load(H/"sfm/hull_sfm.npz")
f = int(sys.argv[1]); out = sys.argv[2]
k = list(d["frames"]).index(f)
R, t, p = d["R"][k], d["t"][k], d["params"][k]
X = d["xyz"] @ R.T + t
ok = X[:, 2] > 0
uv = p[0] * X[:, :2] / X[:, 2:3] + p[1:3]
im = Image.open(H/f"ref/{f:04d}.jpg").convert("RGB"); dr = ImageDraw.Draw(im)
z = X[:, 2]; lo, hi = np.percentile(z[ok], [5, 95])
for (u, v), zz, o in zip(uv, z, ok):
    if o and 0 <= u < 1280 and 0 <= v < 564:
        a = float(np.clip((zz - lo) / (hi - lo + 1e-9), 0, 1))
        dr.point((u, v), fill=(int(255 * (1 - a)), int(255 * a), 255))
im.save(out, quality=92); print("depth range", lo, hi)
