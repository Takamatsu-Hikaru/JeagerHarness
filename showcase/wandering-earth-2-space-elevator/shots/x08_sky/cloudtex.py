"""Generate cumulus cloud-bank sprite textures for x08_sky (RGBA PNG).

Metaball-style puffs + fBm warping, pseudo-3D shading (light from upper-left), flat-ish base.
usage: .venv/Scripts/python cloudtex.py
"""
import os
import numpy as np
from PIL import Image
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(HERE, "tex")
os.makedirs(TEX, exist_ok=True)
W, H = 768, 480


def value_noise(shape, cells, seed):
    rs = np.random.RandomState(seed)
    gh = max(2, int(round(cells * shape[0] / shape[1])))
    g = rs.rand(gh + 1, cells + 1).astype(np.float32)
    z = ndimage.zoom(g, (shape[0] / gh, shape[1] / cells), order=3)
    z = z[:shape[0], :shape[1]]
    if z.shape != shape:
        z = np.pad(z, ((0, shape[0] - z.shape[0]), (0, shape[1] - z.shape[1])), mode='reflect')
    z -= z.mean()
    z /= max(z.std(), 1e-6)
    return z


def fbm(shape, base_cells, octaves, seed, gain=0.55):
    out = np.zeros(shape, np.float32)
    amp = 1.0
    cells = base_cells
    for i in range(octaves):
        out += amp * value_noise(shape, max(2, int(cells)), seed + i * 97)
        amp *= gain
        cells *= 2
    out -= out.mean()
    out /= max(out.std(), 1e-6)
    return out


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def gauss_field(shape, cx, cy, rx, ry, power=2.0):
    h, w = shape
    yy, xx = np.mgrid[0:h, 0:w]
    d2 = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
    return np.exp(-power * d2).astype(np.float32)


