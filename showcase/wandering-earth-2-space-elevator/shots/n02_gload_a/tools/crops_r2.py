"""r2 analysis crops: car schematic, core monitor, wall, bezel, window, screen quads."""
import os, sys
from PIL import Image, ImageDraw
ROOT = r"D:\Craft\projects\shot-replica"
cmp = os.path.join(ROOT, "shots", "n02_gload_a", "cmp")
os.makedirs(cmp, exist_ok=True)

def crop(src, box, out, scale=2):
    im = Image.open(src).convert("RGB").crop(box)
    im = im.resize((im.width * scale, im.height * scale), Image.LANCZOS)
    im.save(os.path.join(cmp, out))
    print(out, im.size)

def grid(src, box, out, scale=1, step=50):
    im = Image.open(src).convert("RGB").crop(box)
    if scale != 1:
        im = im.resize((im.width * scale, im.height * scale), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    for x in range(0, im.width, step * scale):
        d.line([(x, 0), (x, im.height)], fill=(255, 0, 0, 90), width=1)
        d.text((x + 2, 2), str(x // scale + box[0]), fill=(255, 80, 80))
    for y in range(0, im.height, step * scale):
        d.line([(0, y), (im.width, y)], fill=(255, 0, 0, 90), width=1)
        d.text((2, y + 1), str(y // scale + box[1]), fill=(255, 80, 80))
    im.save(os.path.join(cmp, out))
    print(out, im.size)

unwarp = os.path.join(ROOT, "shots", "n03_gload_b", "ref", "ui_ref_unwarp.png")
crop(unwarp, (430, 360, 1560, 1060), "r2_ref_car.png", 2)
crop(unwarp, (1420, 900, 1660, 1130), "r2_ref_coremon.png", 4)
crop(unwarp, (0, 0, 420, 1280), "r2_ref_leftcol.png", 1)
crop(unwarp, (1750, 0, 2048, 1280), "r2_ref_rightcol.png", 1)
crop(unwarp, (0, 0, 2048, 200), "r2_ref_topbar.png", 1)

for sh, f in (("n02_gload_a", 950), ("n03_gload_b", 1166)):
    p = os.path.join(ROOT, "shots", sh, "ref", f"{f:04d}.jpg")
    grid(p, (0, 0, 1280, 564), f"r2_grid_{f}.png", 1, 50)
    crop(p, (0, 0, 330, 564), f"r2_wall_{f}.png", 2)
    crop(p, (240, 0, 1060, 564), f"r2_face_{f}.png", 1)
    crop(p, (1000, 0, 1280, 564), f"r2_window_{f}.png", 2)
    crop(p, (240, 0, 340, 120), f"r2_bezelTL_{f}.png", 5)
    crop(p, (950, 0, 1060, 120), f"r2_bezelTR_{f}.png", 5)
    crop(p, (240, 420, 1060, 564), f"r2_bezelB_{f}.png", 2)
