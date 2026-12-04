"""Build shots/l4_car01/cameras.json: camera path in car-local metres.

2200-2309: SfM model 0 keys converted through the car pose fit (align/fit_plane.json).
2130-2199: hand-authored descent (car-local), ending on the 2200 SfM key.
Run with the project venv:  .venv/Scripts/python shots/l4_car01/make_cameras.py
"""
import json, math
import numpy as np
from scipy.spatial.transform import Rotation as Rot

HERE = "shots/l4_car01"
fit = json.load(open(HERE + "/align/fit_plane.json"))
S, Rfit, Tfit = fit["scale"], np.array(fit["R"]), np.array(fit["t"])
Rback = Rfit.T

def euler_xyz(M):
    return Rot.from_matrix(M).as_euler("xyz", degrees=True).tolist()

def m0_key_to_car(k):
    loc = Rback @ (np.array(k["loc"]) - Tfit) / S
    Rc = Rot.from_euler("xyz", k["rot"], degrees=True).as_matrix()
    return {"f": k["f"], "loc": loc.tolist(), "rot": euler_xyz(Rback @ Rc),
            "lens": k.get("lens", 52.45), "interp": "LINEAR"}

def look_key(f, loc, target, lens=52.45, dx=0.0, dy=0.0):
    """Aim at `target` but push it to screen offset (dx,dy) fractions of W/H (y down)."""
    loc = np.array(loc, float); target = np.array(target, float)
    fwd = target - loc; fwd /= np.linalg.norm(fwd)
    up = np.array([0.0, 0.0, 1.0])
    if abs(fwd @ up) > 0.985:
        up = np.array([0.0, 1.0, 0.0])
    right = np.cross(fwd, up); right /= np.linalg.norm(right)
    upv = np.cross(right, fwd)
    hfov = np.arctan(18.0 / lens); vfov = np.arctan(18.0 * 564.0 / 1280.0 / lens)
    aim = fwd - right * (dx * np.tan(hfov)) + upv * (dy * np.tan(vfov))
    aim /= np.linalg.norm(aim)
    right = np.cross(aim, up); right /= np.linalg.norm(right)
    upv = np.cross(right, aim)
    M = np.column_stack([right, upv, -aim])
    return {"f": f, "loc": loc.tolist(), "rot": euler_xyz(M), "lens": lens, "interp": "LINEAR"}

m0 = [m0_key_to_car(k) for k in json.load(open(HERE + "/sfm/keys_0.json"))
      if 2200 <= k["f"] <= 2309]

# hand path: high above, descending, swinging to the 2200 pose; targets offset from the car centre
# (loc, look) in car-local metres.  The car is 86 m long, roof +21, belly -18.
# (frame, loc, look target, screen dx, screen dy) - dx/dy place the car in the frame
hand = [
    (2130, (210, -470, 620), (0, 0, 0), -0.30, 0.36),
    (2140, (205, -480, 560), (0, 0, 0), -0.27, 0.30),
    (2150, (198, -495, 480), (0, 0, 0), -0.22, 0.22),
    (2160, (190, -510, 400), (0, 0, 0), -0.14, 0.06),
    (2170, (175, -520, 320), (0, 0, 0), -0.08, 0.02),
    (2178, (155, -540, 260), (0, 0, 0), -0.05, -0.02),
    (2184, (130, -560, 200), (0, 0, 0), -0.03, -0.06),
    (2188, (110, -520, 150), (0, 0, 0), 0.00, -0.02),
    (2191, (95, -510, 105), (0, 0, 0), 0.04, 0.00),
    (2194, (82, -500, 88), (0, 0, 0), 0.06, 0.00),
    (2196, (76, -480, 84), (0, 0, 0), 0.06, 0.00),
    (2198, (64, -450, 82), (0, 0, 0), 0.06, 0.00),
    (2199, (55, -420, 80), (0, 0, 0), 0.05, 0.02),
]
hand_keys = [look_key(f, loc, tgt, dx=dx, dy=dy) for f, loc, tgt, dx, dy in hand]
keys = hand_keys + m0
# remove duplicate frames if any
seen = {}
for k in keys:
    seen[k["f"]] = k
keys = [seen[f] for f in sorted(seen)]
json.dump(keys, open(HERE + "/cameras.json", "w"), indent=1)
print("wrote", len(keys), "keys", keys[0]["f"], "..", keys[-1]["f"])
for k in keys[:16]:
    print(k["f"], [round(v, 1) for v in k["loc"]])
