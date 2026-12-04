"""Template-match static ref UI patches in the render to measure content offset (integer px)."""
import cv2, numpy as np, os, sys
ROOT = r"D:\Craft\projects\shot-replica"
shot = sys.argv[1]
rf, nf = int(sys.argv[2]), int(sys.argv[3])
# patches: name, x0,y0,x1,y1 in reference frame
patches = {
    "logo_topleft": (330, 58, 420, 125),
    "monitor_hdr": (380, 128, 520, 175),
    "gload_label": (520, 175, 620, 215),
    "corestm": (430, 410, 560, 500),
    "openclose": (320, 405, 470, 455),
}
ref = cv2.imread(os.path.join(ROOT, "shots", shot, "ref", f"{rf:04d}.jpg"), cv2.IMREAD_GRAYSCALE)
ren = cv2.imread(os.path.join(ROOT, "shots", shot, "out", "final", f"{nf:04d}.png"), cv2.IMREAD_GRAYSCALE)
for name, (x0, y0, x1, y1) in patches.items():
    tpl = ref[y0:y1, x0:x1]
    res = cv2.matchTemplate(ren, tpl, cv2.TM_CCOEFF_NORMED)
    _, mv, _, ml = cv2.minMaxLoc(res)
    print("%-14s match at (%d,%d) score %.2f  -> dxy (%d,%d)" %
          (name, ml[0], ml[1], mv, ml[0] - x0, ml[1] - y0))
