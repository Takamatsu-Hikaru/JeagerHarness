"""Find planar ring-like bands in the SfM landmark cloud (analysis only)."""
import numpy as np

PLY = r"D:\Craft\projects\shot-replica\shots\l3_ring2\sfm\points_0.ply"

def read(path):
    with open(path, "rb") as f:
        header = []
        for line in f:
            header.append(line.decode().strip())
            if header[-1] == "end_header":
                break
        data = np.fromfile(f, dtype=[("xyz", "<f4", (3,)), ("rgb", "u1", (3,))])
    return data["xyz"].astype(float), data["rgb"]

pts, rgb = read(PLY)
r_xy = np.hypot(pts[:, 0], pts[:, 1])
print("radius deciles", np.percentile(r_xy, [10,25,50,75,90,95,99]))

# z histogram, 2-unit bins
zo = np.argsort(pts[:, 2])
z = pts[zo, 2]
bins = np.arange(np.floor(z.min()), np.ceil(z.max()) + 2, 2)
hist, edges = np.histogram(z, bins)
order = np.argsort(hist)[::-1]
print("top z bands (2 units):")
for i in order[:15]:
    print(f"  z {edges[i]:7.1f}..{edges[i+1]:7.1f}  n={hist[i]}")

# algebraic circle fit
def fit_circle(P):
    x, y = P[:, 0], P[:, 1]
    A = np.c_[2*x, 2*y, np.ones(len(x))]
    b = x*x + y*y
    sol, *_ = np.linalg.lstsq(A, b, rcond=None)
    cx, cy = sol[0], sol[1]
    r = np.sqrt(sol[2] + cx*cx + cy*cy)
    res = np.abs(np.hypot(x-cx, y-cy) - r)
    return cx, cy, r, np.median(res), np.percentile(res, 90)

print("band fits (points r_xy>10):")
for i in order[:12]:
    m = (pts[:, 2] >= edges[i]) & (pts[:, 2] < edges[i+1]) & (r_xy > 10)
    P = pts[m]
    if len(P) < 40:
        continue
    cx, cy, r, med, p90 = fit_circle(P[:, :2])
    print(f"  z {edges[i]:7.1f}..{edges[i+1]:7.1f} n={len(P):4d} circle c=({cx:6.1f},{cy:6.1f}) r={r:5.1f} err med/p90={med:.2f}/{p90:.2f}")

# radial histogram of points by ring radius (xy)
print("xy radius hist (5 units):")
rh, re_ = np.histogram(r_xy, bins=np.arange(0, 90, 5))
for c, lo, hi in zip(rh, re_[:-1], re_[1:]):
    print(f"  r {lo:4.0f}-{hi:4.0f}: {c}")
