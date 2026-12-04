import sys, os
from PIL import Image
S = r"D:\Craft\projects\shot-replica\shots\n01_seat_lock"
pairs = [204, 214, 237, 254]
for f in pairs:
    a = Image.open(os.path.join(S, "ref", f"{f:04d}.jpg"))
    b = Image.open(os.path.join(S, "out", "preview", f"{f:04d}.png"))
    a = a.resize((1280, 564), Image.LANCZOS)
    b = b.resize((1280, 564), Image.LANCZOS)
    for tag, box in (("R", (640, 0, 1280, 564)), ("L", (0, 0, 640, 564)), ("MID", (460, 0, 880, 564))):
        w = (box[2]-box[0])*2; h = (box[3]-box[1])*2
        im = Image.new("RGB", (w, h*2+8), (60, 0, 0))
        im.paste(a.crop(box).resize((w, h), Image.LANCZOS), (0, 0))
        im.paste(b.crop(box).resize((w, h), Image.LANCZOS), (0, h+8))
        im.save(os.path.join(S, "analysis", f"r3_{tag}_{f:04d}.jpg"), quality=90)
print("ok")
