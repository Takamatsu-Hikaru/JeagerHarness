import os
from PIL import Image, ImageDraw
ROOT = r"D:\Craft\projects\shot-replica"
cmp = os.path.join(ROOT, "shots", "n02_gload_a", "cmp")

def zoom(sh, f, box, out, scale=4, step=10):
    p = os.path.join(ROOT, "shots", sh, "ref", f"{f:04d}.jpg")
    im = Image.open(p).convert("RGB").crop(box)
    im = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
    d = ImageDraw.Draw(im)
    ox, oy = box[0], box[1]
    for x in range(0, im.width, step * scale):
        gx = ox + x // scale
        d.line([(x, 0), (x, im.height)], fill=(255, 0, 0), width=1)
        if (gx % 50) == 0:
            d.text((x + 2, 2), str(gx), fill=(255, 255, 0))
    for y in range(0, im.height, step * scale):
        gy = oy + y // scale
        d.line([(0, y), (im.width, y)], fill=(255, 0, 0), width=1)
        if (gy % 50) == 0:
            d.text((2, y + 1), str(gy), fill=(255, 255, 0))
    im.save(os.path.join(cmp, out))
    print(out, im.size)

zoom("n02_gload_a", 950, (290, 10, 360, 80), "r2_q_tl_950.png")
zoom("n02_gload_a", 950, (900, 10, 1000, 80), "r2_q_tr_950.png")
zoom("n02_gload_a", 950, (900, 430, 1000, 500), "r2_q_br_950.png")
zoom("n02_gload_a", 950, (280, 420, 370, 500), "r2_q_bl_950.png")
zoom("n03_gload_b", 1166, (230, 0, 330, 80), "r2_q_tl_1166.png")
zoom("n03_gload_b", 1166, (1010, 0, 1120, 80), "r2_q_tr_1166.png")
zoom("n03_gload_b", 1166, (1010, 480, 1120, 564), "r2_q_br_1166.png")
zoom("n03_gload_b", 1166, (230, 480, 330, 564), "r2_q_bl_1166.png")
