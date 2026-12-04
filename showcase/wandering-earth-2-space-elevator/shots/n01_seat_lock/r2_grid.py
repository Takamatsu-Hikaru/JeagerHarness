"""Draw a labelled 0.05-frame grid over a reference frame; write crops at 2x."""
import os
import sys

import cv2
import numpy as np

SHOT = r"D:\Craft\projects\shot-replica\shots\n01_seat_lock"
REF = os.path.join(SHOT, "ref")
OUT = os.path.join(SHOT, "analysis")

W, H = 1280, 564


def draw(path, crop=None, scale=2, name="grid"):
    im = cv2.imread(path)
    im = cv2.resize(im, (W * scale, H * scale), interpolation=cv2.INTER_CUBIC)
    for i in range(0, 21):
        x = int(round(i * 0.05 * W)) * scale
        col = (0, 160, 0) if i % 2 else (0, 220, 0)
        cv2.line(im, (x, 0), (x, H * scale), col, 1)
        cv2.putText(im, f"{i*0.05:.2f}", (x + 2, 30), cv2.FONT_HERSHEY_SIMPLEX,
                    0.7, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(im, f"{i*0.05:.2f}", (x + 2, 30), cv2.FONT_HERSHEY_SIMPLEX,
                    0.7, col, 1, cv2.LINE_AA)
    for j in range(0, 21):
        y = int(round(j * 0.05 * H)) * scale
        col = (0, 160, 0) if j % 2 else (0, 220, 0)
        cv2.line(im, (0, y), (W * scale, y), col, 1)
        cv2.putText(im, f"{j*0.05:.2f}", (2, y - 3), cv2.FONT_HERSHEY_SIMPLEX,
                    0.7, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(im, f"{j*0.05:.2f}", (2, y - 3), cv2.FONT_HERSHEY_SIMPLEX,
                    0.7, col, 1, cv2.LINE_AA)
    if crop:
        x0, y0, x1, y1 = crop
        im = im[int(y0 * H * scale):int(y1 * H * scale),
                int(x0 * W * scale):int(x1 * W * scale)]
    out = os.path.join(OUT, name + ".jpg")
    cv2.imwrite(out, im, [cv2.IMWRITE_JPEG_QUALITY, 92])
    print(out, im.shape)


if __name__ == "__main__":
    f = sys.argv[1] if len(sys.argv) > 1 else "0254"
    which = sys.argv[2] if len(sys.argv) > 2 else "full"
    p = os.path.join(REF, f + ".jpg")
    if which == "full":
        draw(p, None, 1, f"r2_grid{f}_full")
    elif which == "right":
        draw(p, (0.60, 0.0, 0.95, 1.0), 2, f"r2_grid{f}_right")
    elif which == "left":
        draw(p, (0.25, 0.0, 0.60, 1.0), 2, f"r2_grid{f}_left")
    elif which == "gap":
        draw(p, (0.50, 0.0, 0.66, 1.0), 4, f"r2_grid{f}_gap")
