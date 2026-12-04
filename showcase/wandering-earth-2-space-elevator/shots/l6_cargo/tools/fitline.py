"""Fit (y,z) of a line parallel to local X from observations [(frame, px_x, px_y), ...]."""
import sys, numpy as np
from scipy.optimize import least_squares
sys.path.insert(0, r"D:\Craft\projects\shot-replica\shots\l6_cargo\tools")
import camlib as C

def fit(obs, y0=15, z0=-5):
    def res(p):
        y, z = p; r = []
        for f, u, v in obs:
            xs = np.linspace(-300, 80, 761)
            uv, d = C.project(f, np.c_[xs, np.full_like(xs, y), np.full_like(xs, z)])
            ok = d > 1
            i = np.argmin(np.abs(uv[ok, 0] - u))
            r.append(uv[ok][i, 1] - v)
        return r
    s = least_squares(res, [y0, z0])
    return s.x, s.fun

if __name__ == "__main__":
    import json
    obs = json.loads(sys.argv[1])
    p, r = fit(obs)
    print("y=%.1f z=%.1f" % tuple(p), "res", np.round(r, 1))
