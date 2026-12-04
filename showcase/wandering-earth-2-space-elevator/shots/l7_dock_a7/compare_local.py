"""Local compare sheet (tools/compare.py did not exist when this shot was built).
usage: .venv/Scripts/python shots/l7_dock_a7/compare_local.py <frames> [quality] [tag]
Writes shots/l7_dock_a7/cmp/cmp_<quality><tag>.jpg : reference on top, render below, labelled.
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
frames = [int(x) for x in sys.argv[1].split(",") if x.strip()]
quality = sys.argv[2] if len(sys.argv) > 2 else "preview"
tag = sys.argv[3] if len(sys.argv) > 3 else ""
outdir = os.path.join(HERE, "out", quality + tag)
cmpdir = os.path.join(HERE, "cmp")
os.makedirs(cmpdir, exist_ok=True)

W = 640
H = 282
try:
    font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 14)
except Exception:
    font = ImageFont.load_default()

rows = []
for f in frames:
    ref = Image.open(os.path.join(HERE, "ref", "%04d.jpg" % f)).convert("RGB").resize((W, H))
    rp = os.path.join(outdir, "%04d.png" % f)
    if os.path.exists(rp):
        ren = Image.open(rp).convert("RGB").resize((W, H))
    else:
        ren = Image.new("RGB", (W, H), (40, 0, 0))
    rows.append((f, ref, ren))

sheet = Image.new("RGB", (W, len(rows) * (2 * H + 24)), (12, 12, 12))
d = ImageDraw.Draw(sheet)
y = 0
for f, ref, ren in rows:
    d.text((4, y + 2), "REF %d" % f, fill=(255, 230, 60), font=font)
    sheet.paste(ref, (0, y + 18))
    d.text((4, y + H + 20), "OURS %d" % f, fill=(120, 230, 255), font=font)
    sheet.paste(ren, (0, y + H + 36))
    y += 2 * H + 24
out = os.path.join(cmpdir, "cmp_%s%s.jpg" % (quality, tag))
sheet.save(out, quality=88)
print(out, sheet.size)
