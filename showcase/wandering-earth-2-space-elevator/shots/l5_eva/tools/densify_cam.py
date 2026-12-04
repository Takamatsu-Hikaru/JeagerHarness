"""Recover unsampled L5 camera poses from bracketed SfM keys and checked LK tracks.

Run with .venv/Scripts/python -B shots/l5_eva/tools/densify_cam.py. Both outputs
stay in the shot. Diagnostics evaluate on a deterministic held-out subset of
correspondences, filtered only by triangulation accuracy in the known views.
"""
from functools import lru_cache
import json

import cv2
import numpy as np

from solve_space import BLENDER_TO_CV, Camera, SHOT, rotation


SOURCE = Camera(dense=False)
FRAME_START, FRAME_END = 2310, 2474
FLOW = dict(winSize=(21, 21), maxLevel=4,
            criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 40, .01))


@lru_cache(maxsize=20)
def gray(f):
    return cv2.imread(str(SHOT / "ref" / f"{f}.jpg"), cv2.IMREAD_GRAYSCALE)


def tracks(source, lo, hi):
    mask = np.zeros((564, 1280), np.uint8)
    mask[3:502, 12:1268] = 255
    # The opening has player controls and a bright screen-stationary cursor.
    if source < 2325:
        mask[:59, 470:805] = 0
        mask[177:284, 1010:1130] = 0
    points = cv2.goodFeaturesToTrack(gray(source), 1800, .001, 5, mask=mask)
    if points is None:
        return {}, {}
    points = points.reshape(-1, 2)
    coords = {source: points}
    alive = {source: np.ones(len(points), bool)}
    for end, step in [(lo, -1), (hi, 1)]:
        for f in range(source+step, end+step, step):
            old = coords[f-step]
            nxt, a, _ = cv2.calcOpticalFlowPyrLK(gray(f-step), gray(f), old, None, **FLOW)
            back, b, _ = cv2.calcOpticalFlowPyrLK(gray(f), gray(f-step), nxt, None, **FLOW)
            ok = (a.ravel()>0) & (b.ravel()>0) & (np.linalg.norm(back-old, axis=1) < .55)
            ok &= (nxt[:, 0]>8) & (nxt[:, 0]<1272) & (nxt[:, 1]>1) & (nxt[:, 1]<502)
            alive[f] = ok & alive[f-step]
            coords[f] = nxt
    return coords, alive


def observations(f, views, coords, alive):
    index = np.flatnonzero(np.logical_and.reduce([alive[k] for k in [f, *views]]))
    if len(index)<8:
        return None
    rows = []
    for k in views:
        P = SOURCE.projection_matrix(k)
        uv = coords[k][index].T
        rows.extend([uv[i, :, None]*P[2]-P[i] for i in [0, 1]])
    sol = np.linalg.svd(np.stack(rows, axis=1), full_matrices=False)[2][:, -1]
    xyz = sol[:, :3]/sol[:, 3:4]
    valid = np.ones(len(xyz), bool)
    for k in views:
        xyd = SOURCE.project(k, xyz)
        valid &= (xyd[:, 2]>.5) & (np.linalg.norm(xyd[:, :2]-coords[k][index], axis=1)<1.25)
    return xyz[valid], coords[f][index[valid]].astype(float)


def extrapolate(f):
    c, q = SOURCE.pose(2316)
    c2, q2 = SOURCE.pose(2318)
    dt = (f-2316)/2
    delta = cv2.Rodrigues(q.T @ q2)[0]
    return c + dt*(c2-c), q @ cv2.Rodrigues(dt*delta)[0]


def guess(f):
    return SOURCE.pose(f) if f >= SOURCE.frames[0] else extrapolate(f)


def from_pose(f, C, Q):
    m = Q @ BLENDER_TO_CV
    rot = np.rad2deg([np.arctan2(m[2, 1],m[2, 2]), np.arcsin(-np.clip(m[2, 0],-1,1)),
                      np.arctan2(m[1, 0],m[0, 0])])
    return dict(f=f, loc=C.tolist(), rot=rot.tolist(), lens=SOURCE.keys[2316]["lens"], interp="LINEAR")


