"""Fit a pinhole camera (pose + focal) to hand-picked 2D-3D correspondences, scanning focal length.
Writes sfm/cam_<frame>.json with Blender loc / rot (XYZ deg) / lens (36 mm sensor)."""
import json, math, sys
import cv2, numpy as np
from pathlib import Path
H = Path(__file__).resolve().parents[1]
B, SLOPE, ZB = 16.0, 0.6, 7.1
sy = lambda z: B - SLOPE*(z-ZB)
PTS = {
 870: [((11.4, 12.8, 13.0), (323, 157)), ((11.4, -12.8, 13.0), (570, 13)), ((-11.4, -12.8, 13.0), (717, 180)),
       ((-11.4, 12.8, 13.0), (440, 370)), ((14.8, sy(9.3), 9.3), (253, 213)), ((-15.0, sy(9.35), 9.35), (377, 453)),
       ((0.5, -1.5, 13.0), (510, 170)), ((1.8, 7.0, 13.0), (420, 220))],
 270: [((14.8, sy(9.3), 9.3), (453.1, 436.9)), ((-15.0, sy(9.35), 9.35), (671.4, 451.7)),
       ((36.8, 17.2, 7.1), (296.0, 455.7)), ((-36.8, 17.2, 7.1), (834.3, 487.1)), ((0.5, -1.5, 13.0), (594.3, 368.9)),
       ((0.0, 15.75, 1.25), (557.1, 514.0)), ((13.6, 15.6, 1.1), (457.0, 501.4)), ((-13.6, 15.6, 1.1), (655.4, 515.7))],
}
ZC = 0.95   # build.py ZC: PTS z values are pre-shift
PTS = {k: [((p[0], p[1], p[2] + ZC), q) for p, q in v] for k, v in PTS.items()}


def solve(f, P3, P2):
    K = np.array([[f, 0, 640], [0, f, 282], [0, 0, 1.0]])
    ok, rv, tv = cv2.solvePnP(P3, P2, K, None, flags=cv2.SOLVEPNP_SQPNP)
    ok, rv, tv = cv2.solvePnP(P3, P2, K, None, rv, tv, True, cv2.SOLVEPNP_ITERATIVE)
    pr, _ = cv2.projectPoints(P3, rv, tv, K, None)
    e = np.linalg.norm(pr.reshape(-1, 2) - P2, axis=1)
    return e.mean(), rv, tv, e
USE = {}                                  # all points (pad-only planar fit was ambiguous, see REPORT)
FIX_F = {}
for fr, pts in PTS.items():
    pts = [pts[i] for i in USE.get(fr, range(len(pts)))]
    P3 = np.array([p for p, _ in pts], float); P2 = np.array([q for _, q in pts], float)
    fs = [FIX_F[fr]] if fr in FIX_F else np.geomspace(250, 8000, 160)
    best = min((solve(f, P3, P2) + (f,) for f in fs), key=lambda r: r[0])
    err, rv, tv, e, f = best
    Rcv = cv2.Rodrigues(rv)[0]; loc = (-Rcv.T @ tv).ravel()
    Rbl = Rcv.T @ np.diag([1, -1, -1])
    ry = math.asin(-max(-1, min(1, Rbl[2, 0]))); rx = math.atan2(Rbl[2, 1], Rbl[2, 2]); rz = math.atan2(Rbl[1, 0], Rbl[0, 0])
    look = loc - Rbl[:, 2] * np.linalg.norm(loc)
    d = {"f": fr, "loc": [round(float(v), 3) for v in loc], "rot": [round(math.degrees(a), 3) for a in (rx, ry, rz)],
         "lens": round(f / 1280 * 36, 3), "look": [round(float(v), 2) for v in look], "mean_err_px": round(float(err), 2),
         "per_point_px": [round(float(v), 1) for v in e]}
    json.dump(d, open(H/f"sfm/cam_{fr}.json", "w"), indent=1); print(d)
