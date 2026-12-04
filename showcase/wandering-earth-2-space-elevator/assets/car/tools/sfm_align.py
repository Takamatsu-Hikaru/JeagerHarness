"""Similarity transform SfM(hull segment 1595-1757) -> car asset frame, from triangulated features.
Writes sfm/align.json (s, R, t, residuals) and sfm/hull_keys_car.json (camera keys in car frame)."""
import json, math
import numpy as np
from pathlib import Path
H = Path(__file__).resolve().parents[1]
ROOT = H.parents[1]
F = {k: np.array(v) for k, v in json.load(open(H/"sfm/features.json")).items()}
B, SLOPE, ZB = 16.0, 0.6, 7.1
sy = lambda z: B - SLOPE*(z-ZB)
MODEL = {  # feature -> car-frame point (keep in sync with build.py anchor_points)
 "door_px_port": (9.2, 15.88, 5.95), "door_nx_port": (-9.2, 15.88, 5.95),
 "centre_port": (0.0, 16.09, 6.15), "emblem": (0.0, 15.27, 1.25),
 "win_px_outer": (6.94, 16.02, 5.95), "win_px_inner": (2.92, 16.02, 5.95),
 "upper_UEG": (14.8, sy(9.0), 9.0), "upper_02": (-15.0, sy(9.05), 9.05),
 "bracket_px": (6.3, 16.95, -1.05), "bracket_nx": (-6.3, 16.95, -1.05),
 "pod_px_02": (36.8, 17.2, 7.3), "pod_nx_02": (-36.8, 17.2, 7.3),
 "lamp_nx": (-18.15, 15.0, 5.95),
}
FIT = ["door_px_port", "door_nx_port", "centre_port", "emblem", "win_px_outer", "win_px_inner",
       "upper_UEG", "upper_02", "bracket_px", "bracket_nx"]          # hull-only fit; pods are checked
def umeyama(X, Y):
    mx, my = X.mean(0), Y.mean(0); Xc, Yc = X-mx, Y-my
    U, S, Vt = np.linalg.svd(Yc.T @ Xc / len(X)); D = np.eye(3)
    if np.linalg.det(U @ Vt) < 0: D[2, 2] = -1
    R = U @ D @ Vt; s = np.trace(np.diag(S) @ D) / (Xc**2).sum(1).mean()
    return s, R, my - s*R @ mx
ZC = 0.95   # build.py ZC: model numbers below are pre-shift
MODEL = {k: (v[0], v[1], v[2] + ZC) for k, v in MODEL.items()}
X = np.array([F[k] for k in FIT]); Y = np.array([MODEL[k] for k in FIT])
s, R, t = umeyama(X, Y)
res = {}
for k in MODEL:
    p = s*R @ F[k] + t; d = p - np.array(MODEL[k]); res[k] = [round(float(v), 2) for v in d]
    print(f"{k:14s} {'fit ' if k in FIT else 'chk '} sfm->car {np.round(p,2)}  minus model {np.round(d,2)}")
print("scale m/unit", s)
json.dump({"s": s, "R": R.tolist(), "t": t.tolist(), "residual_m": res,
           "note": "p_car = s * R @ p_sfm + t ; camera: loc_car = s*R@loc + t, rot_car = R @ rot_sfm"},
          open(H/"sfm/align.json", "w"), indent=1)
# camera keys
def eul2m(r):
    rx, ry, rz = [math.radians(a) for a in r]
    Rx = np.array([[1,0,0],[0,math.cos(rx),-math.sin(rx)],[0,math.sin(rx),math.cos(rx)]])
    Ry = np.array([[math.cos(ry),0,math.sin(ry)],[0,1,0],[-math.sin(ry),0,math.cos(ry)]])
    Rz = np.array([[math.cos(rz),-math.sin(rz),0],[math.sin(rz),math.cos(rz),0],[0,0,1]])
    return Rz @ Ry @ Rx
def m2eul(M):
    ry = math.asin(-max(-1, min(1, M[2, 0])))
    rx = math.atan2(M[2, 1], M[2, 2]); rz = math.atan2(M[1, 0], M[0, 0])
    return [math.degrees(rx), math.degrees(ry), math.degrees(rz)]
keys = json.load(open(ROOT/"docs/research/r01_exp/sfm/1595/relative_keys_0.json"))
out = []
for k in keys:
    loc = s*R @ np.array(k["loc"]) + t
    Mc = R @ eul2m(k["rot"])
    assert np.allclose(eul2m(m2eul(Mc)), Mc, atol=1e-6)
    out.append({"f": k["f"], "loc": [round(float(v), 4) for v in loc], "rot": [round(v, 4) for v in m2eul(Mc)],
                "lens": k["lens"], "interp": "LINEAR"})
json.dump(out, open(H/"sfm/hull_keys_car.json", "w"), indent=1)
for k in out:
    if k["f"] in (1699, 1731):
        Mc = eul2m(k["rot"]); look = np.array(k["loc"]) - 60*Mc[:, 2]
        print("cam", k["f"], "loc", k["loc"], "look(60m)", np.round(look, 2))
