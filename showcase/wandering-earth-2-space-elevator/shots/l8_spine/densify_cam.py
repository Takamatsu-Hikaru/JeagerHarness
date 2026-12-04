"""Densify the supplied spine scaffold with local triangulation, LK and PnP.

Run with the project Python. The last 13 frames use tracks triangulated from
preceding SfM cameras. Failed tracks never propagate an estimated 3D depth.
"""
from functools import lru_cache
import json
from pathlib import Path

import cv2 as cv
import numpy as np
from scipy.spatial.transform import Rotation

SHOT = Path(__file__).resolve().parent
SPARSE = {row["f"]: row for row in json.loads((SHOT / "sfm/keys_0.json").read_text())}
LENS = next(iter(SPARSE.values()))["lens"]
FOCAL = LENS * 1280 / 36.
K = np.array([[FOCAL, 0, 640], [0, FOCAL, 282], [0, 0, 1.]])
FLIP = np.diag([1., -1., -1.])
LK = dict(winSize=(23, 23), maxLevel=4, criteria=(cv.TERM_CRITERIA_COUNT | cv.TERM_CRITERIA_EPS, 32, .015))


@lru_cache(maxsize=28)
def gray(frame):
    frame = cv.imread(str(SHOT / f"ref/{frame}.jpg"), cv.IMREAD_GRAYSCALE)
    return cv.LUT(frame, np.round(255 * (np.arange(256) / 255.) ** .65).astype("uint8"))


def extrinsic(key):
    r = FLIP @ Rotation.from_euler("xyz", key["rot"], degrees=True).as_matrix().T
    return np.column_stack([r, -r @ key["loc"]])


def key_from(frame, e):
    r, t = e[:, :3], e[:, 3]
    return dict(f=frame, loc=(-r.T @ t).tolist(), rot=Rotation.from_matrix(r.T @ FLIP).as_euler(
        "xyz", degrees=True).tolist(), lens=LENS, interp="LINEAR")


def interpolate(frame, a, b):
    w = (frame - a["f"]) / (b["f"] - a["f"])
    loc = (1 - w) * np.asarray(a["loc"]) + w * np.asarray(b["loc"])
    rotations = Rotation.from_euler("xyz", [a["rot"], b["rot"]], degrees=True)
    # Relative angular velocity also gives a smooth extrapolation into the tail.
    rot = rotations[0] * Rotation.from_rotvec((rotations[0].inv() * rotations[1]).as_rotvec() * w)
    return extrinsic(dict(loc=loc, rot=rot.as_euler("xyz", degrees=True)))


def valid_xy(p):
    return (p[:, 0] > 6) & (p[:, 0] < 1274) & (p[:, 1] > 6) & (p[:, 1] < 515)


def track(seed, first, last):
    mask = np.zeros((564, 1280), np.uint8)
    mask[6:515, 6:1274] = 255
    mask[446:, 350:950] = 0
    points = cv.goodFeaturesToTrack(gray(seed), 1600, .0015, 5, mask=mask).reshape(-1, 2)
    tracks = {seed: points}
    alive = {seed: np.ones(len(points), bool)}
    for sign, stop in ((-1, first), (1, last)):
        for f in range(seed + sign, stop + sign, sign):
            old = tracks[f-sign]
            new, st, _ = cv.calcOpticalFlowPyrLK(gray(f-sign), gray(f), old, None, **LK)
            back, stb, _ = cv.calcOpticalFlowPyrLK(gray(f), gray(f-sign), new, None, **LK)
            tracks[f] = new
            alive[f] = (alive[f-sign] & st.ravel().astype(bool) & stb.ravel().astype(bool) &
                        (np.linalg.norm(back - old, axis=1) < .85) & valid_xy(new))
    return tracks, alive


def project(e, points):
    p = points @ e[:, :3].T + e[:, 3]
    return p[:, :2] / p[:, 2:] * FOCAL + [640, 282], p[:, 2]


