"""Fit each view relative to 0587, using correlation tracks only on rigid metal.

Run with .venv/Scripts/python shots/x05_ignition/solve_camera.py.
One fifth of the reference corners are held out of every pose estimate.
"""
import json
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import least_squares


HERE = Path(__file__).resolve().parent
FIRST, LAST = 587, 659
FOCAL = 1280 * 28 / 36
CENTER = np.array([640., 282.])
K = np.array([[FOCAL, 0., 640.], [0., FOCAL, 282.], [0., 0., 1.]])
PATCH, SEARCH = 13, 31


def reference(frame):
    return cv2.imread(str(HERE / "ref" / f"{frame:04d}.jpg"), cv2.IMREAD_GRAYSCALE)


def select_corners(first):
    mask = np.zeros_like(first)
    # Hull above the smoke, pod's two outer rails, and right clamp.
    outlines = [
        [(20, 0), (430, 0), (314, 113), (280, 185), (145, 209), (24, 183)],
        [(292, 271), (395, 140), (560, 0), (610, 0), (460, 135), (342, 267)],
        [(716, 0), (880, 0), (885, 65), (764, 164), (730, 157), (820, 65)],
        [(1118, 177), (1130, 90), (1160, 80), (1166, 0), (1205, 0),
         (1194, 97), (1224, 85), (1252, 55), (1252, 119), (1169, 218)],
    ]
    for polygon in outlines:
        cv2.fillPoly(mask, [np.array(polygon, np.int32)], 255)
    margin = PATCH + SEARCH
    mask[:PATCH+1] = 0
    mask[:, :margin+1] = 0
    mask[:, -margin:] = 0
    corners = cv2.goodFeaturesToTrack(first, 420, .0025, 8, mask=mask)
    return np.round(corners[:, 0]).astype(int)


def subpixel_peak(scores, x, y):
    def offset(left, center, right):
        curvature = left - 2 * center + right
        return np.clip(.5 * (left - right) / curvature, -.5, .5) if curvature < -1.e-6 else 0.
    return (offset(*scores[y, x-1:x+2]), offset(*scores[y-1:y+2, x]))


def correspondences(first, target, coords):
    found, accepted = [], []
    height, width = first.shape
    for i, (x, y) in enumerate(coords):
        template = first[y-PATCH:y+PATCH+1, x-PATCH:x+PATCH+1]
        x0, y0 = max(0, x-PATCH-SEARCH), max(0, y-PATCH-SEARCH)
        search = target[y0:min(height, y+PATCH+SEARCH+1),
                        x0:min(width, x+PATCH+SEARCH+1)]
        scores = cv2.matchTemplate(search, template, cv2.TM_CCOEFF_NORMED)
        _, best, _, (u, v) = cv2.minMaxLoc(scores)
        if best < .76 or min(u, v) < 1 or u+1 >= scores.shape[1] or v+1 >= scores.shape[0]:
            continue
        du, dv = subpixel_peak(scores, u, v)
        found.append((x0+u+du+PATCH, y0+v+dv+PATCH))
        accepted.append(i)
    return np.asarray(accepted), np.asarray(found)


def project(pixels, rot):
    rays = np.column_stack(((pixels - CENTER) / FOCAL, np.ones(len(pixels))))
    turned = rays @ rot.T
    return turned[:, :2] / turned[:, 2:] * FOCAL + CENTER


def fit(source, target, train):
    def residual(angles, used):
        return (project(source[used], cv2.Rodrigues(angles)[0]) - target[used]).ravel()
    result = least_squares(residual, np.zeros(3), args=(train,), loss="soft_l1", f_scale=.45)
    err = np.linalg.norm(residual(result.x, np.ones(len(train), bool)).reshape(-1, 2), axis=1)
    inliers = train & (err < 1.8)
    result = least_squares(residual, result.x, args=(inliers,), loss="huber", f_scale=.45)
    return cv2.Rodrigues(result.x)[0], int(inliers.sum())


def main():
    first = reference(FIRST)
    coords = select_corners(first)
    rotations, counts, test_errors = [np.eye(3).tolist()], [], []
    center_tracks = [CENTER.copy()]
    for frame in range(FIRST+1, LAST+1):
        ids, dest = correspondences(first, reference(frame), coords)
        src = coords[ids]
        train = ids % 5 != 0
        rot, count = fit(src, dest, train)
        err = np.linalg.norm(project(src[~train], rot) - dest[~train], axis=1)
        test_errors.extend(err)
        counts.append(count)
        center_tracks.append(project(CENTER.reshape(1,2), rot)[0])
        rotations.append(rot.round(10).tolist())
    track = {"first": FIRST, "last": LAST, "focal_px": FOCAL, "view_rotations": rotations}
    (HERE / "camera_track.json").write_text(json.dumps(track, separators=(",", ":"))+"\n")
    tracks = np.array(center_tracks)
    speed = np.linalg.norm(np.diff(tracks, axis=0), axis=1)
    print(f"Direct pose inliers min/median/max: {min(counts)}/{np.median(counts):.0f}/{max(counts)}")
    print(f"Held out {len(test_errors)} high-correlation matches: median/P90/P95 = "
          f"{np.percentile(test_errors, [50,90,95]).round(2)} px")
    print(f"Centre step RMS early/late 24 frames: "
          f"{np.sqrt(np.mean(speed[:24]**2)):.2f}/{np.sqrt(np.mean(speed[-24:]**2)):.2f} px")
    print(f"Centre peak displacement {np.linalg.norm(tracks-CENTER, axis=1).max():.2f} px")
    print("Final centre displacement", (tracks[-1]-CENTER).round(2))


if __name__ == "__main__":
    main()
