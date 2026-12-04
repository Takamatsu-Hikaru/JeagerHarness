"""gridcrop.py FRAME x0 y0 x1 y1 scale out.jpg [src] -- crop with ruler ticks every 10/50 px and dots at 50 px."""
import sys
from PIL import Image, ImageDraw
f, x0, y0, x1, y1 = [int(a) for a in sys.argv[1:6]]
s = float(sys.argv[6]); out = sys.argv[7]
src = sys.argv[8] if len(sys.argv) > 8 else rf"D:\Craft\projects\shot-replica\shots\l6_cargo\ref\{f}.jpg"
im = Image.open(src).convert("RGB").crop((x0, y0, x1, y1))
im = im.resize((int((x1 - x0) * s), int((y1 - y0) * s)), Image.LANCZOS)
M = 22
can = Image.new("RGB", (im.width + M, im.height + M), (0, 0, 0)); can.paste(im, (M, M))
dr = ImageDraw.Draw(can)
for gx in range((x0 // 10) * 10, x1 + 1, 10):
    X = M + (gx - x0) * s
    if X < M: continue
    L = 10 if gx % 50 == 0 else 4
    dr.line([(X, M - L), (X, M)], fill=(255, 255, 0))
    if gx % 50 == 0: dr.text((X + 1, 0), str(gx), fill=(255, 255, 0))
for gy in range((y0 // 10) * 10, y1 + 1, 10):
    Y = M + (gy - y0) * s
    if Y < M: continue
    L = 10 if gy % 50 == 0 else 4
    dr.line([(M - L, Y), (M, Y)], fill=(0, 255, 255))
    if gy % 50 == 0: dr.text((0, Y + 1), str(gy), fill=(0, 255, 255))
for gx in range((x0 // 50) * 50, x1 + 1, 50):
    for gy in range((y0 // 50) * 50, y1 + 1, 50):
        X = M + (gx - x0) * s; Y = M + (gy - y0) * s
        if X >= M and Y >= M: dr.rectangle((X - 1, Y - 1, X + 1, Y + 1), fill=(255, 0, 255))
can.save(out, quality=92)
