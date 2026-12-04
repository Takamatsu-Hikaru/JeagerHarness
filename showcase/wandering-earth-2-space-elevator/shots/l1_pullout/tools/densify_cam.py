"""Per-frame camera for l1_pullout (1595-1757) from the hull SfM model.

The SfM model (assets/car/sfm/hull_sfm.npz) has cameras at every 4th frame only. For every frame in
between, the 2D observations of the two neighbouring key frames are tracked into the frame with
pyramidal LK optical flow (forward-backward checked) and the camera is re-solved by PnP (RANSAC,
then LM refine) against the model's 3D landmarks with the model's fixed intrinsics. Key frames keep
their SfM camera. Everything is converted to car coordinates with assets/car/sfm/align.json.

run: .venv/Scripts/python shots/l1_pullout/tools/densify_cam.py
out: shots/l1_pullout/cam_dense.json  (sr.cam.set_keys format, LINEAR, one key per frame)
"""
import json
import math
from pathlib import Path

import cv2
import numpy as np

SHOT = Path(__file__).resolve().parents[1]
ROOT = SHOT.parents[1]
D = np.load(ROOT / "assets/car/sfm/hull_sfm.npz")
AL = json.load(open(ROOT / "assets/car/sfm/align.json"))
S_AL, R_AL, T_AL = AL["s"], np.array(AL["R"]), np.array(AL["t"])
XYZ, OBS, KF = D["xyz"], D["obs"], [int(f) for f in D["frames"]]
f_px, cx, cy = D["params"][0]
K = np.array([[f_px, 0, cx], [0, f_px, cy], [0, 0, 1.0]])
LENS = f_px * 36.0 / 1280.0
SUB_Y = 488          # subtitle band starts here (ignore tracks below)


def img(f):
    im = cv2.imread(str(SHOT / "ref" / f"{f:04d}.jpg"), cv2.IMREAD_GRAYSCALE)
    return im


def m2eul(M):
    ry = math.asin(-max(-1, min(1, M[2, 0])))
    rx = math.atan2(M[2, 1], M[2, 2])
    rz = math.atan2(M[1, 0], M[0, 0])
    return [math.degrees(rx), math.degrees(ry), math.degrees(rz)]


def to_car(Rw2c, t):
    """COLMAP world->cam (x right, y down, z fwd) in SfM units -> Blender key in car frame."""
    C = -Rw2c.T @ t
    loc = S_AL * R_AL @ C + T_AL
    Mc = R_AL @ Rw2c.T @ np.diag([1, -1, -1])
    return [float(v) for v in loc], m2eul(Mc)


def reproj(Rw2c, t, ids, uv):
    X = XYZ[ids] @ Rw2c.T + t
    p = X[:, :2] / X[:, 2:3] * f_px + [cx, cy]
    return np.linalg.norm(p - uv, axis=1)


def track(f_src, f_dst):
    o = OBS[OBS[:, 0] == f_src]
    ids, p0 = o[:, 1].astype(int), o[:, 2:4].astype(np.float32)
    a, b = img(f_src), img(f_dst)
    lk = dict(winSize=(21, 21), maxLevel=4, criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 40, 0.01))
    p1, st, _ = cv2.calcOpticalFlowPyrLK(a, b, p0.reshape(-1, 1, 2), None, **lk)
    pb, st2, _ = cv2.calcOpticalFlowPyrLK(b, a, p1, None, **lk)
    p1, pb = p1.reshape(-1, 2), pb.reshape(-1, 2)
    fb = np.linalg.norm(pb - p0, axis=1)
    ok = (st.ravel() == 1) & (st2.ravel() == 1) & (fb < 0.6) & (p1[:, 1] < SUB_Y) & (p0[:, 1] < SUB_Y)
    ok &= (p1[:, 0] > 2) & (p1[:, 0] < 1278) & (p1[:, 1] > 2)
    return ids[ok], p1[ok]


def main():
    cams = {}
    for i, f in enumerate(KF):
        cams[f] = (D["R"][i], D["t"][i])
    report = []
    for i in range(len(KF) - 1):
        k0, k1 = KF[i], KF[i + 1]
        for f in range(k0 + 1, k1):
            i0, u0 = track(k0, f)
            i1, u1 = track(k1, f)
            ids = np.concatenate([i0, i1])
            uv = np.concatenate([u0, u1])
            # initial guess: interpolate neighbours
            w = (f - k0) / (k1 - k0)
            r0, _ = cv2.Rodrigues(cams[k0][0])
            r1, _ = cv2.Rodrigues(cams[k1][0])
            C0 = -cams[k0][0].T @ cams[k0][1]
            C1 = -cams[k1][0].T @ cams[k1][1]
            rg = (1 - w) * r0 + w * r1
            Rg, _ = cv2.Rodrigues(rg)
            tg = -Rg @ ((1 - w) * C0 + w * C1)
            ok, rv, tv, inl = cv2.solvePnPRansac(XYZ[ids], uv, K, None, rvec=rg.copy(), tvec=tg.reshape(3, 1).copy(),
                                                 useExtrinsicGuess=True, reprojectionError=2.0, iterationsCount=300,
                                                 flags=cv2.SOLVEPNP_ITERATIVE)
            if not ok or inl is None or len(inl) < 12:
                print(f"{f}: PnP failed ({0 if inl is None else len(inl)} inliers) -> interpolated")
                cams[f] = (Rg, tg)
                report.append((f, 0, -1, -1))
                continue
            inl = inl.ravel()
            rv, tv = cv2.solvePnPRefineLM(XYZ[ids[inl]], uv[inl], K, None, rv, tv)
            R, _ = cv2.Rodrigues(rv)
            t = tv.ravel()
            e = reproj(R, t, ids[inl], uv[inl])
            eg = reproj(Rg, tg, ids[inl], uv[inl])
            cams[f] = (R, t)
            report.append((f, len(inl), float(np.mean(e)), float(np.median(eg))))
    keys = []
    for f in sorted(cams):
        loc, rot = to_car(*cams[f])
        keys.append({"f": f, "loc": [round(v, 5) for v in loc], "rot": [round(v, 5) for v in rot],
                     "lens": LENS, "interp": "LINEAR"})
    # sanity: key frames must equal hull_keys_car.json
    ref = {k["f"]: k for k in json.load(open(ROOT / "assets/car/sfm/hull_keys_car.json"))}
    dmax = max(max(abs(a - b) for a, b in zip(k["loc"] + k["rot"], ref[k["f"]]["loc"] + ref[k["f"]]["rot"]))
               for k in keys if k["f"] in ref)
    print(f"key-frame check vs hull_keys_car.json: max |diff| = {dmax:.4f} (m / deg)")
    json.dump(keys, open(SHOT / "cam_dense.json", "w"), indent=0)
    print("frame inliers mean_err_px  linear_interp_median_err_px")
    for r in report:
        print(f"{r[0]} {r[1]:4d} {r[2]:5.2f} {r[3]:6.2f}")
    good = [r for r in report if r[1] > 0]
    print(f"{len(good)}/{len(report)} in-between frames solved; worst mean err {max(r[2] for r in good):.2f} px; "
          f"linear interp median err: mean {np.mean([r[3] for r in good]):.2f}, max {max(r[3] for r in good):.2f} px")


if __name__ == "__main__":
    main()
