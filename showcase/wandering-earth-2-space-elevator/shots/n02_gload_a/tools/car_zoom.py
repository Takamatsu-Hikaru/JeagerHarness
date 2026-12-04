import os
from PIL import Image
ROOT = r"D:\Craft\projects\shot-replica"
cmp = os.path.join(ROOT, "shots", "n02_gload_a", "cmp")
unwarp = os.path.join(ROOT, "shots", "n03_gload_b", "ref", "ui_ref_unwarp.png")
im = Image.open(unwarp).convert("RGB")
# reference car bbox in unwarped texture coords ~ (540,380)-(1530,1030)
for name, box, sc in [
    ("r2_car_left.png", (520, 380, 800, 1030), 3),
    ("r2_car_mid.png", (760, 380, 1330, 1030), 3),
    ("r2_car_right.png", (1260, 380, 1550, 1030), 3),
    ("r2_car_lattice.png", (840, 850, 1380, 1060), 4),
]:
    c = im.crop(box)
    c = c.resize((c.width * sc, c.height * sc), Image.LANCZOS)
    c.save(os.path.join(cmp, name))
    print(name, c.size)
