"""Fit the physical rings: select landmarks that project onto each ring in the reference,
then fit a 3D plane+circle (analysis only)."""
import json, math, os
import numpy as np

ROOT = r"D:\Craft\projects\shot-replica\shots\l3_ring2"
KEYS = json.load(open(os.path.join(ROOT, "sfm", "keys_0.json")))
FP = 52.331654070113345 / 36.0 * 1280.0

def read_ply(path):
    with open(path, "rb") as f:
        h = []
        for line in f:
            h.append(line.decode().strip())
            if h[-1] == "end_header":
                break
        d = np.fromfile(f, dtype=[("xyz", "<f4", (3,)), ("rgb", "u1", (3,))])
    return d["xyz"].astype(float)

PTS = read_ply(os.path.join(ROOT, "sfm", "points_0.ply"))

def keyat(f):
    fs = [q["f"] for q in KEYS]
    i = int(np.searchsorted(fs, f)); i = min(i, len(KEYS) - 1)
    if fs[i] == f:
        return KEYS[i]
    a, b = KEYS[i - 1], KEYS[i]
    t = (f - a["f"]) / (b["f"] - a["f"])
    return {"loc": [x + (y - x) * t for x, y in zip(a["loc"], b["loc"])],
            "rot": [x + (y - x) * t for x, y in zip(a["rot"], b["rot"])]}

def R_of(rot):
    rx, ry, rz = [math.radians(v) for v in rot]
    cx, sx = math.cos(rx), math.sin(rx); cy, sy = math.cos(ry), math.sin(ry); cz, sz = math.cos(rz), math.sin(rz)
    return (np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
            @ np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
            @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]]))

def project(f, P):
    q = keyat(f); R = R_of(q["rot"]); C = np.array(q["loc"])
    V = (P - C) @ R  # = R^T (P-C) for each row
    z = -V[:, 2]
    out = np.full((len(P), 2), np.nan)
    ok = z > 1e-6
    out[ok, 0] = 640 + FP * V[ok, 0] / z[ok]
    out[ok, 1] = 282 - FP * V[ok, 1] / z[ok]
    return out, ok

def select(frame, center, r0, r1):
    uv, ok = project(frame, PTS)
    r = np.hypot(uv[:, 0] - center[0], uv[:, 1] - center[1])
    return ok & (r > r0) & (r < r1)

def fit_circle3d(P):
    c0 = P.mean(0)
    Q = P - c0
    _, s, vt = np.linalg.svd(Q, full_matrices=False)
    n = vt[2]
    # basis in plane
    u = vt[0]; v = vt[1]
    x = Q @ u; y = Q @ v
    A = np.c_[2 * x, 2 * y, np.ones(len(x))]
    b = x * x + y * y
    sol, *_ = np.linalg.lstsq(A, b, rcond=None)
    cx, cy = sol[0], sol[1]
    r = math.sqrt(max(sol[2] + cx * cx + cy * cy, 0))
    center = c0 + cx * u + cy * v
    res = np.abs(np.hypot(x - cx, y - cy) - r)
    return n, center, r, np.median(res), np.percentile(res, 90), s

# regions: frame, screen center, r0, r1, plus a second frame for consistency
REGIONS = [
    ("star_ring", [(2010, (660, 250), 130, 300), (2020, (680, 300), 180, 380)]),
    ("big_near_2030", [(2030, (660, 430), 280, 470), (2035, (660, 430), 300, 500)]),
    ("small_2060", [(2060, (650, 110), 60, 160), (2075, (650, 120), 80, 200)]),
    ("gate_2090", [(2090, (660, 160), 200, 330), (2100, (660, 170), 300, 480)]),
]

for name, regs in REGIONS:
    mask = np.ones(len(PTS), bool)
    for f, c, r0, r1 in regs:
        m = select(f, c, r0, r1)
        print(f"{name} f{f}: {m.sum()} pts")
        mask &= m
    P = PTS[mask]
    print(f"  shared: {len(P)}")
    if len(P) >= 6:
        n, center, r, med, p90, s = fit_circle3d(P)
        print(f"  plane n={np.round(n,3)} center={np.round(center,1)} r={r:.1f} err={med:.2f}/{p90:.2f} sv={np.round(s,1)}")
        # how face-on? angle between n and camera forward at first region frame
        q = keyat(regs[0][0]); R = R_of(q["rot"]); fwd = -R[:, 2]
        ang = math.degrees(math.acos(min(1, abs(np.dot(n, fwd)))))
        print(f"  angle between plane normal and camera forward: {ang:.1f} deg")
        # project fitted circle into both frames and print bbox
        u = np.cross(n, [0, 0, 1]);
        if np.linalg.norm(u) < 1e-4:
            u = np.cross(n, [0, 1, 0])
        u /= np.linalg.norm(u); v = np.cross(n, u)
        circ = center + r * (np.cos(np.linspace(0, 2 * np.pi, 64))[:, None] * u + np.sin(np.linspace(0, 2 * np.pi, 64))[:, None] * v)
        for f, c, r0, r1 in regs:
            uv, ok2 = project(f, circ)
            if ok2.sum():
                print(f"  proj f{f}: x[{np.nanmin(uv[:,0]):.0f},{np.nanmax(uv[:,0]):.0f}] y[{np.nanmin(uv[:,1]):.0f},{np.nanmax(uv[:,1]):.0f}]")
