"""Generate cloud/steam sprite textures (RGBA) for shot x07_topdown. Own work, no downloads."""
import numpy as np, cv2, os
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def fbm(N, seed, octaves=7, base=3):
    rng = np.random.RandomState(seed)
    out = np.zeros((N, N), np.float32); amp = 1.0; tot = 0.0; b = base
    for o in range(octaves):
        n = rng.rand(b, b).astype(np.float32)
        n = cv2.resize(n, (N, N), interpolation=cv2.INTER_CUBIC)
        out += amp * n; tot += amp; amp *= 0.52; b = min(b * 2, N)
    return out / tot

def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)

def make_cloud(N=1024, seed=1):
    rng = np.random.RandomState(seed)
    y, x = np.mgrid[0:N, 0:N].astype(np.float32) / N
    X, Y = x, y
    mask = np.zeros((N, N), np.float32)
    for i in range(46):
        cx = 0.5 + rng.normal(0, 0.19)
        cy = 0.62 + rng.normal(0, 0.14)
        r = rng.uniform(0.06, 0.17)
        d = np.sqrt((x - cx) ** 2 + ((y - cy) * 1.15) ** 2)
        mask = np.maximum(mask, np.clip(1 - (d / r) ** 2, 0, 1))
    n1 = fbm(N, seed, 7, 5)
    n2 = fbm(N, seed + 40, 6, 10)
    field = (mask * 0.9 + n1 * 0.32 - 0.32)
    field = cv2.GaussianBlur(field, (0, 0), 3)
    a = smoothstep(0.02, 0.16, field)
    # fade to zero at the card borders so the quad edge never shows
    wx = np.clip(X / 0.14, 0, 1) * np.clip((1 - X) / 0.14, 0, 1)
    wy = np.clip(Y / 0.10, 0, 1) * np.clip((1 - Y) / 0.14, 0, 1)
    a *= (wx * wy) ** 0.7
    # height-field normals for puff shading
    h = cv2.GaussianBlur(field, (0, 0), N * 0.02)
    gy, gx = np.gradient(h * 6.0)
    nz = np.ones_like(gx)
    nl = np.sqrt(gx * gx + gy * gy + 1.0)
    lx, ly, lz = 0.45, -0.62, 0.65            # light from upper right
    lam = np.clip((-gx * lx - gy * ly + nz * lz) / nl, 0, 1)
    shade = 0.42 + 0.80 * lam ** 0.85
    shade *= 0.88 + 0.24 * n2
    lit = np.clip(1 - (y - 0.2) / 0.8, 0, 1)
    rgb = np.dstack([shade * (0.97 + 0.04 * lit), shade * (0.99 + 0.01 * lit),
                     shade * (0.99 + 0.03 * lit)])
    rgba = np.dstack([np.clip(rgb, 0, 1.2), np.clip(a, 0, 1)])
    return (np.clip(rgba, 0, 1) * 255).astype(np.uint8)

def make_steam(W=1024, H=512, seed=5):
    rng = np.random.RandomState(seed)
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    xn, yn = x / W, y / H
    axis = 0.5 + 0.2 * xn ** 1.3
    width = 0.03 + 0.24 * xn ** 1.15
    d = np.abs(yn - axis) / width
    prof = np.clip(1 - d ** 1.4, 0, 1) ** 0.7
    rngn = rng.rand(max(4, H // 4), max(8, W // 12)).astype(np.float32)
    streak = cv2.resize(rngn, (W, H), interpolation=cv2.INTER_CUBIC)
    streak = cv2.GaussianBlur(streak, (0, 0), 5)
    n2 = cv2.GaussianBlur(streak, (0, 0), 2)
    a = prof * np.clip(n2 * 2.6 - 0.3, 0, 1)
    a *= smoothstep(0.0, 0.05, xn) * smoothstep(1.0, 0.70, xn)
    a *= np.clip((0.5 - np.abs(yn - 0.5)) / 0.14, 0, 1) ** 0.6
    a = cv2.GaussianBlur(a, (0, 0), 4)
    h = cv2.GaussianBlur(a, (0, 0), 9)
    gy, gx = np.gradient(h)
    lam = np.clip((-gx * 0.2 - gy * 0.5 + 0.8) / np.sqrt(gx*gx*4 + gy*gy*4 + 1), 0, 1)
    shade = 0.55 + 0.6 * lam
    rgb = np.dstack([shade * 0.99, shade, shade * 1.0])
    rgba = np.dstack([np.clip(rgb, 0, 1), np.clip(a, 0, 1)])
    return (rgba * 255).astype(np.uint8)

for name, img in (("cloud", make_cloud(seed=1)), ("cloud2", make_cloud(seed=9)), ("steam", make_steam())):
    p = os.path.join(here, 'tex', name + '.png')
    cv2.imwrite(p, cv2.cvtColor(img, cv2.COLOR_RGBA2BGRA))
    print('wrote', p, img.shape, 'alpha mean', img[..., 3].mean().round(1))
