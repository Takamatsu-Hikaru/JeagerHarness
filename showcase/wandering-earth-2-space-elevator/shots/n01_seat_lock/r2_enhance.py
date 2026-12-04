"""Enhance a ref frame crop: lift shadows hard so black housings separate from the dark bg."""
import os
import sys

import cv2
import numpy as np

SHOT = r"D:\Craft\projects\shot-replica\shots\n01_seat_lock"
REF = os.path.join(SHOT, "ref")
OUT = os.path.join(SHOT, "analysis")


def main(f, which="right", gamma=0.45, gain=2.2, grid=True):
    im = cv2.imread(os.path.join(REF, f + ".jpg")).astype(np.float32) / 255.0
    im = np.clip(im * gain, 0, 1) ** gamma
    im = (im * 255).astype(np.uint8)
    W, H = 1280, 564
    s = 2
    im = cv2.resize(im, (W * s, H * s), interpolation=cv2.INTER_CUBIC)
    if grid:
        for i in range(0, 21):
            x = int(round(i * 0.05 * W)) * s
            cv2.line(im, (x, 0), (x, H * s), (0, 200, 0), 1)
            cv2.putText(im, f"{i*0.05:.2f}", (x + 2, 26), cv2.FONT_HERSHEY_SIMPLEX,
                        0.65, (0, 0, 0), 3, cv2.LINE_AA)
            cv2.putText(im, f"{i*0.05:.2f}", (x + 2, 26), cv2.FONT_HERSHEY_SIMPLEX,
                        0.65, (0, 230, 0), 1, cv2.LINE_AA)
        for j in range(0, 21):
            y = int(round(j * 0.05 * H)) * s
            cv2.line(im, (0, y), (W * s, y), (0, 200, 0), 1)
            cv2.putText(im, f"{j*0.05:.2f}", (2, y - 3), cv2.FONT_HERSHEY_SIMPLEX,
                        0.65, (0, 0, 0), 3, cv2.LINE_AA)
            cv2.putText(im, f"{j*0.05:.2f}", (2, y - 3), cv2.FONT_HERSHEY_SIMPLEX,
                        0.65, (0, 230, 0), 1, cv2.LINE_AA)
    crops = {"right": (0.58, 0.0, 0.95, 1.0), "left": (0.25, 0.0, 0.62, 1.0),
             "full": (0, 0, 1, 1), "emblem": (0.60, 0.0, 0.76, 0.40),
             "arm": (0.68, 0.25, 0.90, 0.80)}
    x0, y0, x1, y1 = crops[which]
    im = im[int(y0 * H * s):int(y1 * H * s), int(x0 * W * s):int(x1 * W * s)]
    if which == "emblem":
        im = cv2.resize(im, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    out = os.path.join(OUT, f"r2_enh{f}_{which}.jpg")
    cv2.imwrite(out, im, [cv2.IMWRITE_JPEG_QUALITY, 93])
    print(out, im.shape)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "0254",
         sys.argv[2] if len(sys.argv) > 2 else "right")
