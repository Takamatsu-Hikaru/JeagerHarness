"""Compact compare: ref | render side by side (640 px wide each), labelled.
usage: python compare2.py <frames> [quality]"""
import sys, os
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__))
frames = [int(x) for x in (sys.argv[1] if len(sys.argv) > 1 else '1069').split(',')]
quality = sys.argv[2] if len(sys.argv) > 2 else 'preview'
tw, th = 640, 282
rows = []
for f in frames:
    ref = Image.open(os.path.join(HERE, 'ref', f'{f:04d}.jpg')).convert('RGB').resize((tw, th), Image.LANCZOS)
    p = os.path.join(HERE, 'out', quality, f'{f:04d}.png')
    if not os.path.exists(p):
        print('missing', p); continue
    ren = Image.open(p).convert('RGB').resize((tw, th), Image.LANCZOS)
    lab = Image.new('RGB', (tw*2, 20), (8, 8, 8))
    ImageDraw.Draw(lab).text((6, 4), f'{f:04d}  REF', fill=(240,240,240))
    ImageDraw.Draw(lab).text((tw+6, 4), f'{f:04d}  RENDER', fill=(240,240,240))
    rows.append((ref, ren, lab))
H = sum(r[0].height + r[2].height + 4 for r in rows)
sheet = Image.new('RGB', (tw*2, H), (0, 0, 0)); y = 0
for ref, ren, lab in rows:
    sheet.paste(ref, (0, y)); sheet.paste(ren, (tw, y)); y += th
    sheet.paste(lab, (0, y)); y += 20 + 4
out = os.path.join(HERE, 'cmp', f'cmp2_{quality}.jpg')
os.makedirs(os.path.dirname(out), exist_ok=True)
sheet.save(out, quality=90); print(out, sheet.size)
