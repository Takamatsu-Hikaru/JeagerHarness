"""r3 analysis crops: reference unwarp / rendered frames, with texture-space grid."""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = r"D:\Craft\projects\shot-replica"
N2 = os.path.join(ROOT, "shots", "n02_gload_a")
N3 = os.path.join(ROOT, "shots", "n03_gload_b")
OUT = os.path.join(N2, "cmp")
FONT = ImageFont.truetype("C:/Windows/Fonts/consola.ttf", 18)


def grid(im, step=50, scale=1, ox=0, oy=0, label=True, bright=(255, 40, 40)):
    im = im.copy()
    d = ImageDraw.Draw(im)
    w, h = im.size
    for x in range(0, w, step * scale):
        d.line([(x, 0), (x, h)], fill=bright, width=1)
        if label:
            d.text((x + 2, 2), str(int(ox + x / scale)), font=FONT, fill=(255, 255, 0))
    for y in range(0, h, step * scale):
        d.line([(0, y), (w, y)], fill=bright, width=1)
        if label:
            d.text((2, y + 1), str(int(oy + y / scale)), font=FONT, fill=(255, 255, 0))
    return im


def crop_save(im, box, scale, name, gridded=True, step=50):
    c = im.crop(box)
    c = c.resize((c.width * scale, c.height * scale), Image.LANCZOS)
    if gridded:
        c = grid(c, step=step, scale=scale, ox=box[0], oy=box[1])
    c.save(os.path.join(OUT, name))
    print(name, c.size)


def main():
    ref = Image.open(os.path.join(N3, "ref", "ui_ref_unwarp.png")).convert("RGB")
    crop_save(ref, (500, 340, 1580, 1070), 1, "r3_ref_car_2048.png", step=50)
    crop_save(ref, (1760, 150, 2048, 1280), 2, "r3_ref_rightcol.png", step=50)
    crop_save(ref, (0, 170, 430, 1280), 1, "r3_ref_leftcol.png", step=50)
    crop_save(ref, (390, 950, 1500, 1280), 1, "r3_ref_bottomrow.png", step=50)
    crop_save(ref, (0, 0, 2048, 260), 1, "r3_ref_topbar.png", step=50)

    for shot, frames in ((N2, (931, 950, 972)), (N3, (1147, 1166, 1184))):
        for f in frames:
            p = os.path.join(shot, "out", "final", "%04d.png" % f)
            if os.path.isfile(p):
                im = Image.open(p).convert("RGB")
                crop_save(im, (0, 0, 1280, 564), 1, "r3_ren_%04d.png" % f, step=100)
            rp = os.path.join(shot, "ref", "%04d.jpg" % f)
            if os.path.isfile(rp):
                im = Image.open(rp).convert("RGB")
                crop_save(im, (0, 0, 1280, 564), 1, "r3_ref_%04d.png" % f, step=100)

    # colour statistics on the screen region of the reference vs our render
    def stats(im, name, box):
        a = np.asarray(im.crop(box)).astype(np.float32)
        lum = a.mean(axis=2)
        print(name, "mean", np.round(a.reshape(-1, 3).mean(axis=0), 1),
              "median", np.round(np.median(a.reshape(-1, 3), axis=0), 1),
              "p90", round(float(np.percentile(lum, 90)), 1),
              "p10", round(float(np.percentile(lum, 10)), 1))
    # inner screen area only (avoid bezel); frame coords
    for shot, f in ((N2, 950), (N3, 1166)):
        r = Image.open(os.path.join(shot, "ref", "%04d.jpg" % f)).convert("RGB")
        o = Image.open(os.path.join(shot, "out", "final", "%04d.png" % f)).convert("RGB")
        if shot == N2:
            box = (330, 55, 950, 460)
        else:
            box = (290, 40, 1050, 495)
        stats(r, "ref %d" % f, box)
        stats(o, "ours %d" % f, box)


main()
