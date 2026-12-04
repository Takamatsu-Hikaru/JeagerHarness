"""Register the existing SEV asset to the shot's native SfM coordinates.

Follow visible hardware through the film, then fit one stationary affine placement
to the observations through all twenty original calibrated cameras. Per-part shifts
keep the four sleeves and the roof consistent with this wide-angle view.
"""
import json
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

SHOT = Path(__file__).resolve().parents[1]
FRAME = 271
ZC = .95
# Asset-space metres (before the car builder's centring shift), pixel at 271.
FEATURES = {
    "upper_ueg": ((14.8, 15.04, 9), (454, 437)),
    "upper_02": ((-15, 15.01, 9.05), (671, 451)),
    "pod_A_02": ((36.8, 17.2, 7.3), (295, 456)),
    "pod_B_02": ((-36.8, 17.2, 7.3), (835, 487)),
    "emblem": ((0, 15.27, 1), (557, 514)),
    "left_plate": ((13.6, 15.2, 1.3), (457, 503)),
    "right_plate": ((-13.6, 15.2, 1.3), (655, 517)),
    "pad_fl": ((11.4, 12.8, 13), (484, 390)),
    "pad_fr": ((-11.4, 12.8, 13), (669, 398)),
    "pad_bl": ((11.4, -12.8, 13), (551, 348)),
    "pad_br": ((-11.4, -12.8, 13), (706, 353)),
    "sleeve_lf": ((27.2, 10.8, 19.6), (378, 364)),
    "sleeve_lb": ((27.2, -10.8, 19.6), (469, 324)),
    "sleeve_rf": ((-27.2, 10.8, 19.6), (783, 381)),
}


def main():
    keys = json.loads((SHOT / "sfm/keys_0.json").read_text())
    frames = [k["f"] for k in keys]
    images = {f: cv2.imread(str(SHOT / f"ref/{f:04}.jpg"), 0) for f in range(255, 294)}
    names = list(FEATURES)
    xy = np.float32([FEATURES[n][1] for n in names]).reshape(-1, 1, 2)
    tracks = {FRAME: xy}
    for direction in (-1, 1):
        for f in range(FRAME + direction, 254 if direction < 0 else 294, direction):
            pts, valid, _ = cv2.calcOpticalFlowPyrLK(
                images[f-direction], images[f], tracks[f-direction], None, winSize=(23, 23),
                maxLevel=3, criteria=(cv2.TERM_CRITERIA_COUNT | cv2.TERM_CRITERIA_EPS, 30, .01))
            if not valid.all():
                raise ValueError(f"Lost a car feature at {f}")
            tracks[f] = pts
    measured = np.stack([tracks[f][:, 0] for f in frames])
    asset = np.array([FEATURES[n][0] for n in names]) + [0, 0, ZC]
    asset = np.c_[asset, np.ones(len(asset))]
    world_to_view = Rotation.from_euler("xyz", [k["rot"] for k in keys], degrees=True).as_matrix()
    centres = np.array([k["loc"] for k in keys])
    focal = keys[0]["lens"] * 1280 / 36

    def errors(flat):
        world = asset @ flat.reshape(3, 4).T
        view = (world[None] - centres[:, None]) @ world_to_view
        return (view[:, :, :2] / -view[:, :, 2:] * [focal, -focal] + [640, 282] - measured)

    initial = np.array([[-.7, -.22, 0, 3], [.2, -.8, 0, 9], [0, 0, .7, -13]])
    result = least_squares(lambda x: errors(x).ravel(), initial.ravel(), loss="soft_l1", f_scale=4)
    err = np.linalg.norm(errors(result.x), axis=2)
    matrix = np.vstack([result.x.reshape(3, 4), [0, 0, 0, 1]])
    for n, e in zip(names, err.T):
        print(n, round(e.mean(), 1), round(e.max(), 1))
    print("car placement", matrix.round(3))
    (SHOT / "car_registration.json").write_text(json.dumps({"matrix": matrix.tolist(),
        "frames": frames, "mean_px": float(err.mean()), "max_px": float(err.max())}, indent=2))


if __name__ == "__main__":
    main()
