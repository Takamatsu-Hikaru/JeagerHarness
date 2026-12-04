"""Per-frame camera for l7_dock_a7 (2610-2804) from the SfM keys (every 2nd frame, 2614-2804).

For every non-key frame f: Shi-Tomasi corners are detected at a neighbouring key frame and tracked
frame by frame with pyramidal LK (forward-backward checked) across a window of keys around f. Each
track is triangulated from the key frames it reaches (known SfM cameras, reprojection <= 1.2 px in
every key view) and the camera at f is solved by PnP (RANSAC + LM) against those points with the
SfM intrinsics. Key frames keep their SfM camera. 2610-2613 (before the first key) are solved the same
way from points triangulated over keys 2614-2622.
Also reports, for the in-between frames, the median pixel error of the plain linear interpolation.

run: .venv/Scripts/python shots/l7_dock_a7/tools/densify_cam.py
out: shots/l7_dock_a7/cam_dense.json (sr.cam.set_keys format, LINEAR, one key per frame)
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import camlib as cl  # noqa: E402

SKEYS = cl.load_keys(dense=False)
KF = sorted(SKEYS)
SUB_Y = 470
_cache = {}


def gray(f):
    if f not in _cache:
        _cache[f] = cl.img(f, gray=True)
    return _cache[f]


LK = dict(winSize=(21, 21), maxLevel=4, criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 40, 0.01))


def lk_step(a, b, p):
    p1, st, _ = cv2.calcOpticalFlowPyrLK(gray(a), gray(b), p.reshape(-1, 1, 2), None, **LK)
    pb, st2, _ = cv2.calcOpticalFlowPyrLK(gray(b), gray(a), p1, None, **LK)
    p1, pb = p1.reshape(-1, 2), pb.reshape(-1, 2)
    ok = (st.ravel() == 1) & (st2.ravel() == 1) & (np.linalg.norm(pb - p.reshape(-1, 2), axis=1) < 0.5)
    ok &= (p1[:, 0] > 4) & (p1[:, 0] < 1276) & (p1[:, 1] > 2) & (p1[:, 1] < SUB_Y)
    return p1, ok


def tracks(f0, frames):
    """detect at f0, track to every frame in `frames` (chained frame by frame) -> {f: (N,2)}, alive mask."""
    m = np.zeros((564, 1280), np.uint8)
    m[4:SUB_Y, 6:1274] = 255
    p0 = cv2.goodFeaturesToTrack(gray(f0), 4000, 0.004, 6, mask=m).reshape(-1, 2).astype(np.float32)
    out = {f0: p0}
    alive = {f0: np.ones(len(p0), bool)}
    for direction in (1, -1):
        cur, ok = p0.copy(), np.ones(len(p0), bool)
        f = f0
        targets = [x for x in frames if (x - f0) * direction > 0]
        if not targets:
            continue
        end = max(targets) if direction > 0 else min(targets)
        while f != end:
            nf = f + direction
            nxt, o = lk_step(f, nf, cur)
            ok = ok & o
            cur = nxt
            f = nf
            out[f] = cur.copy()
            alive[f] = ok.copy()
    return out, alive


def solve(f, tr, al, kviews):
    """triangulate from key views kviews, PnP at f."""
    ok = al[f].copy()
    for k in kviews:
        ok &= al[k]
    idx = np.where(ok)[0]
    if len(idx) < 20:
        return None
    Ps = {k: cl.P(k, SKEYS) for k in kviews}
    X = []
    good = []
    for i in idx:
        A = []
        for k in kviews:
            u, v = tr[k][i]
            A += [u * Ps[k][2] - Ps[k][0], v * Ps[k][2] - Ps[k][1]]
        _, _, Vt = np.linalg.svd(np.array(A))
        Xh = Vt[-1]
        if abs(Xh[3]) < 1e-12:
            continue
        x = Xh[:3] / Xh[3]
        e = []
        bad = False
        for k in kviews:
            uv, z = cl.project(k, x, SKEYS)
            if z[0] <= 0.5:
                bad = True
                break
            e.append(np.linalg.norm(uv[0] - tr[k][i]))
        if bad or max(e) > 1.2:
            continue
        X.append(x)
        good.append(i)
    if len(good) < 15:
        return None
    X = np.array(X)
    uv = np.array([tr[f][i] for i in good], np.float64)
    Rg, tg = cl.cam(f, SKEYS)
    rg, _ = cv2.Rodrigues(Rg)
    okp, rv, tv, inl = cv2.solvePnPRansac(X, uv, cl.K, None, rvec=rg.copy(), tvec=tg.reshape(3, 1).copy(),
                                          useExtrinsicGuess=True, reprojectionError=1.5, iterationsCount=300,
                                          flags=cv2.SOLVEPNP_ITERATIVE)
    if not okp or inl is None or len(inl) < 12:
        return None
    inl = inl.ravel()
    rv, tv = cv2.solvePnPRefineLM(X[inl], uv[inl], cl.K, None, rv, tv)
    R, _ = cv2.Rodrigues(rv)
    t = tv.ravel()

    def err(R_, t_):
        Xc = X[inl] @ R_.T + t_
        p = Xc[:, :2] / Xc[:, 2:3] * cl.FPX + [cl.CX, cl.CY]
        return np.linalg.norm(p - uv[inl], axis=1)
    return R, t, len(inl), float(np.mean(err(R, t))), float(np.median(err(Rg, tg)))


def main():
    cams = {f: cl.key_to_Rt(SKEYS[f]) for f in KF}
    rep = []
    # in-between frames
    for i in range(len(KF) - 1):
        k0, k1 = KF[i], KF[i + 1]
        for f in range(k0 + 1, k1):
            kv = [k for k in KF if k0 - 4 <= k <= k1 + 4]
            tr, al = tracks(k0, list(range(min(kv), max(kv) + 1)))
            r = solve(f, tr, al, kv)
            if r is None:
                kv = [k0, k1]
                r = solve(f, tr, al, kv)
            if r is None:
                print(f"{f}: PnP failed -> interpolated")
                cams[f] = cl.cam(f, SKEYS)
                rep.append((f, 0, -1, -1))
                continue
            R, t, n, e, eg = r
            cams[f] = (R, t)
            rep.append((f, n, e, eg))
    # head 2610-2613: tracks die fast in the motion blur; use the shortest key window that solves,
    # else extrapolate at constant velocity from the next two frames
    for f in (2613, 2612, 2611, 2610):
        tr, al = tracks(2614, list(range(f, 2619)))
        r = None
        for kv in ([2614, 2616, 2618], [2614, 2616]):
            r = solve(f, tr, al, kv)
            if r is not None and r[2] >= 15:
                break
            r = None
        if r is None:
            (R1, t1), (R2, t2) = cams[f + 1], cams[f + 2]
            C1, C2 = -R1.T @ t1, -R2.T @ t2
            R = (R1 @ R2.T) @ R1
            C = 2 * C1 - C2
            cams[f] = (R, -R @ C)
            print(f"{f}: head PnP failed -> constant-velocity extrapolation")
            rep.append((f, 0, -1, -1))
            continue
        R, t, n, e, eg = r
        cams[f] = (R, t)
        rep.append((f, n, e, eg))
    keys = [cl.Rt_to_key(f, *cams[f]) for f in sorted(cams)]
    json.dump(keys, open(cl.SHOT / "cam_dense.json", "w"), indent=0)
    print("frame inliers mean_err_px  linear_interp_median_err_px")
    for r in sorted(rep):
        print(f"{r[0]} {r[1]:4d} {r[2]:5.2f} {r[3]:6.2f}")
    good = [r for r in rep if r[1] > 0]
    print(f"{len(good)}/{len(rep)} frames solved; worst mean err {max(r[2] for r in good):.2f} px; "
          f"interp/hold median err: mean {np.mean([r[3] for r in good]):.2f}, max {max(r[3] for r in good):.2f} px")


if __name__ == "__main__":
    main()
