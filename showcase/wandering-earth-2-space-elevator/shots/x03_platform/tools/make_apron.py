"""Regenerate only the apron card texture (warmer deck + long road markings, ref frame 270)."""
import os
import numpy as np
import cv2

OUT = os.path.join(os.path.dirname(__file__), "..", "tex")
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(11)


def draw_apron():
    x0, y0, x1, y1 = -200, 240, 1480, 400
    w, h = x1 - x0, y1 - y0
    img = np.zeros((h, w, 3), np.float32)
    org = (x0, y0)

    def P(x, y):
        return int(round(x - org[0])), int(round(y - org[1]))

    yy = np.arange(h, dtype=np.float32)[:, None]
    yref = yy + y0
    # warm grey-tan deck: slightly lighter at the far edge
    c_far = np.array([102, 106, 94], np.float32)
    c_near = np.array([84, 88, 78], np.float32)
    t = np.clip((yref - 240) / 160.0, 0, 1)[:, :, None]
    img[:] = c_far[None, None, :] * (1 - t) + c_near[None, None, :] * t
    # blotchy wear
    for i in range(70):
        cx, cy = rng.uniform(-200, 1480), rng.uniform(242, 398)
        rx, ry = rng.uniform(24, 160), rng.uniform(2, 12)
        c = rng.choice([(138, 134, 112), (112, 110, 90), (160, 154, 128)], p=[.5, .3, .2])
        cv2.ellipse(img, P(cx, cy), (int(rx), int(ry)), 0, 0, 360, tuple(float(v) for v in c), -1)
    wcol = (186, 186, 172)
    # ---- main road: two long edge lines converging to the upper right
    cv2.line(img, P(-200, 372), P(1080, 300), wcol, 4)      # lower edge
    cv2.line(img, P(-200, 352), P(1030, 286), wcol, 3)      # upper edge
    for k in range(20):
        f = k / 20.0
        xa = -200 + f * 1150
        ya = 362 - f * 66
        cv2.line(img, P(xa, ya), P(xa + 60, ya - 3), wcol, 2)
    # ---- lane crossing on the right
    cv2.line(img, P(760, 340), P(1180, 306), wcol, 3)
    cv2.line(img, P(780, 356), P(1200, 322), wcol, 3)
    for k in range(9):
        f = k / 9.0
        xa = 800 + f * 380
        ya = 342 - f * 24
        cv2.line(img, P(xa, ya), P(xa + 8, ya - 22), wcol, 2)
    # ---- parking bay lines (upper middle)
    for k in range(8):
        xa = 500 + k * 34
        cv2.line(img, P(xa, 282), P(xa + 8, 306), wcol, 2)
    cv2.line(img, P(492, 280), P(760, 280), wcol, 2)
    # hatch / service pit
    cv2.rectangle(img, P(556, 316), P(624, 344), (54, 56, 48), -1)
    cv2.rectangle(img, P(562, 320), P(618, 340), (38, 40, 34), -1)
    for k in range(5):
        cv2.line(img, P(566, 323 + k * 3), P(614, 323 + k * 3), (70, 72, 60), 1)
    # small vehicles / containers along the far edge
    for (vx, vy, vw, vh) in ((498, 268, 30, 13), (532, 271, 24, 11), (612, 268, 34, 13),
                             (652, 270, 22, 11), (770, 264, 66, 22), (842, 268, 30, 18),
                             (880, 280, 42, 14), (460, 276, 28, 11)):
        cv2.rectangle(img, P(vx, vy), P(vx + vw, vy + vh), (152, 150, 134), -1)
        cv2.rectangle(img, P(vx, vy + vh - 3), P(vx + vw, vy + vh), (104, 106, 90), -1)
        cv2.line(img, P(vx, vy + vh + 1), P(vx + vw + 8, vy + vh + 1), (76, 78, 66), 2)
    # light poles and their long shadows
    for (px, sh) in ((330, 40), (420, 34), (640, 46), (700, 56), (860, 40), (980, 32)):
        cv2.line(img, P(px, 300), P(px, 300 - sh), (46, 50, 44), 2)
        cv2.line(img, P(px, 300), P(px + 30, 312), (74, 76, 64), 2)
    # far edge and near lip
    cv2.rectangle(img, P(-200, 240), P(1480, 256), (112, 118, 100), -1)
    cv2.line(img, P(-200, 256), P(1480, 256), (142, 144, 124), 2)
    cv2.rectangle(img, P(-200, 362), P(1480, 400), (46, 50, 44), -1)
    cv2.line(img, P(-200, 360), P(1480, 360), (30, 34, 30), 3)
    # haze + grain
    haze = np.array([150, 158, 138], np.float32)
    a = np.clip((yref - 240) / 600.0, 0.03, 0.12)[:, :, None]
    img = img * (1 - a) + haze[None, None, :] * a
    img += rng.normal(0, 1.4, img.shape)
    img = np.clip(img, 0, 255).astype(np.uint8)
    cv2.imwrite(os.path.join(OUT, "bg_apron.png"), cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
    print("wrote bg_apron.png", img.shape)


if __name__ == "__main__":
    draw_apron()