def make_cloud(seed, w=W, h=H, base_y=0.72, spread=(0.14, 0.86), density=1.0):
    rs = np.random.RandomState(seed)
    shape = (h, w)
    yy, xx = np.mgrid[0:h, 0:w]
    field = np.zeros(shape, np.float32)
    # large body puffs
    nb = rs.randint(9, 14)
    centers = []
    for i in range(nb):
        cx = rs.uniform(spread[0], spread[1]) * w
        cy = rs.uniform(base_y - 0.05, base_y - 0.30) * h
        r = rs.uniform(0.075, 0.155) * w
        ry = r * rs.uniform(0.55, 0.85)
        centers.append((cx, cy, r, ry))
        field += gauss_field(shape, cx, cy, r, ry, 1.6)
    # top puffs (smaller, climbing)
    for i in range(rs.randint(8, 14)):
        cx = rs.uniform(spread[0] + 0.05, spread[1] - 0.05) * w
        cy = rs.uniform(base_y - 0.34, base_y - 0.62) * h
        r = rs.uniform(0.035, 0.095) * w
        centers.append((cx, cy, r, r * rs.uniform(0.7, 1.0)))
        field += 0.85 * gauss_field(shape, cx, cy, r, r * 0.85, 1.5)
    # small cauliflower puffs everywhere
    for i in range(26):
        cx = rs.uniform(spread[0], spread[1]) * w
        cy = rs.uniform(base_y - 0.55, base_y - 0.02) * h
        r = rs.uniform(0.018, 0.055) * w
        centers.append((cx, cy, r, r))
        field += 0.55 * gauss_field(shape, cx, cy, r, r * 0.85, 1.3)
    # fBm warp of sampling coordinates (billow the silhouettes)
    warp = fbm(shape, 8, 4, seed + 11)
    w2 = fbm(shape, 26, 3, seed + 12)
    fine = fbm(shape, 90, 2, seed + 13)
    # recompute field warped by low-freq noise: cheap version = modulate field
    field *= (1.0 + 0.16 * warp)
    field *= (1.0 + 0.10 * w2)
    # ragged, slightly noisy base line
    base_local = base_y + 0.045 * warp + 0.020 * w2
    yf = yy / (h - 1.0)
    base = smoothstep(np.float32(base_local + 0.035), np.float32(base_local - 0.035), yf)
    field = field * base
    # side falloff
    xf = xx / (w - 1.0)
    field *= smoothstep(0.02, 0.10, xf) * smoothstep(0.98, 0.90, xf)
    # alpha: soft but lumpy with the fine noise (used as boundary perturbation, no holes)
    aa = field * density + 0.05 * fine + 0.04 * w2 - 0.04
    alpha = smoothstep(-0.10, 0.30, aa)
    # soft haze feather + a little torn detail at the boundary
    alpha = np.clip(alpha + 0.04 * fine * alpha * (1 - alpha) * 4.0, 0, 1)
    # close small lace holes so the bank reads solid (holes only at the silhouette)
    solid = ndimage.binary_closing(alpha > 0.35, np.ones((9, 9)))
    alpha = np.maximum(alpha, ndimage.gaussian_filter(solid.astype(np.float32), 3.0) * 0.98)
    # fill interior holes so the bank reads solid, then soften
    filled = ndimage.binary_fill_holes(alpha > 0.30)
    alpha = np.maximum(alpha, ndimage.gaussian_filter(filled.astype(np.float32), 3.0) * 0.97)
    alpha = ndimage.gaussian_filter(alpha, 4.2)
    # drop stray specks
    lab, n = ndimage.label(alpha > 0.10)
    sizes = ndimage.sum(alpha > 0.10, lab, range(1, n + 1))
    keep = np.zeros(n + 1, bool)
    keep[1:] = sizes > 700
    alpha *= keep[lab]
    alpha = np.clip(alpha, 0, 1)
    # thickness -> smooth height -> normal -> lambert shading (big soft forms only)
    thick = ndimage.gaussian_filter(field, 16)
    thn = thick / max(thick.max(), 1e-6)
    height = np.sqrt(np.clip(thn, 0, 1))
    gy, gx = np.gradient(height)
    nx, ny = -gx * 3.0, -gy * 3.0
    nz = np.ones_like(nx)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    L = np.array([-0.50, -0.72, 0.48])
    L /= np.linalg.norm(L)
    lam = np.clip((nx * L[0] + ny * L[1] + nz * L[2]) / ln, 0, 1)
    ao = 0.62 + 0.38 * np.clip(thn * 1.5, 0, 1)
    topness = np.clip((base_y - yf) / 0.55, 0, 1)
    underside = 0.66 + 0.34 * smoothstep(-0.02, 0.22, base_y - yf)
    sun = lam ** 0.9
    light = (0.40 + 0.70 * sun) * ao * underside
    # cauliflower texture: mid-scale brightness modulation + a little fine grain
    mid_s = ndimage.gaussian_filter(w2, 5.0)
    mid_s /= max(np.abs(mid_s).max(), 1e-6)
    fine_s = ndimage.gaussian_filter(fine, 2.0)
    fine_s /= max(np.abs(fine_s).max(), 1e-6)
    detail = 0.90 + 0.10 * mid_s + 0.03 * fine_s
    shadow = np.array([0.40, 0.47, 0.55], np.float32)
    lit = np.array([1.28, 1.26, 1.18], np.float32)
    l1 = np.clip(light, 0, 1)[..., None]
    col = shadow * (1 - l1) + lit * l1
    col *= detail[..., None]
    col *= (0.90 + 0.12 * topness)[..., None]
    rgba = np.zeros((h, w, 4), np.float32)
    rgba[..., :3] = np.clip(col, 0, 3.0)
    rgba[..., 3] = alpha
    return rgba, alpha


def main():
    variants = [(11, 0.74, 1.00), (23, 0.80, 0.95), (37, 0.70, 1.05), (53, 0.77, 1.00)]
    sky = np.array([0.41, 0.61, 0.62], np.float32)
    tiles = []
    for i, (seed, base_y, dens) in enumerate(variants):
        rgba, alpha = make_cloud(seed, base_y=base_y, density=dens)
        im = Image.fromarray((np.clip(rgba, 0, 1) * 255).astype(np.uint8), "RGBA")
        p = os.path.join(TEX, f"cloud_{i}.png")
        im.save(p)
        a = rgba[..., 3:4]
        comp = rgba[..., :3] * a + sky[None, None, :] * (1 - a)
        tiles.append((np.clip(comp, 0, 1) * 255).astype(np.uint8))
        print(p, "coverage %.2f" % (alpha > 0.3).mean())
    sheet = np.concatenate([np.concatenate(tiles[:2], 1), np.concatenate(tiles[2:], 1)], 0)
    out = os.path.join(HERE, "cmp", "cloudtex_preview.jpg")
    Image.fromarray(sheet).resize((1280, 800), Image.LANCZOS).save(out, quality=92)
    print(out)


if __name__ == "__main__":
    main()
