import sys
from PIL import Image, ImageDraw
src, out = sys.argv[1], sys.argv[2]
im = Image.open(src).convert("RGB"); d=ImageDraw.Draw(im)
for x in range(0, im.width, 50):
    d.line([(x,0),(x,im.height)], fill=(255,0,0) if x%100==0 else (90,40,40))
    if x%100==0: d.text((x+2,2), str(x), fill=(255,255,0))
for y in range(0, im.height, 50):
    d.line([(0,y),(im.width,y)], fill=(255,0,0) if y%100==0 else (90,40,40))
    if y%100==0: d.text((2,y+1), str(y), fill=(255,255,0))
im.save(out); print(out)
