"""Fill the gaps in the ground solve using reciprocal landmark tracks in the reference."""
import json
from pathlib import Path
import sys

if sys.path and Path(sys.path[0]).resolve() == Path(__file__).resolve().parent:
    sys.path.pop(0)  # The historical Blender diagnostic bisect.py shadows stdlib bisect here.
import cv2
import numpy as np
from scipy.spatial.transform import Rotation

SHOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SHOT.parents[1]))
from tools.sfm_scaffold import _read_points

keys = json.loads((SHOT / "sfm/keys_0.json").read_text())
xyz = _read_points(SHOT / "sfm/points_0.ply")["xyz"].astype(float)
focal = keys[0]["lens"] * 1280 / 36
K = np.array([[focal, 0, 640], [0, focal, 282], [0, 0, 1.]])
flip = np.diag([1., -1., -1.])


def reference(f):
    return cv2.imread(str(SHOT / "ref" / f"{f:04}.jpg"), 0)


def extrinsic(key):
    r = flip @ Rotation.from_euler("xyz", key["rot"], degrees=True).as_matrix().T
    return r, -r @ np.array(key["loc"])


def projection(key):
    r, t = extrinsic(key)
    cam = xyz @ r.T + t
    with np.errstate(divide="ignore", invalid="ignore"):
        pix = (cam @ K.T)[:, :2] / cam[:, 2:]
    return pix, cam[:, 2] > 0


def flow(a, b, x, guess):
    pred, status, err = cv2.calcOpticalFlowPyrLK(
        a, b, x.astype("float32"), guess.astype("float32"),
        winSize=(19, 19), maxLevel=3, flags=cv2.OPTFLOW_USE_INITIAL_FLOW,
        criteria=(cv2.TERM_CRITERIA_COUNT | cv2.TERM_CRITERIA_EPS, 30, .015))
    return pred, status.ravel().astype(bool) & (err.ravel() < 22)


def densify(a, b, f):
    pa, oka = projection(a)
    pb, okb = projection(b)
    good = oka & okb
    for p in (pa, pb):
        good &= ((p > [12, 12]) & (p < [1268, 512])).all(1)
    ids = np.where(good)[0]
    x, y = pa[ids], pb[ids]
    ia, ib, im = reference(a["f"]), reference(b["f"]), reference(f)
    # Reject occluded PLY points by testing the full flow to the known other camera.
    yy, ok1 = flow(ia, ib, x, y)
    xx, ok2 = flow(ib, ia, y, x)
    guess = (x + y) / 2
    m0, ok3 = flow(ia, im, x, guess)
    m1, ok4 = flow(ib, im, y, guess)
    good = (ok1 & ok2 & ok3 & ok4 & (np.linalg.norm(xx-x, axis=1) < 1.3)
            & (np.linalg.norm(yy-y, axis=1) < 1.3)
            & (np.linalg.norm(m0-m1, axis=1) < 1.1))
    pts, obs = xyz[ids[good]], (m0[good] + m1[good]) / 2
    key = dict(a, f=f, loc=np.mean([a["loc"],b["loc"]], axis=0).tolist(),
               rot=np.mean([a["rot"],b["rot"]], axis=0).tolist())
    r, t = extrinsic(key)
    rv = cv2.Rodrigues(r)[0]
    if len(pts) < 8:
        return key, (f, len(pts), 0, None, None)
    _, rv, tv, inliers = cv2.solvePnPRansac(pts, obs, K, None, rv, t.copy().reshape(3,1),
            useExtrinsicGuess=True, reprojectionError=1.7, iterationsCount=160)
    if inliers is None or len(inliers) < 8:
        return key, (f, len(pts), 0, None, None)
    use = inliers.ravel()
    rv, tv = cv2.solvePnPRefineLM(pts[use], obs[use], K, None, rv, tv)
    result = cv2.projectPoints(pts[use], rv, tv, K, None)[0].reshape(-1,2)
    initial = cv2.projectPoints(pts[use], cv2.Rodrigues(r)[0], t, K, None)[0].reshape(-1,2)
    err = np.linalg.norm(result-obs[use], axis=1)
    old = np.linalg.norm(initial-obs[use], axis=1)
    rot = cv2.Rodrigues(rv)[0]
    key["loc"] = (-rot.T @ tv.ravel()).tolist()
    key["rot"] = Rotation.from_matrix(rot.T @ flip).as_euler("xyz",degrees=True).tolist()
    return key, (f, len(pts), len(use), round(float(np.median(old)),3), round(float(np.median(err)),3))


if __name__ == "__main__":
    cv2.setNumThreads(2)
    cv2.setRNGSeed(7)
    out, stats = list(keys), []
    for a, b in zip(keys, keys[1:]):
        for f in range(a["f"] + 1, b["f"]):
            key, row = densify(a, b, f)
            out.append(key)
            stats.append(row)
    (SHOT / "cam_dense.json").write_text(json.dumps(sorted(out,key=lambda k:k["f"]), indent=1))
    stats = {"columns":["frame","tracks","pnp_inliers","interpolated_median_px","refined_median_px"],"rows":stats}
    (SHOT / "cam_dense_stats.json").write_text(json.dumps(stats, indent=1))
    print(stats["rows"])