def triangulate(tracks, alive, views, target, keys=SPARSE):
    use = alive[target].copy()
    for f in views:
        use &= alive[f]
    if np.count_nonzero(use) < 10:
        return np.empty((0, 3)), np.empty((0, 2))
    errors, equations = [], []
    for f in views:
        p = K @ extrinsic(keys[f])
        uv = tracks[f][use]
        equations.extend([uv[:, :1] * p[2] - p[0], uv[:, 1:] * p[2] - p[1]])
    _, _, v = np.linalg.svd(np.stack(equations, axis=1), full_matrices=False)
    points = v[:, -1, :3] / v[:, -1, 3:]
    for f in views:
        xy, z = project(extrinsic(keys[f]), points)
        errors.append(np.where(z > 1, np.linalg.norm(xy - tracks[f][use], axis=1), np.inf))
    keep = np.max(errors, axis=0) < 1.6
    return points[keep], tracks[target][use][keep].astype(float)


def fit(frame, xyz, xy, guess):
    # Reserve independent landmarks across the image for each frame's check.
    test = np.arange(len(xy)) % 5 == 1
    rv = cv.Rodrigues(guess[:, :3])[0]
    ok, rv, tv, ids = cv.solvePnPRansac(xyz[~test], xy[~test], K, None, rv, guess[:, 3].copy(),
        useExtrinsicGuess=True, reprojectionError=2., iterationsCount=350, flags=cv.SOLVEPNP_ITERATIVE)
    if not ok or len(ids) < 10:
        raise RuntimeError(f"{frame} has insufficient PnP support")
    ids = ids.ravel()
    rv, tv = cv.solvePnPRefineLM(xyz[~test][ids], xy[~test][ids], K, None, rv, tv)
    e = np.column_stack([cv.Rodrigues(rv)[0], tv])
    err = np.linalg.norm(project(e, xyz[test])[0] - xy[test], axis=1)
    base = np.linalg.norm(project(guess, xyz[test])[0] - xy[test], axis=1)
    metrics = dict(frame=frame, fit_inliers=len(ids), test_count=len(err), test_med=float(np.median(err)),
                   test_p90=float(np.percentile(err, 90)), guess_med=float(np.median(base)))
    return key_from(frame, e), metrics


def main():
    cv.setNumThreads(3)
    keys = SPARSE.copy()
    stats = []
    for f in range(2806, 2971, 2):
        left, right = f - 1, f + 1
        views = [k for k in SPARSE if abs(k-f) <= 3]
        obs, good = track(left, min(views), max(views))
        xyz, xy = triangulate(obs, good, views, f)
        if len(xy) < 45:
            xyz, xy = triangulate(obs, good, [left, right], f)
        keys[f], row = fit(f, xyz, xy, interpolate(f, keys[left], keys[right]))
        stats.append(row)
    for f in range(2972, 2985):
        # New close machinery rapidly occludes older observations. Register it
        # from already solved views as it enters, retaining long tracks where
        # available. Each seed corner contributes at most one 3D correspondence.
        obs, good = track(f - 1, f - 10, f)
        parts = []
        used = set()
        for back in (10, 8, 6, 4, 3, 2):
            views = sorted({f - back, f - (back + 1) // 2, f - 1})
            cloud, pixels = triangulate(obs, good, views, f, keys)
            fresh = []
            for i, px in enumerate(pixels):
                tag = tuple(px)
                if tag not in used:
                    fresh.append(i)
                    used.add(tag)
            if fresh:
                parts.append((cloud[fresh], pixels[fresh]))
        xyz, xy = map(np.concatenate, zip(*parts))
        keys[f], row = fit(f, xyz, xy, interpolate(f, keys[f-2], keys[f-1]))
        stats.append(row)
    (SHOT / "cam_dense.json").write_text(json.dumps([keys[f] for f in sorted(keys)], indent=1))
    (SHOT / "sfm/dense_camera_errors.json").write_text(json.dumps(stats, indent=1))
    for rows in [stats[:83], stats[83:]]:
        print(len(rows), "min inliers", min(r["fit_inliers"] for r in rows), "median test",
              np.median([r["test_med"] for r in rows]), "worst test", max(r["test_med"] for r in rows))


if __name__ == "__main__":
    main()