def solve(f, views, tr, alive):
    obs = observations(f, views, tr, alive)
    if obs is None or len(obs[0])<12:
        return None
    xyz, uv = obs
    test = np.arange(len(xyz))%5==0
    train = ~test
    C, Q = guess(f)
    rg = cv2.Rodrigues(Q.T)[0]
    tg = (-Q.T@C).reshape(3,1)
    ok, rv, tv, inlier = cv2.solvePnPRansac(xyz[train], uv[train], SOURCE.K, None,
                   rvec=rg.copy(), tvec=tg.copy(), useExtrinsicGuess=True, iterationsCount=250,
                   reprojectionError=1.6, flags=cv2.SOLVEPNP_ITERATIVE)
    if not ok or inlier is None or len(inlier) < 8:
        return None
    inlier = np.flatnonzero(train)[inlier.ravel()]
    rv, tv = cv2.solvePnPRefineLM(xyz[inlier], uv[inlier], SOURCE.K, None, rv, tv)
    def errors(r,t,ids):
        projected = cv2.projectPoints(xyz[ids], r, t, SOURCE.K, None)[0].reshape(-1,2)
        return np.linalg.norm(projected-uv[ids], axis=1)
    err = errors(rv, tv, test)
    new_q = cv2.Rodrigues(rv)[0].T
    diag = dict(f=f, method="PnP", views=list(map(int,views)), inliers=len(inlier),
                held_out=int(test.sum()), held_out_median=float(np.median(err)),
                held_out_p90=float(np.percentile(err,90)),
                initial_held_out_median=float(np.median(errors(rg,tg,test))))
    return from_pose(f, -new_q@tv.ravel(), new_q), diag


def rotation_from_flow(f, next_key):
    """The opening's rail tracks don't overlap the cargo solve. Register the adjacent plate by rays."""
    a = next_key["f"]
    xy, alive = tracks(f, min(f,a), max(f,a))
    source, dest = xy[f][alive[a]], xy[a][alive[a]]
    test = np.arange(len(source)) % 5 == 0
    _, mask = cv2.estimateAffinePartial2D(source[~test], dest[~test], method=cv2.RANSAC,
                                          ransacReprojThreshold=2.0)
    ids = np.flatnonzero(~test)[mask.ravel().astype(bool)]
    def rays(points):
        ray = np.column_stack([(points-[640,282])/SOURCE.focal, np.ones(len(points))])
        return ray/np.linalg.norm(ray,axis=1)[:,None]
    first, last = rays(source), rays(dest)
    u,_,vt = np.linalg.svd(last[ids].T @ first[ids])
    D = u @ np.diag([1.,1.,np.linalg.det(u@vt)]) @ vt
    Q = rotation(next_key) @ BLENDER_TO_CV @ D
    rotated = first[test] @ D.T
    err = np.linalg.norm(rotated[:,:2]/rotated[:,2:3]*SOURCE.focal + [640,282]-dest[test],axis=1)
    return (from_pose(f,np.array(next_key["loc"]),Q),
            dict(f=f,method="rotation-only LK",views=[a],inliers=len(ids),held_out=int(test.sum()),
                 held_out_median=float(np.median(err)),held_out_p90=float(np.percentile(err,90))))


def main():
    cv2.setNumThreads(4)
    cv2.setRNGSeed(2105)
    dense, diagnostics = [], []
    for f in range(FRAME_START, FRAME_END+1):
        if f in SOURCE.keys:
            dense.append(SOURCE.keys[f])
            continue
        base = max(f-1, int(SOURCE.frames[0]))
        views = [int(k) for k in SOURCE.frames if base-4 <= k <= base+6]
        # 2354->2356 crosses a model discontinuity, then four successive solved
        # poses share a centre. Track back from the first useful baseline on
        # the relevant side of the discontinuity in each case.
        if f == 2355:
            base, views = 2354, [2348,2350,2352,2354]
        elif f in (2357,2359,2361):
            base, views = 2362, [2362,2364,2366,2368]
        coords, alive = tracks(base, min(f,min(views)), max(f,max(views)))
        result = None
        if coords:
            bracketing = sorted(views, key=lambda k: abs(f-k))
            for window in (views, sorted(bracketing[:3]), sorted(bracketing[:2])):
                result = solve(f, window, coords, alive)
                if result:
                    break
        if result:
            key, record = result
        else:
            key = from_pose(f,*guess(f))
            record = dict(f=f,method="extrapolation" if f<2316 else "interpolation")
        dense.append(key)
        diagnostics.append(record)
    keys = {k["f"]: k for k in dense}
    diag = {r["f"]: r for r in diagnostics}
    for f in range(2313,2309,-1):
        keys[f], diag[f] = rotation_from_flow(f, keys[f+1])
    dense = [keys[f] for f in sorted(keys)]
    diagnostics = [diag[f] for f in sorted(diag)]
    (SHOT / "cam_dense.json").write_text(json.dumps(dense, indent=1), encoding="utf-8")
    (SHOT / "tools" / "camera_diagnostics.json").write_text(json.dumps(diagnostics,indent=1),encoding="utf-8")
    values = [r for r in diagnostics if r["method"]=="PnP"]
    print(f"{len(dense)} keys; {len(values)} additional PnP poses; fallback frames "
          f"{[r['f'] for r in diagnostics if r['method']!='PnP']}")
    print("held-out medians, initial/final", [np.median([r[k] for r in values])
          for k in ('initial_held_out_median','held_out_median')])
    print("largest residuals", sorted([(r["held_out_median"],r["f"]) for r in values],reverse=True)[:5])


if __name__=="__main__":
    main()
