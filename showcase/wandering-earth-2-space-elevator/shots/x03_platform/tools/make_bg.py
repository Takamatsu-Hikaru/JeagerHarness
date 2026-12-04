"""Generate the two forced-perspective background cards for x03_platform.
Coords are reference-frame pixels (1280x564, origin top-left), frame 270.
Writes shots/x03_platform/tex/bg_far.png (sky+sea+ships+crane) and bg_apron.png (deck + markings)."""
import os
import numpy as np
import cv2

OUT = os.path.join(os.path.dirname(__file__), "..", "tex")
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(7)


def canvas(x0, y0, x1, y1):
    w, h = int(x1 - x0), int(y1 - y0)
    return np.zeros((h, w, 3), np.float32), (x0, y0)


def P(origin, x, y):
    return int(round(x - origin[0])), int(round(y - origin[1]))


def soften(img, sigma=1.0):
    return cv2.GaussianBlur(img, (0, 0), sigma)


def draw_far():
    x0, y0, x1, y1 = -200, -150, 1480, 300
    img, org = canvas(x0, y0, x1, y1)
    h, w = img.shape[:2]
    yy = np.arange(h, dtype=np.float32)[:, None]
    yref = yy + y0
    # sky gradient (teal, brighter near horizon)
    top = np.array([135, 246, 240], np.float32)
    hor = np.array([195, 255, 246], np.float32)
    t = np.clip((yref + 50) / 170.0, 0, 1)[:, :, None]
    sky = top[None, None, :] * (1 - t) + hor[None, None, :] * t
    img[:] = sky
    # faint clouds
    over = img.copy()
    for (cx, cy, rx, ry, a) in ((1080, 12, 130, 26, 0.35), (1180, 44, 85, 22, 0.28),
                                (1015, 58, 95, 24, 0.22), (1245, 92, 70, 16, 0.16),
                                (760, 18, 120, 22, 0.18), (900, 30, 90, 18, 0.12),
                                (430, 8, 80, 16, 0.10)):
        cv2.ellipse(over, P(org, cx, cy), (int(rx), int(ry)), 0, 0, 360, (222, 244, 236), -1)
        over = over  # accumulate below with blending
        img = cv2.addWeighted(over, a, img, 1 - a, 0)
        over = img.copy()
    # sea band
    sea_top, sea_bot = 122.0, 282.0
    m = np.repeat(yref >= sea_top, w, axis=1)
    u = np.clip((yref - sea_top) / (sea_bot - sea_top), 0, 1)
    c0 = np.array([165, 240, 232], np.float32)
    c1 = np.array([120, 186, 180], np.float32)
    sea = c0[None, None, :] * (1 - u[:, :, None]) + c1[None, None, :] * u[:, :, None]
    sea = np.broadcast_to(sea, img.shape)
    img[m] = sea[m]
    # horizon line
    cv2.line(img, P(org, -200, 124), P(org, 1480, 124), (152, 206, 196), 2)
    # horizon haze line
    band = np.repeat((yref >= 118) & (yref < 128), w, axis=1)
    img[band] = np.array([186, 228, 218], np.float32) * 0.5 + img[band] * 0.5
    # subtle wave streaks
    for i in range(40):
        y = int(rng.uniform(140, 275))
        xa = int(rng.uniform(-60, 1200))
        ln = int(rng.uniform(40, 220))
        col = (168, 206, 197) if rng.random() < 0.5 else (128, 180, 172)
        cv2.line(img, P(org, xa, y), P(org, xa + ln, y + rng.integers(-1, 2)), col, 1)
    dark = np.array([8, 26, 28], np.float32)      # far structure silhouette
    dark2 = np.array([6, 20, 22], np.float32)
    deck = np.array([36, 58, 54], np.float32)
    # ---- big offshore base (centre-right)
    cv2.rectangle(img, P(org, 620, 205), P(org, 772, 258), tuple(dark.tolist()), -1)
    cv2.rectangle(img, P(org, 600, 158), P(org, 742, 212), tuple(dark2.tolist()), -1)
    cv2.rectangle(img, P(org, 638, 112), P(org, 722, 168), tuple(dark2.tolist()), -1)
    cv2.rectangle(img, P(org, 612, 196), P(org, 758, 210), tuple(deck.tolist()), -1)
    # small deck boxes
    for (bx, by, bw, bh) in ((628, 176, 22, 18), (664, 182, 26, 14), (700, 170, 18, 20)):
        cv2.rectangle(img, P(org, bx, by), P(org, bx + bw, by + bh), tuple(dark2.tolist()), -1)
    # crane boom (two chords) pointing left, slight rise
    cv2.line(img, P(org, 545, 140), P(org, 652, 116), (58, 72, 68), 8)
    cv2.line(img, P(org, 545, 152), P(org, 652, 128), (42, 56, 54), 5)
    for k in range(6):
        f = k / 5.0
        xa = 548 + f * 98
        ya = 140 - f * 24
        cv2.line(img, P(org, xa, ya), P(org, xa + 12, ya + 8), (110, 120, 112), 2)
    # hanging hook block
    cv2.line(img, P(org, 620, 130), P(org, 620, 186), (70, 82, 78), 2)
    cv2.rectangle(img, P(org, 613, 186), P(org, 628, 199), (56, 66, 62), -1)
    # radome on top
    cv2.circle(img, P(org, 682, 116), 16, (84, 100, 92), -1)
    cv2.circle(img, P(org, 682, 116), 16, (100, 116, 106), 2)
    # masts / dishes on the platform
    for (mx, my0, my1) in ((657, 112, 64), (704, 112, 78), (735, 140, 96)):
        cv2.line(img, P(org, mx, my0), P(org, mx, my1), (66, 82, 78), 2)
    cv2.circle(img, P(org, 704, 78), 7, (120, 128, 118), -1)
    # extra masts and deck clutter on the big platform
    for (mx, my0, my1, r) in ((628, 205, 150, 2), (668, 205, 140, 2), (716, 205, 168, 2),
                              (748, 205, 150, 1), (592, 205, 172, 1)):
        cv2.line(img, P(org, mx, my0), P(org, mx, my1), (24, 44, 42), r)
    cv2.line(img, P(org, 600, 205), P(org, 772, 205), (86, 106, 96), 3)
    cv2.line(img, P(org, 620, 258), P(org, 772, 258), (12, 30, 30), 3)
    # ---- left ships / structures
    cv2.rectangle(img, P(org, 388, 205), P(org, 545, 258), tuple(dark.tolist()), -1)
    cv2.rectangle(img, P(org, 430, 165), P(org, 505, 207), tuple(dark2.tolist()), -1)
    cv2.rectangle(img, P(org, 448, 148), P(org, 480, 168), (86, 112, 104), -1)
    cv2.rectangle(img, P(org, 300, 218), P(org, 420, 260), tuple(dark2.tolist()), -1)
    cv2.rectangle(img, P(org, 330, 195), P(org, 392, 220), (70, 100, 94), -1)
    cv2.rectangle(img, P(org, 248, 228), P(org, 332, 264), (54, 88, 83), -1)
    for (mx, my0, my1) in ((455, 150, 108), (470, 165, 120), (340, 196, 160), (400, 172, 140),
                           (510, 205, 172), (280, 228, 205)):
        cv2.line(img, P(org, mx, my0), P(org, mx, my1), (60, 82, 78), 2)
    # far white radome, left
    cv2.circle(img, P(org, 410, 96), 17, (186, 192, 178), -1)
    cv2.rectangle(img, P(org, 403, 110), P(org, 417, 150), (78, 98, 92), -1)
    # distant ship right of the platform
    cv2.rectangle(img, P(org, 795, 240), P(org, 862, 254), (64, 96, 90), -1)
    cv2.line(img, P(org, 828, 246), P(org, 828, 228), (70, 90, 86), 2)
    # deck edge / dark apron lip at the very bottom of this card
    cv2.rectangle(img, P(org, -60, 270), P(org, 1340, 282), (48, 54, 50), -1)
    # haze over the whole far card
    haze = np.array([176, 208, 200], np.float32)
    a = np.clip((yref + 40) / 380.0, 0.08, 0.36)[:, :, None]
    img = img * (1 - a) + haze[None, None, :] * a
    # soften distant detail, then grain
    img = cv2.GaussianBlur(img, (0, 0), 0.9)
    img += rng.normal(0, 1.5, img.shape)
    img = np.clip(img, 0, 255).astype(np.uint8)
    cv2.imwrite(os.path.join(OUT, "bg_far.png"), cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
    print("wrote bg_far.png", img.shape)


def draw_apron():
    x0, y0, x1, y1 = -200, 240, 1480, 400
    img, org = canvas(x0, y0, x1, y1)
    h, w = img.shape[:2]
    yy = np.arange(h, dtype=np.float32)[:, None]
    yref = yy + y0
    # base tan deck, darker toward the near edge
    c_far = np.array([128, 126, 108], np.float32)
    c_near = np.array([102, 102, 86], np.float32)
    t = np.clip((yref - 244) / 132.0, 0, 1)[:, :, None]
    img[:] = c_far[None, None, :] * (1 - t) + c_near[None, None, :] * t
    # large-scale blotches / dirt
    for i in range(60):
        cx, cy = rng.uniform(-60, 1340), rng.uniform(246, 372)
        rx, ry = rng.uniform(20, 130), rng.uniform(3, 14)
        c = rng.choice([(92, 94, 78), (72, 75, 62), (110, 108, 88)], p=[.5, .3, .2])
        cv2.ellipse(img, P(org, cx, cy), (int(rx), int(ry)), 0, 0, 360, tuple(float(v) for v in c), -1)
    # ---- markings (white, slightly hazy)
    wcol = (214, 214, 200)
    # main road running left->right with perspective (two edge lines + dashed centre)
    cv2.line(img, P(org, -60, 352), P(org, 760, 286), wcol, 3)
    cv2.line(img, P(org, -60, 333), P(org, 742, 275), wcol, 2)
    for k in range(18):
        f = k / 18.0
        xa = -60 + f * 790
        ya = 345 - f * 62
        cv2.line(img, P(org, xa, ya), P(org, xa + 16, ya - 1.3), wcol, 2)
    # cross lane mid-apron
    cv2.line(img, P(org, 420, 322), P(org, 1010, 300), wcol, 3)
    cv2.line(img, P(org, 430, 338), P(org, 1040, 315), wcol, 2)
    for k in range(10):
        f = k / 10.0
        xa = 450 + f * 560
        ya = 328 - f * 12
        cv2.line(img, P(org, xa, ya), P(org, xa + 10, ya - 6), wcol, 2)
    # taxi / parking lines upper right
    for k in range(6):
        xa = 780 + k * 36
        cv2.line(img, P(org, xa, 282), P(org, xa + 10, 300), wcol, 2)
    cv2.line(img, P(org, 770, 280), P(org, 1000, 280), wcol, 2)
    # a dark grate / hatch
    cv2.rectangle(img, P(org, 556, 318), P(org, 622, 342), (52, 56, 50), -1)
    cv2.rectangle(img, P(org, 562, 322), P(org, 616, 338), (38, 42, 38), -1)
    # small white vehicles / containers near the far edge
    for (vx, vy, vw, vh) in ((556, 268, 26, 12), (586, 270, 22, 10), (760, 266, 64, 20),
                             (834, 268, 30, 18), (900, 286, 40, 14), (474, 276, 30, 12)):
        cv2.rectangle(img, P(org, vx, vy), P(org, vx + vw, vy + vh), (150, 152, 140), -1)
        cv2.rectangle(img, P(org, vx, vy + vh - 3), P(org, vx + vw, vy + vh), (86, 90, 78), -1)
    # light pole bases + their long shadows
    for (px, sh) in ((330, 40), (420, 34), (640, 46), (694, 54), (860, 40), (980, 32)):
        cv2.line(img, P(org, px, 300), P(org, px, 300 - sh), (52, 58, 52), 2)
        cv2.line(img, P(org, px, 300), P(org, px + 26, 312), (70, 72, 60), 2)
    # far edge (water/deck boundary) + near dark lip
    cv2.rectangle(img, P(org, -60, 244), P(org, 1340, 258), (108, 120, 106), -1)
    cv2.rectangle(img, P(org, -60, 362), P(org, 1340, 376), (40, 45, 42), -1)
    cv2.line(img, P(org, -60, 360), P(org, 1340, 360), (30, 34, 32), 3)
    # haze/grain
    haze = np.array([132, 150, 136], np.float32)
    a = np.clip((yref - 244) / 500.0, 0.04, 0.14)[:, :, None]
    img = img * (1 - a) + haze[None, None, :] * a
    img += rng.normal(0, 1.6, img.shape)
    img = np.clip(img, 0, 255).astype(np.uint8)
    cv2.imwrite(os.path.join(OUT, "bg_apron.png"), cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
    print("wrote bg_apron.png", img.shape)


if __name__ == "__main__":
    draw_far()
