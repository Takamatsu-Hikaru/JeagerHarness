"""Mean luminance / RGB of named regions, reference vs ours (light-ratio check per phase).
usage: .venv/Scripts/python shots/l1_pullout/tools/measure.py [quality]"""
import sys
from pathlib import Path

import cv2
import numpy as np

SHOT = Path(__file__).resolve().parents[1]
Q = sys.argv[1] if len(sys.argv) > 1 else "preview"
# frame: {region: (x0, y0, x1, y1)} in 1280x564 pixels
REG = {
    1595: {"glass": (450, 120, 560, 260), "bezel": (230, 100, 280, 400), "left_plate": (20, 120, 180, 400), "right_strip": (1160, 100, 1260, 400)},
    1619: {"grid_lit": (850, 120, 990, 330), "module": (420, 110, 450, 450), "chamfer": (60, 80, 380, 300), "glass": (520, 230, 650, 330)},
    1643: {"slope_lit": (650, 60, 1000, 130), "grid": (640, 200, 840, 340), "left_shade": (150, 150, 420, 380), "module": (470, 330, 600, 370), "low_band": (300, 420, 600, 500)},
    1667: {"slope_lit": (650, 50, 850, 110), "band": (900, 300, 1100, 330), "left_shade": (200, 250, 400, 450), "plate": (560, 390, 720, 470), "neck": (20, 220, 120, 400)},
    1691: {"slope_lit": (600, 120, 900, 180), "band": (450, 260, 600, 290), "cargo": (650, 330, 760, 380), "pod_recess": (80, 220, 280, 400), "bg_top": (300, 5, 500, 40)},
    1715: {"podA_front": (20, 200, 120, 330), "band": (600, 170, 680, 200), "podB_front": (1080, 200, 1200, 330), "belly": (450, 360, 800, 460), "bg": (560, 10, 700, 60)},
    1739: {"podA_front": (140, 150, 230, 250), "podB_front": (1000, 150, 1080, 250), "band": (450, 120, 600, 150), "belly": (500, 280, 750, 380), "flame": (150, 300, 200, 380), "bg": (20, 300, 80, 500)},
    1757: {"podA_front": (220, 130, 300, 200), "podB_front": (880, 120, 950, 190), "belly": (450, 220, 700, 320), "flame": (225, 250, 255, 320), "bg": (1150, 300, 1270, 500)},
}


def stats(img, r):
    x0, y0, x1, y1 = r
    p = img[y0:y1, x0:x1].reshape(-1, 3)[:, ::-1].astype(float)
    lum = p @ [0.2126, 0.7152, 0.0722]
    return lum.mean(), p.mean(0)


for f, regs in REG.items():
    ref = cv2.imread(str(SHOT / "ref" / f"{f:04d}.jpg"))
    op = SHOT / "out" / Q / f"{f:04d}.png"
    if not op.exists():
        continue
    ours = cv2.resize(cv2.imread(str(op)), (1280, 564), interpolation=cv2.INTER_AREA)
    line = []
    for n, r in regs.items():
        a, ca = stats(ref, r)
        b, cb = stats(ours, r)
        line.append(f"{n} {a:4.0f}/{b:4.0f}")
    print(f, "  ".join(line))
print("(ref/ours mean luminance 0-255)")
