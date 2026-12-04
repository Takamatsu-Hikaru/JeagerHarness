"""numpy camera helpers for l7_dock_a7 (SfM model 0 frame, Z up).
Uses cam_dense.json (one key per frame) when present, else sfm/keys_0.json (every 2nd frame, linear)."""
import json
import math
from pathlib import Path

import numpy as np

SHOT = Path(__file__).resolve().parents[1]
ROOT = SHOT.parents[1]
_DENSE = SHOT / "cam_dense.json"
_KEYS = SHOT / "sfm" / "keys_0.json"
CX, CY = 640.0, 282.0


def load_keys(dense=True):
    p = _DENSE if (dense and _DENSE.exists()) else _KEYS
    return {k["f"]: k for k in json.load(open(p))}


KEYS = load_keys()
LENS = next(iter(KEYS.values()))["lens"]
FPX = LENS * 1280 / 36.0
K = np.array([[FPX, 0, CX], [0, FPX, CY], [0, 0, 1.0]])


def eul2m(r):
    rx, ry, rz = [math.radians(a) for a in r]
    Rx = np.array([[1, 0, 0], [0, math.cos(rx), -math.sin(rx)], [0, math.sin(rx), math.cos(rx)]])
    Ry = np.array([[math.cos(ry), 0, math.sin(ry)], [0, 1, 0], [-math.sin(ry), 0, math.cos(ry)]])
    Rz = np.array([[math.cos(rz), -math.sin(rz), 0], [math.sin(rz), math.cos(rz), 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


def m2eul(M):
    ry = math.asin(-max(-1, min(1, M[2, 0])))
    rx = math.atan2(M[2, 1], M[2, 2])
    rz = math.atan2(M[1, 0], M[0, 0])
    return [math.degrees(rx), math.degrees(ry), math.degrees(rz)]


def key_to_Rt(k):
    M = eul2m(k["rot"]) @ np.diag([1, -1, -1])     # cv cam -> world
    R = M.T
    C = np.array(k["loc"], float)
    return R, -R @ C


def Rt_to_key(f, R, t):
    C = -R.T @ t
    M = R.T @ np.diag([1, -1, -1])
    return {"f": int(f), "loc": [round(float(v), 5) for v in C], "rot": [round(v, 5) for v in m2eul(M)],
            "lens": LENS, "interp": "LINEAR"}


def cam(f, keys=None):
    keys = keys or KEYS
    if f in keys:
        return key_to_Rt(keys[f])
    fs = sorted(keys)
    if f < fs[0]:
        return key_to_Rt(keys[fs[0]])
    if f > fs[-1]:
        return key_to_Rt(keys[fs[-1]])
    k0 = max(x for x in fs if x < f)
    k1 = min(x for x in fs if x > f)
    return interp(keys[k0], keys[k1], (f - k0) / (k1 - k0))


def interp(ka, kb, w):
    """quaternion slerp-ish (nlerp) + linear loc, like Blender quaternion LINEAR keys."""
    from scipy.spatial.transform import Rotation as Ro, Slerp
    Ra, ta = key_to_Rt(ka)
    Rb, tb = key_to_Rt(kb)
    Ca, Cb = -Ra.T @ ta, -Rb.T @ tb
    s = Slerp([0, 1], Ro.from_matrix([Ra, Rb]))
    R = s([w]).as_matrix()[0]
    C = (1 - w) * Ca + w * Cb
    return R, -R @ C


def P(f, keys=None):
    R, t = cam(f, keys)
    return K @ np.hstack([R, t[:, None]])


def project(f, X, keys=None):
    X = np.atleast_2d(np.asarray(X, float))
    R, t = cam(f, keys)
    Xc = X @ R.T + t
    uv = Xc[:, :2] / Xc[:, 2:3] * FPX + [CX, CY]
    return uv, Xc[:, 2]


def tri(obs, keys=None):
    """obs: {frame: (u, v)} -> 3D point (DLT) and per-view reprojection error."""
    A = []
    for f, (u, v) in obs.items():
        p = P(f, keys)
        A.append(u * p[2] - p[0])
        A.append(v * p[2] - p[1])
    _, _, Vt = np.linalg.svd(np.array(A))
    X = Vt[-1][:3] / Vt[-1][3]
    err = {f: float(np.linalg.norm(project(f, X, keys)[0][0] - np.array(uv))) for f, uv in obs.items()}
    return X, err


def ray(f, u, v, keys=None):
    R, t = cam(f, keys)
    C = -R.T @ t
    d = R.T @ np.array([(u - CX) / FPX, (v - CY) / FPX, 1.0])
    return C, d / np.linalg.norm(d)


def points():
    p = SHOT / "sfm" / "points_0.ply"
    with open(p, "rb") as s:
        while s.readline().strip() != b"end_header":
            pass
        a = np.fromfile(s, dtype=[("xyz", "<f4", (3,)), ("rgb", "u1", (3,))])
    return a["xyz"].astype(float), a["rgb"]


def img(f, gray=False):
    import cv2
    return cv2.imread(str(SHOT / "ref" / f"{f:04d}.jpg"), cv2.IMREAD_GRAYSCALE if gray else cv2.IMREAD_COLOR)
