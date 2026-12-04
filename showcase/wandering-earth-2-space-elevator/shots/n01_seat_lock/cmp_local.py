import sys, os
from PIL import Image, ImageDraw
import numpy as np
shot = "n01_seat_lock"
frames = [int(x) for x in sys.argv[1].split(",")]
quality = sys.argv[2] if len(sys.argv) > 2 else "preview"
tag = sys.argv[3] if len(sys.argv) > 3 else quality
W, H = 640, 282
cells = []
stats = []
for f in frames:
    ref = Image.open(f"shots/{shot}/ref/{f:04d}.jpg").convert("RGB").resize((W, H), Image.LANCZOS)
    rp = f"shots/{shot}/out/{quality}/{f:04d}.png"
    if not os.path.isfile(rp):
        print("missing", rp); continue
    ren = Image.open(rp).convert("RGB").resize((W, H), Image.LANCZOS)
    lab = Image.new("RGB", (W, 22), (20, 20, 20))
    d = ImageDraw.Draw(lab)
    d.text((6, 4), f"f{f}  ref", fill=(180, 255, 180))
    d.text((W - 150, 4), "render", fill=(180, 255, 180))
    cell = Image.new("RGB", (W, H * 2 + 24), (0, 0, 0))
    cell.paste(lab, (0, 0)); cell.paste(ref, (0, 22)); cell.paste(ren, (0, 22 + H))
    cells.append(cell)
    a = np.asarray(ref).astype(np.float32); b = np.asarray(ren).astype(np.float32)
    la = (0.299 * a[:, :, 0] + 0.587 * a[:, :, 1] + 0.114 * a[:, :, 2])
    lb = (0.299 * b[:, :, 0] + 0.587 * b[:, :, 1] + 0.114 * b[:, :, 2])
    stats.append((f, la.mean(), lb.mean(), np.abs(la - lb).mean()))
cols = 3
rows = (len(cells) + cols - 1) // cols
CW, CH = W, H * 2 + 24
sheet = Image.new("RGB", (cols * CW, rows * CH), (0, 0, 0))
for i, c in enumerate(cells):
    sheet.paste(c, ((i % cols) * CW, (i // cols) * CH))
os.makedirs(f"shots/{shot}/cmp", exist_ok=True)
out = f"shots/{shot}/cmp/cmp_{tag}.jpg"
sheet.save(out, quality=92)
print("saved", out)
for f, a, b, d in stats:
    print(f"f{f}: ref L {a:6.2f}  render L {b:6.2f}  |diff| {d:5.2f}")
