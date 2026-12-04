"""Generate a tileable sea-surface height texture (grayscale) for shot x07."""
import numpy as np
import cv2, os
rng = np.random.RandomState(7)
N = 1024
y, x = np.mgrid[0:N, 0:N].astype(np.float32)
xs = x / N * 2 * np.pi
ys = y / N * 2 * np.pi
h = np.zeros((N, N), np.float32)
# directional wave components (wind from one side: mostly along X, compressed across)
for k in range(28):
    ang = rng.normal(0.35, 0.28)          # direction around 20 deg
    fx = np.cos(ang) * (rng.randint(6, 44))
    fy = np.sin(ang) * (rng.randint(6, 44)) * 2.2
    ph = rng.uniform(0, 2 * np.pi)
    amp = rng.uniform(0.25, 1.0) / (1 + 0.02 * (fx * fx + fy * fy) ** 0.5)
    h += amp * np.sin(fx * xs + fy * ys + ph)
# fine noise, tiled by mirroring
noise = rng.rand(256, 256).astype(np.float32)
noise = cv2.GaussianBlur(noise, (3, 3), 0)
noise = cv2.resize(noise, (N, N), interpolation=cv2.INTER_CUBIC)
h = h / (np.abs(h).max() + 1e-6) * 0.65 + noise * 0.35
h = (h - h.min()) / (h.max() - h.min())
img = (h * 255).astype(np.uint8)
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
cv2.imwrite(os.path.join(here, 'tex', 'waves.png'), img)
print('wrote', os.path.join(here, 'tex', 'waves.png'), img.mean(), img.std())
