"""Triangulate hand-picked features with the solved SfM cameras (hull segment)."""
import numpy as np, json
from pathlib import Path
H = Path(__file__).resolve().parents[1]
d = np.load(H/"sfm/hull_sfm.npz")
fr = list(d["frames"])
def P(f):
    k = fr.index(f); R, t, p = d["R"][k], d["t"][k], d["params"][k]
    K = np.array([[p[0], 0, p[1]], [0, p[0], p[2]], [0, 0, 1]])
    return K @ np.hstack([R, t[:, None]])
FEAT = {  # name: {frame: (u,v)}
 "door_px_port": {1699: (594, 224), 1731: (515, 152.5), 1755: (506, 123.6)},
 "door_nx_port": {1699: (981, 226), 1731: (754, 154), 1755: (676, 120)},
 "emblem":       {1699: (787.5, 326), 1731: (633.5, 213), 1755: (592.7, 161)},
 "centre_port":  {1699: (787.5, 221), 1731: (634, 150.6)},
 "sev_plate_tl": {1699: (449, 299), 1731: (420, 196), 1755: (438, 153.6)},
 "sev_plate_br": {1699: (555, 352.5), 1731: (495, 235), 1755: (492.7, 190)},
 "ueg_plate_tl": {1699: (1012.5, 296), 1731: (776, 197.5), 1755: (688, 149)},
 "ueg_plate_br": {1699: (1120, 352.5), 1731: (851, 232), 1755: (747, 185.5)},
 "upper_02":     {1699: (1090, 168), 1731: (826, 124)},
 "upper_UEG":    {1699: (478, 162), 1731: (445, 124)},
 "bracket_px":   {1699: (655.6, 371), 1731: (552.5, 241)},
 "bracket_nx":   {1699: (920, 371), 1731: (718, 241)},
 "pod_px_02":    {1731: (152.5, 135), 1755: (252, 114.5)},
 "pod_nx_02":    {1731: (1117, 134), 1755: (935.5, 96)},
 "pod_px_slot":  {1731: (146, 200.6), 1755: (245.5, 156)},
 "win_px_outer": {1699: (642, 227.5), 1731: (543, 155)},
 "win_px_inner": {1699: (726, 227.5), 1731: (596, 155)},
 "lamp_nx": {1699: (1157.5, 227.5), 1731: (870, 157)},
 "pod_nx_slot":  {1731: (1123, 200), 1755: (941, 142)},
}
def tri(obs):
    A = []
    for f, (u, v) in obs.items():
        M = P(f); A += [u*M[2]-M[0], v*M[2]-M[1]]
    X = np.linalg.svd(np.array(A))[2][-1]; X = X[:3]/X[3]
    err = []
    for f, (u, v) in obs.items():
        x = P(f) @ np.append(X, 1); err.append(np.hypot(x[0]/x[2]-u, x[1]/x[2]-v))
    return X, err
out = {}
for n, o in FEAT.items():
    X, e = tri(o); out[n] = X.tolist(); print(f"{n:14s} {np.round(X,4)} reproj px {np.round(e,1)}")
json.dump(out, open(H/"sfm/features.json", "w"), indent=1)
