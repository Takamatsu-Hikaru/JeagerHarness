"""Interactive/assisted 2D line tracing: densify+snap, livewire, and fit_clean.

CLI::

    python -m mechharness.vision trace snap <photo> <rough.json> <out.json>
    python -m mechharness.vision trace livewire <photo> <anchors.json> <out.json>

Outputs use the unified ``mechharness.vision.lines`` JSON format.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.interpolate import splev, splprep
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra

from . import lines as lines_mod


def _to_rgb_float(image: str | Path | Image.Image | np.ndarray) -> np.ndarray:
    if isinstance(image, (str, Path)):
        arr = np.asarray(Image.open(image).convert("RGB"), dtype=np.float64)
    elif isinstance(image, Image.Image):
        arr = np.asarray(image.convert("RGB"), dtype=np.float64)
    else:
        arr = np.asarray(image, dtype=np.float64)
        if arr.ndim == 2:
            arr = np.repeat(arr[..., None], 3, axis=2)
        elif arr.shape[2] == 4:
            arr = arr[..., :3]
    return arr


def densify(pts: np.ndarray | Sequence[Sequence[float]], step: float = 4.0) -> np.ndarray:
    """Subdivide polyline segments so consecutive points are at most ``step`` px apart."""
    arr = np.asarray(pts, dtype=np.float64)
    if arr.ndim != 2 or arr.shape[1] != 2 or len(arr) < 2:
        raise ValueError("pts must have shape (N, 2) with N >= 2")
    step = max(float(step), 0.25)
    out = [arr[0]]
    for a, b in zip(arr[:-1], arr[1:]):
        dist = float(np.linalg.norm(b - a))
        n = max(1, int(np.ceil(dist / step)))
        for k in range(1, n + 1):
            out.append(a + (b - a) * (k / n))
    return np.asarray(out, dtype=np.float64)


def normals(pts: np.ndarray) -> np.ndarray:
    """Unit normal vectors along a 2D polyline."""
    arr = np.asarray(pts, dtype=np.float64)
    t = np.gradient(arr, axis=0)
    norms = np.linalg.norm(t, axis=1, keepdims=True)
    t = np.divide(t, norms, out=np.zeros_like(t), where=norms > 1e-9)
    return np.stack([-t[:, 1], t[:, 0]], axis=1)


def gradient(rgb: np.ndarray, sigma: float = 1.0) -> np.ndarray:
    """Colour gradient magnitude after Gaussian smoothing."""
    arr = _to_rgb_float(rgb)
    g = [ndimage.gaussian_filter(arr[..., c], sigma) for c in range(3)]
    return np.sqrt(sum(ndimage.sobel(c, axis=1) ** 2 + ndimage.sobel(c, axis=0) ** 2 for c in g))


def snap(
    rgb: str | Path | Image.Image | np.ndarray,
    pts: np.ndarray | Sequence[Sequence[float]],
    *,
    search: float = 5.0,
    smooth: float = 1.5,
    step: float | None = None,
    sigma: float = 1.0,
    min_gradient: float = 15.0,
) -> np.ndarray:
    """Snap polyline points along their normals to the strongest local edge within ``+-search`` px.

    If ``step`` is given, the input polyline is densified first. Offsets are smoothed
    along the curve with a 1D Gaussian filter. Points whose search window contains no
    edge above ``min_gradient`` stay at offset 0.
    """
    arr = _to_rgb_float(rgb)
    P = densify(pts, step=step) if step is not None else np.asarray(pts, dtype=np.float64).copy()
    if len(P) < 2:
        return P
    mag = gradient(arr, sigma=sigma)
    nrm = normals(P)
    offs = np.arange(-float(search), float(search) + 1e-9, 0.25)
    best = np.zeros(len(P), dtype=np.float64)
    h, w = mag.shape
    for i, (p, n) in enumerate(zip(P, nrm)):
        q = p[None, :] + offs[:, None] * n[None, :]
        qy = np.clip(q[:, 1], 0.0, h - 1.0)
        qx = np.clip(q[:, 0], 0.0, w - 1.0)
        raw = ndimage.map_coordinates(mag, [qy, qx], order=1, mode="nearest")
        if float(raw.max()) < min_gradient:
            best[i] = 0.0
            continue
        # Mild Gaussian prior preferring smaller displacements on tied peaks
        weighted = raw * np.exp(-0.5 * (offs / max(float(search) * 1.5, 1.0)) ** 2)
        k = int(np.argmax(weighted))
        # Parabolic sub-pixel refinement when interior peak
        if 0 < k < len(offs) - 1:
            y0, y1, y2 = weighted[k - 1], weighted[k], weighted[k + 1]
            denom = 2.0 * (y0 - 2.0 * y1 + y2)
            delta = (y0 - y2) / denom if abs(denom) > 1e-12 else 0.0
            delta = float(np.clip(delta, -0.5, 0.5))
            best[i] = float(np.clip(offs[k] + delta * 0.25, -search, search))
        else:
            best[i] = float(offs[k])
    if smooth > 0 and len(best) >= 3:
        best = ndimage.gaussian_filter1d(best, smooth, mode="nearest")
    return P + best[:, None] * nrm


def livewire_segment(G: np.ndarray, a: Sequence[float], b: Sequence[float], margin: int = 12) -> np.ndarray:
    """Minimum-cost 8-connected path between pixel anchors ``a`` and ``b`` on gradient map ``G``."""
    h_img, w_img = G.shape
    ax, ay = float(a[0]), float(a[1])
    bx, by = float(b[0]), float(b[1])
    x0 = int(max(0, min(ax, bx) - margin))
    x1 = int(min(w_img - 1, max(ax, bx) + margin))
    y0 = int(max(0, min(ay, by) - margin))
    y1 = int(min(h_img - 1, max(ay, by) + margin))
    g = G[y0 : y1 + 1, x0 : x1 + 1]
    h, w = g.shape
    g0 = float(0.25 * np.quantile(g, 0.95) + 1e-6)
    c = 0.02 + np.exp(-g / g0)

    Y, X = np.mgrid[0:h, 0:w]
    rows, cols, wts = [], [], []
    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        ok = (Y + dy < h) & (X + dx >= 0) & (X + dx < w)
        ya, xa = Y[ok], X[ok]
        yb, xb = ya + dy, xa + dx
        rows.append(ya * w + xa)
        cols.append(yb * w + xb)
        wts.append(0.5 * (c[ya, xa] + c[yb, xb]) * float(np.hypot(dx, dy)))
    r = np.concatenate(rows)
    q = np.concatenate(cols)
    wv = np.concatenate(wts)
    M = coo_matrix(
        (np.concatenate([wv, wv]), (np.concatenate([r, q]), np.concatenate([q, r]))),
        shape=(h * w, h * w),
    ).tocsr()

    sx = int(np.clip(round(ax) - x0, 0, w - 1))
    sy = int(np.clip(round(ay) - y0, 0, h - 1))
    tx = int(np.clip(round(bx) - x0, 0, w - 1))
    ty = int(np.clip(round(by) - y0, 0, h - 1))
    s = sy * w + sx
    t = ty * w + tx
    if s == t:
        return np.array([[float(sx + x0), float(sy + y0)]], dtype=np.float64)
    _, pred = dijkstra(M, indices=s, return_predecessors=True)
    path = [t]
    while path[-1] != s and pred[path[-1]] >= 0:
        path.append(int(pred[path[-1]]))
    path.reverse()
    return np.array([[p % w + x0, p // w + y0] for p in path], dtype=np.float64)


def livewire(
    rgb: str | Path | Image.Image | np.ndarray,
    anchors: Sequence[Sequence[float]],
    *,
    closed: bool = False,
    margin: int = 12,
    sigma: float = 1.0,
    smooth: float = 1.5,
) -> np.ndarray:
    """Trace an intelligent-scissors path through consecutive anchor points."""
    pts = [np.asarray(a, dtype=np.float64) for a in anchors]
    if len(pts) < 2:
        raise ValueError("livewire requires at least 2 anchors")
    if closed and np.linalg.norm(pts[0] - pts[-1]) > 0.5:
        pts.append(pts[0].copy())
    G = gradient(_to_rgb_float(rgb), sigma=sigma)
    segments = []
    for a, b in zip(pts[:-1], pts[1:]):
        seg = livewire_segment(G, a, b, margin=margin)
        segments.append(seg if not segments else seg[1:])
    P = np.concatenate(segments, axis=0)
    if smooth > 0 and len(P) > 7:
        S = ndimage.gaussian_filter1d(P, smooth, axis=0, mode="nearest")
        S[0], S[-1] = P[0], P[-1]
        P = S
    return P


def fit_clean(
    snapped: np.ndarray | Sequence[Sequence[float]],
    rough: np.ndarray | Sequence[Sequence[float]] | None = None,
    *,
    closed: bool = False,
    straight: bool | None = None,
    tol: float = 2.5,
    iters: int = 3,
) -> np.ndarray:
    """Clean a traced polyline: straight line segments for polygonal shapes, smooth spline for curves.

    Outlier points further than ``tol`` px from the fitted curve are down-weighted across ``iters`` rounds.
    """
    P = np.asarray(snapped, dtype=np.float64)
    if len(P) < 3:
        return P.copy()
    R = np.asarray(rough, dtype=np.float64) if rough is not None else P.copy()

    # Deduplicate consecutive near-identical points for numerical stability
    diffs = np.linalg.norm(np.diff(P, axis=0), axis=1)
    keep_idx = np.r_[True, diffs > 1e-3]
    P = P[keep_idx]
    if len(P) < 3:
        return P.copy()

    use_straight = (closed and len(R) <= 6) if straight is None else bool(straight)
    if use_straight and len(R) >= 2:
        if closed and np.linalg.norm(R[0] - R[-1]) > 0.5:
            R_poly = np.vstack([R, R[:1]])
        else:
            R_poly = R
        sides = list(zip(R_poly[:-1], R_poly[1:]))
        if not sides:
            return P.copy()

        def side_of(q: np.ndarray) -> int:
            dists = []
            for a, b in sides:
                ab = b - a
                t = float(np.clip(np.dot(q - a, ab) / (np.dot(ab, ab) + 1e-9), 0.0, 1.0))
                dists.append(float(np.linalg.norm(q - (a + t * ab))))
            return int(np.argmin(dists))

        lab = np.array([side_of(q) for q in P])
        fitted: list[tuple[np.ndarray, np.ndarray]] = []
        for k, (a, b) in enumerate(sides):
            Q = P[lab == k]
            if len(Q) < 2:
                Q = np.stack([a, b])
            dirn = b - a
            dn = np.linalg.norm(dirn)
            dirn = dirn / dn if dn > 1e-9 else np.array([1.0, 0.0])
            for _ in range(iters):
                c = Q.mean(axis=0)
                _, _, vt = np.linalg.svd(Q - c)
                dirn = vt[0]
                perp = np.array([-dirn[1], dirn[0]])
                dist = np.abs((Q - c) @ perp)
                keep = dist < max(tol, float(np.median(dist)) * 2.0)
                if keep.sum() >= 2:
                    Q = Q[keep]
            fitted.append((Q.mean(axis=0), dirn))

        if closed:
            corners = []
            for k in range(len(fitted)):
                (c1, d1), (c2, d2) = fitted[k - 1], fitted[k]
                A = np.array([d1, -d2]).T
                try:
                    t = np.linalg.solve(A, c2 - c1)
                    corners.append(c1 + t[0] * d1)
                except np.linalg.LinAlgError:
                    corners.append(R_poly[k])
            corners.append(corners[0])
            return densify(np.asarray(corners, dtype=np.float64), step=4.0)
        # Open piecewise-straight: project endpoints onto fitted lines and intersect interior corners
        pts_out = []
        (c0, d0) = fitted[0]
        pts_out.append(c0 + np.dot(R_poly[0] - c0, d0) * d0)
        for k in range(1, len(fitted)):
            (c1, d1), (c2, d2) = fitted[k - 1], fitted[k]
            A = np.array([d1, -d2]).T
            try:
                t = np.linalg.solve(A, c2 - c1)
                pts_out.append(c1 + t[0] * d1)
            except np.linalg.LinAlgError:
                pts_out.append(R_poly[k])
        (cl, dl) = fitted[-1]
        pts_out.append(cl + np.dot(R_poly[-1] - cl, dl) * dl)
        return densify(np.asarray(pts_out, dtype=np.float64), step=4.0)

    # Smooth spline branch
    Q = P[:-1] if (closed and np.linalg.norm(P[0] - P[-1]) < 2.0) else P
    if closed:
        Q = np.vstack([Q, Q[:1]])
    k_deg = min(3, len(Q) - 1)
    if k_deg < 1 or (closed and len(Q) < 4):
        return P.copy()
    w = np.ones(len(Q), dtype=np.float64)
    tck = None
    for _ in range(max(1, iters)):
        sm = float(len(Q)) * 1.0
        try:
            tck, u = splprep([Q[:, 0], Q[:, 1]], w=w, s=sm, per=1 if closed else 0, k=k_deg)
        except Exception:
            return P.copy()
        F = np.stack(splev(u, tck), axis=1)
        d = np.linalg.norm(Q - F, axis=1)
        med = float(np.median(d))
        w = np.where(d > max(tol, 2.5 * med), 1e-3, 1.0)
    uu = np.linspace(0.0, 1.0, max(20, len(Q)))
    return np.stack(splev(uu, tck), axis=1)


def _load_rough_spec(path: str | Path, default_photo: str) -> dict[str, Any]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    # Allow raw trace/anchor specs that omit 'kind' or use legacy kind names
    if isinstance(raw, dict) and "lines" in raw:
        raw_lines = raw["lines"]
        if isinstance(raw_lines, dict):
            converted = []
            for lid, val in raw_lines.items():
                if isinstance(val, dict):
                    kind = val.get("kind") or "silhouette"
                    if kind in ("open", "closed"):
                        closed = kind == "closed"
                        kind = "silhouette"
                    else:
                        closed = bool(val.get("closed", False))
                    converted.append({"id": str(lid), "kind": kind, "pts": val["pts"], "closed": closed})
                else:
                    converted.append({"id": str(lid), "kind": "silhouette", "pts": val, "closed": False})
            raw = {"photo": raw.get("photo") or raw.get("image") or default_photo, "lines": converted}
        elif isinstance(raw_lines, list):
            converted = []
            for i, val in enumerate(raw_lines):
                item = dict(val)
                item.setdefault("id", f"line_{i}")
                if not item.get("kind") or item.get("kind") in ("open", "closed"):
                    item["closed"] = item.get("closed", item.get("kind") == "closed")
                    item["kind"] = "silhouette"
                converted.append(item)
            raw = dict(raw, photo=raw.get("photo") or raw.get("image") or default_photo, lines=converted)
    return lines_mod.normalize(raw)


def trace_snap_file(
    photo: str | Path,
    rough_json: str | Path,
    out_json: str | Path,
    *,
    search: float = 5.0,
    step: float = 4.0,
    clean: bool = True,
) -> dict[str, Any]:
    """Snap every polyline in ``rough_json`` onto edges in ``photo`` and save a unified line file."""
    rgb = _to_rgb_float(photo)
    doc = _load_rough_spec(rough_json, str(photo))
    out_lines = []
    for item in doc["lines"]:
        if "circle" in item:
            out_lines.append(item)
            continue
        rough_pts = np.asarray(item["pts"], dtype=np.float64)
        closed = bool(item.get("closed", False))
        dense = densify(np.vstack([rough_pts, rough_pts[:1]]) if closed else rough_pts, step=step)
        snapped = snap(rgb, dense, search=search)
        if clean and len(snapped) >= 4:
            snapped = fit_clean(snapped, rough_pts, closed=closed)
        out_lines.append(
            {
                "id": item["id"],
                "kind": item["kind"],
                "pts": np.round(snapped, 2).tolist(),
                "closed": closed,
            }
        )
    result = {"photo": str(photo), "lines": out_lines}
    if "crop" in doc:
        result["crop"] = doc["crop"]
    lines_mod.save(result, out_json)
    return result


def trace_livewire_file(
    photo: str | Path,
    anchors_json: str | Path,
    out_json: str | Path,
    *,
    margin: int = 12,
    clean: bool = True,
) -> dict[str, Any]:
    """Run livewire between anchors in ``anchors_json`` on ``photo`` and save a unified line file."""
    rgb = _to_rgb_float(photo)
    doc = _load_rough_spec(anchors_json, str(photo))
    out_lines = []
    for item in doc["lines"]:
        if "circle" in item:
            out_lines.append(item)
            continue
        anchors = np.asarray(item["pts"], dtype=np.float64)
        closed = bool(item.get("closed", False))
        path = livewire(rgb, anchors, closed=closed, margin=margin)
        if clean and len(path) >= 4:
            path = fit_clean(path, anchors, closed=closed, tol=1.5)
        out_lines.append(
            {
                "id": item["id"],
                "kind": item["kind"],
                "pts": np.round(path, 2).tolist(),
                "closed": closed,
            }
        )
    result = {"photo": str(photo), "lines": out_lines}
    if "crop" in doc:
        result["crop"] = doc["crop"]
    lines_mod.save(result, out_json)
    return result


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mechharness.vision trace", description="2D line snapping and livewire")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_snap = sub.add_parser("snap", help="Densify and snap rough polylines to local image edges")
    p_snap.add_argument("photo")
    p_snap.add_argument("rough_json")
    p_snap.add_argument("out_json")
    p_snap.add_argument("--search", type=float, default=5.0)
    p_snap.add_argument("--step", type=float, default=4.0)
    p_snap.add_argument("--no-clean", action="store_true")

    p_lw = sub.add_parser("livewire", help="Intelligent scissors between hand anchors")
    p_lw.add_argument("photo")
    p_lw.add_argument("anchors_json")
    p_lw.add_argument("out_json")
    p_lw.add_argument("--margin", type=int, default=12)
    p_lw.add_argument("--no-clean", action="store_true")

    args = parser.parse_args(argv)
    if args.cmd == "snap":
        res = trace_snap_file(
            args.photo,
            args.rough_json,
            args.out_json,
            search=args.search,
            step=args.step,
            clean=not args.no_clean,
        )
        print(f"TRACE snap ({len(res['lines'])} lines) -> {args.out_json}")
    elif args.cmd == "livewire":
        res = trace_livewire_file(
            args.photo,
            args.anchors_json,
            args.out_json,
            margin=args.margin,
            clean=not args.no_clean,
        )
        print(f"TRACE livewire ({len(res['lines'])} lines) -> {args.out_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
