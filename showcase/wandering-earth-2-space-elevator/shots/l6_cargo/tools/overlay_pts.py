import sys, numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, r"D:\Craft\projects\shot-replica\shots\l6_cargo\tools")
import camlib as C
xyz, rgb = C.points_local()
out = sys.argv[1]
frames = [int(a) for a in sys.argv[2].split(",")]
ims = []
for f in frames:
    im = Image.open(rf"D:\Craft\projects\shot-replica\shots\l6_cargo\ref\{f}.jpg").convert("RGB")
    dr = ImageDraw.Draw(im)
    uv, d = C.project(f, xyz)
    for (u, v), dd, z in zip(uv, d, xyz[:, 2]):
        if dd > 0 and 0 <= u < 1280 and 0 <= v < 564:
            col = (255, 60, 60) if z > 2 else ((60, 255, 60) if z > -3 else (60, 160, 255))
            if not (0 <= u < 1280): continue
            dr.rectangle((u-1, v-1, u+1, v+1), fill=col)
    dr.text((5, 5), str(f), fill=(255, 255, 0))
    ims.append(im)
W = 1280
sheet = Image.new("RGB", (W * 2, 564 * ((len(ims) + 1) // 2)))
for i, im in enumerate(ims):
    sheet.paste(im, ((i % 2) * W, (i // 2) * 564))
sheet.save(out, quality=90)
