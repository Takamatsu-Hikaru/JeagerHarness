import numpy as np, json
from pathlib import Path
H = Path(__file__).resolve().parents[1]
F = {k: np.array(v) for k, v in json.load(open(H/"sfm/features.json")).items()}
ex = F["door_px_port"] - F["door_nx_port"]; D = np.linalg.norm(ex); ex /= D
up = (F["upper_UEG"] + F["upper_02"]) / 2 - (F["bracket_px"] + F["bracket_nx"]) / 2
ez = up - ex * up.dot(ex); ez /= np.linalg.norm(ez)
ey = np.cross(ez, ex)
o = (F["door_px_port"] + F["door_nx_port"]) / 2
s = 18.4 / D
print("D units", D, "scale m/unit", s)
for k, v in F.items():
    w = v - o; print(f"{k:14s} X {s*w.dot(ex):7.2f}  Y {s*w.dot(ey):7.2f}  Z(rel port) {s*w.dot(ez):7.2f}")
