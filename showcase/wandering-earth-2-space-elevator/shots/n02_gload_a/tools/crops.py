import sys
from PIL import Image
shot, frame, x0, y0, x1, y1, scale = sys.argv[1], sys.argv[2], *map(float, sys.argv[3:7]), float(sys.argv[7])
src = f"shots/{shot}/ref/{frame}.jpg"
im = Image.open(src).convert("RGB")
c = im.crop((int(x0), int(y0), int(x1), int(y1)))
c = c.resize((int(c.width*scale), int(c.height*scale)), Image.LANCZOS)
out = f"shots/{shot}/ref/crop_{frame}_{int(x0)}_{int(y0)}.png"
c.save(out)
print(out, c.size)
