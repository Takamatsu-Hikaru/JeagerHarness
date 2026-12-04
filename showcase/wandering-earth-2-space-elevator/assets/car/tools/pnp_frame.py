"""Refine one frame's camera by PnP on the LINES.json anchors (lens fixed to the SfM 60.02 mm), starting
from the interpolated SfM camera. Writes sfm/cam_<frame>.json. usage: pnp_frame.py 1700"""
import json, math, sys
import cv2, numpy as np
from pathlib import Path
H = Path(__file__).resolve().parents[1]
fr = sys.argv[1]
L = json.load(open(H/"LINES.json")); A3 = json.load(open(H/"preview/anchors.json"))["_3d"]
an = L["frames"][fr]["anchors"]
names = [n for n in an if n in A3]
P3 = np.array([A3[n] for n in names], float); P2 = np.array([an[n] for n in names], float)
f = 60.02389429005602 / 36 * 1280
K = np.array([[f, 0, 640], [0, f, 282], [0, 0, 1.0]])
ok, rv, tv = cv2.solvePnP(P3, P2, K, None, flags=cv2.SOLVEPNP_SQPNP)
ok, rv, tv = cv2.solvePnP(P3, P2, K, None, rv, tv, True, cv2.SOLVEPNP_ITERATIVE)
pr, _ = cv2.projectPoints(P3, rv, tv, K, None); e = np.linalg.norm(pr.reshape(-1, 2) - P2, axis=1)
Rcv = cv2.Rodrigues(rv)[0]; loc = (-Rcv.T @ tv).ravel(); Rbl = Rcv.T @ np.diag([1, -1, -1])
ry = math.asin(-max(-1, min(1, Rbl[2, 0]))); rx = math.atan2(Rbl[2, 1], Rbl[2, 2]); rz = math.atan2(Rbl[1, 0], Rbl[0, 0])
d = {"f": int(fr), "loc": [round(float(v), 3) for v in loc], "rot": [round(math.degrees(a), 3) for a in (rx, ry, rz)],
     "lens": 60.024, "look": [round(float(v), 2) for v in loc - Rbl[:, 2] * np.linalg.norm(loc)],
     "mean_err_px": round(float(e.mean()), 2), "max_err_px": round(float(e.max()), 1),
     "note": "PnP on LINES.json anchors, lens fixed to the SfM solve"}
json.dump(d, open(H/f"sfm/cam_{fr}.json", "w"), indent=1); print(d)
