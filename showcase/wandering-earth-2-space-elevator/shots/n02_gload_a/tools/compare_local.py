import sys, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont

shot = sys.argv[1]
frames = [int(x) for x in sys.argv[2].split(",")]
quality = sys.argv[3] if len(sys.argv) > 3 else "preview"
outname = sys.argv[4] if len(sys.argv) > 4 else f"cmp_{quality}"
rows = []
metrics = []
for f in frames:
    ref = Image.open(f"shots/{shot}/ref/{f:04d}.jpg").convert("RGB")
    rp = f"shots/{shot}/out/{quality}/{f:04d}.png"
    if not os.path.exists(rp):
        print("missing", rp); continue
    ren = Image.open(rp).convert("RGB").resize(ref.size, Image.LANCZOS)
    ra, na = np.asarray(ref).astype(np.float32), np.asarray(ren).astype(np.float32)
    lum_r = ra @ [0.299, 0.587, 0.114] / 255
    lum_n = na @ [0.299, 0.587, 0.114] / 255
    mad = np.abs(lum_r - lum_n).mean()
    ea = np.asarray(Image.open(rp).convert("L").resize(ref.size)) > 80
    er = np.asarray(ref.convert("L")) > 80
    edge = (ea & er).sum() / max(1, (ea | er).sum())
    metrics.append((f, mad, edge))
    pad = 10
    sheet = Image.new("RGB", (ref.width, ref.height * 2 + 30 + 4), (0, 0, 0))
    d = ImageDraw.Draw(sheet)
    d.text((6, 2), f"{shot} f{f}  REF (top) / RENDER {quality} (bottom)", fill=(255, 255, 0))
    sheet.paste(ref, (0, 16))
    sheet.paste(ren, (0, 16 + ref.height + 14))
    rows.append(sheet)
    # per-frame labelled strip
    if len(rows) == 1:
        allsheet = sheet
    else:
        h = allsheet.height + sheet.height
        tmp = Image.new("RGB", (ref.width, h), (0, 0, 0))
        tmp.paste(allsheet, (0, 0)); tmp.paste(sheet, (0, allsheet.height))
        allsheet = tmp
if rows:
    p = f"shots/{shot}/cmp/{outname}.jpg"
    allsheet.save(p, quality=92)
    print("wrote", p)
    for f, mad, edge in metrics:
        print(f"frame {f}: mean abs lum diff {mad:.4f}, edge overlap {edge:.3f}")
