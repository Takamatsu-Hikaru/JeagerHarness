"""Numeric feature measurements on reference frames (and optional render)."""
import os
import sys

import cv2
import numpy as np

SHOT = r"D:\Craft\projects\shot-replica\shots\n01_seat_lock"


def bbox_frac(mask):
    ys, xs = np.where(mask)
    if len(xs) == 0:
        return None
    return (xs.min() / 1280, ys.min() / 564, xs.max() / 1280, ys.max() / 564)


def main(path, tag):
    im = cv2.imread(path)
    b, g, r = im[:, :, 0].astype(int), im[:, :, 1].astype(int), im[:, :, 2].astype(int)
    gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    print(f"== {tag} {os.path.basename(path)}")
    # bright emblem: very bright, low saturation
    emb = (gray > 235).astype(np.uint8)
    emb[:, : int(0.55 * 1280)] = 0           # right emblem region
    emb[int(0.35 * 564):, :] = 0
    emb[:, int(0.80 * 1280):] = 0
    n, lab, stats, cents = cv2.connectedComponentsWithStats(emb, 8)
    if n > 1:
        i = 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])
        m = lab == i
        print("  emblem>235 bbox", tuple(round(v, 3) for v in bbox_frac(m)),
              "area", int(stats[i, cv2.CC_STAT_AREA]), "cent", tuple(round(c, 3) for c in
              (cents[i][0] / 1280, cents[i][1] / 564)))
    emb2 = (gray > 160).astype(np.uint8)
    emb2[:, : int(0.55 * 1280)] = 0
    emb2[int(0.35 * 564):, :] = 0
    emb2[:, int(0.80 * 1280):] = 0
    n, lab, stats, cents = cv2.connectedComponentsWithStats(emb2, 8)
    if n > 1:
        i = 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])
        print("  emblem>160 bbox", tuple(round(v, 3) for v in bbox_frac(lab == i)))
    # red LED: r - max(g,b) large
    red = ((r - np.maximum(g, b)) > 60) & (r > 90)
    n, lab, stats, cents = cv2.connectedComponentsWithStats(red.astype(np.uint8), 8)
    comps = [(stats[i, cv2.CC_STAT_AREA], i) for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] > 30]
    for area, i in sorted(comps, reverse=True)[:4]:
        m = lab == i
        print("  red comp area", area, "bbox", tuple(round(v, 3) for v in bbox_frac(m)),
              "cent", tuple(round(c, 3) for c in (cents[i][0] / 1280, cents[i][1] / 564)))
    # green-ish/white sticker: moderately bright, low sat, upper half
    # row/col luminance stats in the two housing regions
    for name, (x0, x1) in (("right", (0.60, 0.95)), ("left", (0.25, 0.62))):
        reg = gray[int(0.0 * 564):int(1.0 * 564), int(x0 * 1280):int(x1 * 1280)]
        print(f"  {name} region mean {reg.mean():.1f} p99 {np.percentile(reg, 99):.0f}")


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        main(arg, "ref")
