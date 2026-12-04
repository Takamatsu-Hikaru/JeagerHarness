"""Smoke bank / puff sprite textures for x07_topdown (own work)."""
import numpy as np, cv2, os
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
N = 1024

def fbm(n, seed, octaves=7, base=4):
    rng = np.random.RandomState(seed)
    out = np.zeros((n, n), np.float32); amp = 1.0; tot = 0.0; b = base
    for o in range(octaves):
        g = rng.rand(b, b).astype(np.float32)
        out += amp * cv2.resize(g, (n, n), interpolation=cv2.INTER_CUBIC)
        tot += amp; amp *= 0.55; b = min(b * 2, n)
    return out / tot

def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t)

def shade(field, alpha, light=(0.5, -0.6)):
    """RGB from the height field: bright crown, cool grey underside."""
    h = cv2.GaussianBlur(field, (0, 0), N * 0.03)
    gy, gx = np.gradient(h)
    nz = np.ones_like(gx); nl = np.sqrt(gx * gx + gy * gy + 1)
    lam = np.clip((-gx * light[0] - gy * light[1] + nz) / nl, 0, 1)
    lit = 0.20 + 1.00 * lam ** 0.95
    # a little vertical falloff: the underside of a bank is cooler
    y = np.mgrid[0:N, 0:N][0].astype(np.float32) / N
    under = np.clip(1.08 - 0.50 * y, 0.50, 1.02)
    r = lit * under * 1.00
    g = lit * under * 1.00
    b = lit * under * 0.995 + (1 - under) * 0.02
    return np.dstack([r, g, b])

def bank(seed=3, lobes=34, fill=0.78):
    rng = np.random.RandomState(seed)
    y, x = np.mgrid[0:N, 0:N].astype(np.float32) / N
    mask = np.zeros((N, N), np.float32)
    for i in range(lobes):
        cx = 0.5 + rng.normal(0, 0.20)
        cy = 0.55 + rng.normal(0, 0.15)
        r = rng.uniform(0.07, 0.21)
        d = np.sqrt(((x - cx)) ** 2 + ((y - cy) * 1.05) ** 2) / r
        mask = np.maximum(mask, np.clip(1 - d * d, 0, 1))
    n1 = fbm(N, seed, 7, 4)
    n2 = fbm(N, seed + 11, 6, 8)
    field = mask * 0.95 + n1 * 0.30 - (1 - fill * 0.5) * 0.30
    field = cv2.GaussianBlur(field, (0, 0), 2)
    a = smoothstep(0.05, 0.30, field)
    wx = np.clip(x / 0.09, 0, 1) * np.clip((1 - x) / 0.09, 0, 1)
    wy = np.clip(y / 0.07, 0, 1) * np.clip((1 - y) / 0.09, 0, 1)
    a *= (wx * wy) ** 0.55
    rgb = shade(field * 1.2, a)
    rgba = np.dstack([np.clip(rgb, 0, 1.2), np.clip(a, 0, 1)])
    return (np.clip(rgba, 0, 1) * 255).astype(np.uint8)

def puff(seed=7):
    rng = np.random.RandomState(seed)
    y, x = np.mgrid[0:N, 0:N].astype(np.float32) / N
    mask = np.zeros((N, N), np.float32)
    for i in range(16):
        cx = 0.5 + rng.normal(0, 0.10)
        cy = 0.53 + rng.normal(0, 0.07)
        r = rng.uniform(0.08, 0.19)
        d = np.sqrt((x - cx) ** 2 + ((y - cy) * 1.1) ** 2) / r
        mask = np.maximum(mask, np.clip(1 - d * d, 0, 1))
    n1 = fbm(N, seed, 6, 5)
    field = mask * 0.95 + n1 * 0.22 - 0.16
    field = cv2.GaussianBlur(field, (0, 0), 3)
    a = smoothstep(0.04, 0.22, field)
    wx = np.clip(x / 0.16, 0, 1) * np.clip((1 - x) / 0.16, 0, 1)
    wy = np.clip(y / 0.12, 0, 1) * np.clip((1 - y) / 0.16, 0, 1)
    a *= (wx * wy) ** 0.7
    rgb = shade(field * 1.3, a)
    rgba = np.dstack([np.clip(rgb, 0, 1.2), np.clip(a, 0, 1)])
    return (np.clip(rgba, 0, 1) * 255).astype(np.uint8)

