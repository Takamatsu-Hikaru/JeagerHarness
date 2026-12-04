"""Triangulate traced image points through the dense camera: a point picked at (frame, u, v) is tracked
with LK (chained, forward-backward checked, 31 px window) up to `span` frames each way and triangulated.
usage: .venv/Scripts/python shots/l7_dock_a7/tools/tritrack.py 2740 name:u,v name:u,v ... [--span 12]
"""
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import camlib as cl  # noqa: E402

LK = dict(winSize=(31, 31), maxLevel=4, criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 40, 0.01))
_g = {}


def g(f):
    if f not in _g:
        _g[f] = cl.img(f, True)
    return _g[f]


def track(f0, pts, span):
    pts = np.float32(pts).reshape(-1, 1, 2)
    obs = [{f0: tuple(p[0])} for p in pts]
    for d in (1, -1):
        cur = pts.copy()
        ok = np.ones(len(pts), bool)
        for s in range(1, span + 1):
            a, b = f0 + d * (s - 1), f0 + d * s
            if b < 2610 or b > 2804:
                break
            n, st, _ = cv2.calcOpticalFlowPyrLK(g(a), g(b), cur, None, **LK)
            bk, st2, _ = cv2.calcOpticalFlowPyrLK(g(b), g(a), n, None, **LK)
            fb = np.linalg.norm((bk - cur).reshape(-1, 2), axis=1)
            ok &= (st.ravel() == 1) & (st2.ravel() == 1) & (fb < 0.7)
            cur = n
            for i in np.where(ok)[0]:
                obs[i][b] = tuple(n[i, 0])
    return obs


def tri_points(f0, pts, span=12):
    res = []
    for o in track(f0, pts, span):
        if len(o) < 3:
            res.append((None, o, {}))
            continue
        X, err = cl.tri(o)
        # drop worst views iteratively if error is large
        while max(err.values()) > 2.0 and len(o) > 4:
            w = max(err, key=err.get)
            o = {k: v for k, v in o.items() if k != w}
            X, err = cl.tri(o)
        res.append((X, o, err))
    return res


if __name__ == "__main__":
    args = sys.argv[1:]
    span = 12
    if "--span" in args:
        i = args.index("--span")
        span = int(args[i + 1])
        args = args[:i] + args[i + 2:]
    f0 = int(args[0])
    names, pts = [], []
    for a in args[1:]:
        n, uv = a.split(":")
        names.append(n)
        pts.append([float(v) for v in uv.split(",")])
    for n, (X, o, err) in zip(names, tri_points(f0, pts, span)):
        if X is None:
            print(f"{n:24s} tracked in {len(o)} frames only")
            continue
        r = np.hypot(X[0] - 17, X[1] - 3)
        az = np.degrees(np.arctan2(X[1] - 3, X[0] - 17))
        print(f"{n:24s} X=({X[0]:7.2f},{X[1]:7.2f},{X[2]:7.2f}) r={r:6.2f} az={az:6.1f}  views={len(o):2d} "
              f"span={min(o)}-{max(o)} maxerr={max(err.values()):.2f}")
