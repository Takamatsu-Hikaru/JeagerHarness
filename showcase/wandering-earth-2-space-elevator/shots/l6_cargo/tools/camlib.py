"""Solved-camera math outside Blender for l6_cargo (module-local coordinates).

Local frame = sfm/frame.json (X long axis, +X = superstructure end, Y width (+Y = near side seen
2499-2560), Z up, roof top z=0). Units = sfm units (~0.8 m).
project(f, pts_local) -> (N,2) pixels in the 1280x564 reference frame, depth (N,)
triangulate({frame: (px,py)}) -> local xyz (least squares over rays)
"""
import json, math
from pathlib import Path
import numpy as np

ROOT = Path(r"D:\Craft\projects\shot-replica")
SFM = ROOT / "shots" / "l6_cargo" / "sfm"
W, H = 1280, 564
_F = json.loads((SFM / "frame.json").read_text())
O = np.array(_F["origin"])
RF = np.array([_F["x_axis"], _F["y_axis"], _F["z_axis"]])   # rows: local axes in world
KEYS = json.loads((SFM / "keys_0.json").read_text())
LENS = KEYS[0]["lens"]
FPX = LENS / 36.0 * W


def _eul(r):
    rx, ry, rz = [math.radians(v) for v in r]
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


def _q(R):
    t = np.trace(R)
    if t > 0:
        s = math.sqrt(t + 1) * 2
        return np.array([0.25 * s, (R[2, 1] - R[1, 2]) / s, (R[0, 2] - R[2, 0]) / s, (R[1, 0] - R[0, 1]) / s])
    i = int(np.argmax(np.diag(R)))
    if i == 0:
        s = math.sqrt(1 + R[0, 0] - R[1, 1] - R[2, 2]) * 2
        return np.array([(R[2, 1] - R[1, 2]) / s, 0.25 * s, (R[0, 1] + R[1, 0]) / s, (R[0, 2] + R[2, 0]) / s])
    if i == 1:
        s = math.sqrt(1 + R[1, 1] - R[0, 0] - R[2, 2]) * 2
        return np.array([(R[0, 2] - R[2, 0]) / s, (R[0, 1] + R[1, 0]) / s, 0.25 * s, (R[1, 2] + R[2, 1]) / s])
    s = math.sqrt(1 + R[2, 2] - R[0, 0] - R[1, 1]) * 2
    return np.array([(R[1, 0] - R[0, 1]) / s, (R[0, 2] + R[2, 0]) / s, (R[1, 2] + R[2, 1]) / s, 0.25 * s])


def _qR(q):
    w, x, y, z = q / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


_KF = [k["f"] for k in KEYS]


def cam_world(f):
    """(loc_world, R_world) of the camera at frame f (linear loc, nlerp rotation like Blender LINEAR quats)."""
    f = float(f)
    if f <= _KF[0]:
        k = KEYS[0]; return np.array(k["loc"]), _eul(k["rot"])
    if f >= _KF[-1]:
        k = KEYS[-1]; return np.array(k["loc"]), _eul(k["rot"])
    i = max(j for j, kf in enumerate(_KF) if kf <= f)
    a, b = KEYS[i], KEYS[min(i + 1, len(KEYS) - 1)]
    t = 0.0 if b["f"] == a["f"] else (f - a["f"]) / (b["f"] - a["f"])
    la, lb = np.array(a["loc"]), np.array(b["loc"])
    qa, qb = _q(_eul(a["rot"])), _q(_eul(b["rot"]))
    if np.dot(qa, qb) < 0:
        qb = -qb
    return la + (lb - la) * t, _qR(qa + (qb - qa) * t)


def cam_local(f):
    loc, R = cam_world(f)
    return RF @ (loc - O), RF @ R


def project(f, pts):
    pts = np.atleast_2d(np.asarray(pts, float))
    cl, Rl = cam_local(f)
    pc = (pts - cl) @ Rl          # camera coords (x right, y up, -z forward)
    d = -pc[:, 2]
    with np.errstate(divide="ignore", invalid="ignore"):
        u = W / 2 + FPX * pc[:, 0] / d
        v = H / 2 - FPX * pc[:, 1] / d
    return np.c_[u, v], d


def ray(f, px):
    cl, Rl = cam_local(f)
    dc = np.array([(px[0] - W / 2) / FPX, -(px[1] - H / 2) / FPX, -1.0])
    dl = Rl @ dc
    return cl, dl / np.linalg.norm(dl)


def unproject(f, px, depth):
    cl, Rl = cam_local(f)
    dc = np.array([(px[0] - W / 2) / FPX * depth, -(px[1] - H / 2) / FPX * depth, -depth])
    return cl + Rl @ dc


def triangulate(obs):
    """obs: {frame: (px,py)} -> (xyz_local, rms_px)"""
    A = np.zeros((3, 3)); b = np.zeros(3)
    for f, px in obs.items():
        c, d = ray(int(f), px)
        M = np.eye(3) - np.outer(d, d)
        A += M; b += M @ c
    X = np.linalg.solve(A, b)
    err = [np.linalg.norm(project(int(f), X)[0][0] - np.array(px)) for f, px in obs.items()]
    return X, float(np.sqrt(np.mean(np.square(err))))


def points_local():
    import sys
    sys.path.insert(0, str(ROOT))
    from tools.sfm_scaffold import _read_points
    p = _read_points(SFM / "points_0.ply")
    return (p["xyz"] - O) @ RF.T, p["rgb"]


def hit_plane(f, px, axis, value):
    """ray through px at frame f intersected with the plane local[axis] = value"""
    c, d = ray(f, px)
    t = (value - c[axis]) / d[axis]
    return c + d * t
