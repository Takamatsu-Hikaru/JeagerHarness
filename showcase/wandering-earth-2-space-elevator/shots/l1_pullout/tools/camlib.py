"""numpy camera helpers for l1_pullout: project / triangulate with cam_dense.json (car frame)."""
import json
import math
from pathlib import Path

import numpy as np

SHOT = Path(__file__).resolve().parents[1]
KEYS = {k["f"]: k for k in json.load(open(SHOT / "cam_dense.json"))}
FPX = 60.02389429005602 * 1280 / 36.0
CX, CY = 640.0, 282.0


def eul2m(r):
    rx, ry, rz = [math.radians(a) for a in r]
    Rx = np.array([[1, 0, 0], [0, math.cos(rx), -math.sin(rx)], [0, math.sin(rx), math.cos(rx)]])
    Ry = np.array([[math.cos(ry), 0, math.sin(ry)], [0, 1, 0], [-math.sin(ry), 0, math.cos(ry)]])
    Rz = np.array([[math.cos(rz), -math.sin(rz), 0], [math.sin(rz), math.cos(rz), 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


def cam(f):
    k = KEYS[f]
    M = eul2m(k["rot"]) @ np.diag([1, -1, -1])     # cam(cv) -> world
    R = M.T
    C = np.array(k["loc"])
    return R, -R @ C, C


def P(f):
    R, t, _ = cam(f)
    K = np.array([[FPX, 0, CX], [0, FPX, CY], [0, 0, 1]])
    return K @ np.hstack([R, t[:, None]])


def project(f, X):
    x = P(f) @ np.append(np.asarray(X, float), 1)
    return x[:2] / x[2], x[2]


def tri(obs):
    """obs: {frame: (u, v)} -> 3D point (DLT) and per-view reprojection error."""
    A = []
    for f, (u, v) in obs.items():
        p = P(f)
        A.append(u * p[2] - p[0])
        A.append(v * p[2] - p[1])
    _, _, Vt = np.linalg.svd(np.array(A))
    X = Vt[-1][:3] / Vt[-1][3]
    err = {f: float(np.linalg.norm(project(f, X)[0] - np.array(uv))) for f, uv in obs.items()}
    return X, err


def ray(f, u, v):
    R, t, C = cam(f)
    d = R.T @ np.array([(u - CX) / FPX, (v - CY) / FPX, 1.0])
    return C, d / np.linalg.norm(d)


def on_plane_y(f, u, v, y):
    C, d = ray(f, u, v)
    s = (y - C[1]) / d[1]
    return C + s * d