for name, img in (("smokebank", bank(seed=3)), ("smokebank2", bank(seed=17, lobes=40)),
                  ("puff", puff(seed=7)), ("puff2", puff(seed=23))):
    p = os.path.join(here, 'tex', name + '.png')
    cv2.imwrite(p, cv2.cvtColor(img, cv2.COLOR_RGBA2BGRA))
    print('wrote', p, 'alpha mean', round(img[..., 3].mean(), 1), 'a>200', round((img[...,3]>200).mean(), 2))

def wall(seed=31):
    rng = np.random.RandomState(seed)
    y, x = np.mgrid[0:N, 0:N].astype(np.float32) / N
    mask = np.zeros((N, N), np.float32)
    # a row of big billows across the middle, plus smaller crowns on top
    for i in range(13):
        cx = 0.10 + 0.80 * (i / 12.0) + rng.normal(0, 0.03)
        cy = 0.58 + 0.10 * np.sin(i * 2.1) + rng.normal(0, 0.03)
        r = rng.uniform(0.13, 0.26)
        d = np.sqrt((x - cx) ** 2 + ((y - cy) * 1.0) ** 2) / r
        mask = np.maximum(mask, np.clip(1 - d * d, 0, 1))
    for i in range(10):
        cx = 0.15 + 0.70 * (i / 9.0) + rng.normal(0, 0.03)
        cy = 0.40 + rng.normal(0, 0.04)
        r = rng.uniform(0.07, 0.14)
        d = np.sqrt((x - cx) ** 2 + ((y - cy) * 1.1) ** 2) / r
        mask = np.maximum(mask, np.clip(1 - d * d, 0, 1))
    n1 = fbm(N, seed, 8, 5)
    n2 = fbm(N, seed + 7, 6, 12)
    field = mask * 0.92 + n1 * 0.22 + n2 * 0.10 - 0.12
    field = cv2.GaussianBlur(field, (0, 0), 3)
    a = smoothstep(0.05, 0.16, field)
    wx = np.clip(x / 0.06, 0, 1) * np.clip((1 - x) / 0.06, 0, 1)
    wy = np.clip(y / 0.05, 0, 1) * np.clip((1 - y) / 0.10, 0, 1)
    a *= (wx * wy) ** 0.5
    # shading: height field + creases where lobes meet
    h = cv2.GaussianBlur(field, (0, 0), N * 0.02)
    gy, gx = np.gradient(h)
    nz = np.ones_like(gx); nl = np.sqrt(gx * gx + gy * gy + 1)
    lam = np.clip((-gx * 0.55 - gy * 0.55 + nz) / nl, 0, 1)
    lit = 0.24 + 0.96 * lam ** 0.9
    yv = y
    under = np.clip(1.05 - 0.46 * yv, 0.52, 1.02)
    r = lit * under; g = lit * under * 1.0; b = lit * under * 0.99 + (1 - under) * 0.03
    rgba = np.dstack([np.clip(np.dstack([r, g, b]), 0, 1.2), np.clip(a, 0, 1)])
    return (np.clip(rgba, 0, 1) * 255).astype(np.uint8)

img = wall()
cv2.imwrite(os.path.join(here, 'tex', 'smokewall.png'), cv2.cvtColor(img, cv2.COLOR_RGBA2BGRA))
print('wrote smokewall.png alpha mean', round(img[..., 3].mean(), 1), 'a>200', round((img[..., 3] > 200).mean(), 2))
