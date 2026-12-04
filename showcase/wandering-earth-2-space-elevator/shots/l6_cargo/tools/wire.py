"""wire.py out.jpg frames [scale] -- draw the cargo_module layout as a wireframe on reference frames."""
import sys, math, importlib
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, r"D:\Craft\projects\shot-replica\shots\l6_cargo\tools")
sys.path.insert(0, r"D:\Craft\projects\shot-replica\assets\cargo_module")
import camlib as C
import layout as L


def segs():
    S = []  # (p0, p1, colour)
    def line(a, b, c): S.append((np.array(a, float), np.array(b, float), c))
    def poly(pts, c, closed=False):
        for i in range(len(pts) - (0 if closed else 1)):
            line(pts[i], pts[(i + 1) % len(pts)], c)
    def circ(cx, cy, z, r, c, n=24):
        poly([(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n), z) for i in range(n)], c, True)
    Y = (255, 255, 0); B = (60, 160, 255); M = (255, 0, 255); G = (0, 255, 0); R = (255, 60, 60)
    # roof
    poly([(L.X_FAR, L.Y_FAR, 0), (L.X_SS, L.Y_FAR, 0), (L.X_SS, L.Y_NEAR, 0), (L.X_FAR, L.Y_NEAR, 0)], Y, True)
    line((L.X_SS, L.Y_NEAR, 0), (L.X_END, L.Y_NEAR, 0), Y)
    x = L.BAY0
    while x > L.X_FAR:
        line((x, L.Y_FAR, 0), (x, L.Y_NEAR, 0), M); x -= L.BAY
    # near side profile lines along X
    for (yy, zz) in ((L.Y_SIDE, L.Z_SLOPE), (L.Y_SIDE, L.Z_LEDGE1), (L.Y_SIDE, L.Z_LEDGE2), (L.Y_SIDE, L.Z_BOT)):
        line((L.X_FAR, yy, zz), (L.X_END, yy, zz), B)
    # end profiles
    for xx in (L.X_FAR, L.X_END):
        poly([(xx, L.Y_FAR, 0), (xx, L.Y_NEAR, 0), (xx, L.Y_SIDE, L.Z_SLOPE), (xx, L.Y_SIDE, L.Z_BOT), (xx, L.Y_FAR, L.Z_BOT)], G, True)
    # cylinders
    for d in (L.TANK_BIG, L.MAST):
        circ(d["x"], d["y"], d["z1"], d["r"], R); circ(d["x"], d["y"], d["z0"], d["r"], R)
    d = L.DRUM
    for z in (d["z0"], d["z1"]):
        circ(d["x"], d["y"], z, d["r"], R, 48)
    for extra in getattr(L, "WIRE_EXTRA", []):
        poly(extra[0], extra[1], extra[2] if len(extra) > 2 else False)
    return S


def draw(f, S, src=None):
    im = Image.open(src or rf"D:\Craft\projects\shot-replica\shots\l6_cargo\ref\{f}.jpg").convert("RGB")
    dr = ImageDraw.Draw(im)
    cl, Rl = C.cam_local(f)
    for a, b, c in S:
        # clip to near plane in camera space
        pa, pb = (a - cl) @ Rl, (b - cl) @ Rl
        da, db = -pa[2], -pb[2]
        if da < 0.5 and db < 0.5: continue
        if da < 0.5: t = (0.5 - da) / (db - da); a = a + (b - a) * t
        if db < 0.5: t = (0.5 - db) / (da - db); b = b + (a - b) * t
        n = 8
        pts = [a + (b - a) * i / n for i in range(n + 1)]
        uv, _ = C.project(f, pts)
        dr.line([tuple(p) for p in uv], fill=c, width=1)
    dr.text((6, 6), str(f), fill=(255, 255, 0))
    return im


if __name__ == "__main__":
    out = sys.argv[1]; frames = [int(a) for a in sys.argv[2].split(",")]
    sc = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
    S = segs()
    ims = [draw(f, S) for f in frames]
    cols = 1 if len(ims) == 1 else 2
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (1280 * cols, 564 * rows))
    for i, im in enumerate(ims): sheet.paste(im, ((i % cols) * 1280, (i // cols) * 564))
    if sc != 1.0: sheet = sheet.resize((int(sheet.width * sc), int(sheet.height * sc)), Image.LANCZOS)
    sheet.save(out, quality=90)
