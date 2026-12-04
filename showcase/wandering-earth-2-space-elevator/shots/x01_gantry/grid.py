"""Overlay a 0.05-fraction grid + labels on images; also print mean colours of regions.
usage: python grid.py ref/0000.jpg insp/grid_ref0.jpg [render.png ...]"""
import sys
from PIL import Image, ImageDraw, ImageFont

def grid(src, dst, step=0.05):
    im = Image.open(src).convert("RGB")
    w, h = im.size
    d = ImageDraw.Draw(im)
    for i in range(1, int(1/step)):
        x = int(w*i*step); y = int(h*i*step)
        d.line([(x, 0), (x, h)], fill=(255, 0, 0), width=1)
        d.line([(0, y), (w, y)], fill=(255, 0, 0), width=1)
        d.text((x+2, 2), f"{i*step:.2f}", fill=(255, 0, 0))
        d.text((2, y+1), f"{i*step:.2f}", fill=(255, 255, 0))
    im.save(dst, quality=92)
    print(dst, im.size)

if __name__ == "__main__":
    for a in sys.argv[1:]:
        src = a
        base = src.replace("\\", "/").split("/")[-1].rsplit(".", 1)[0]
        folder = "insp"
        grid(src, f"{folder}/grid_{base}.jpg", 0.05)
