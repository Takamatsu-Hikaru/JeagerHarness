import sys
from PIL import Image, ImageDraw
shot, f0, f1, x0, y0, x1, y1 = sys.argv[1], *map(int, sys.argv[2:])
frames = list(range(f0, f1+1, 3))
if frames[-1] != f1: frames.append(f1)
cw, ch = x1-x0, y1-y0
sc = 2
sheet = Image.new("RGB", (cw*sc+90, (ch*sc+6)*len(frames)), (20,20,20))
d = ImageDraw.Draw(sheet)
for i,f in enumerate(frames):
    im = Image.open(f"shots/{shot}/ref/{f:04d}.jpg").convert("RGB")
    c = im.crop((x0,y0,x1,y1)).resize((cw*sc, ch*sc), Image.LANCZOS)
    sheet.paste(c, (90, i*(ch*sc+6)))
    d.text((6, i*(ch*sc+6)+ch*sc//2), f"{f}", fill=(255,255,255))
out = f"shots/{shot}/ref/digits_sheet.png"
sheet.save(out)
print(out, sheet.size)
