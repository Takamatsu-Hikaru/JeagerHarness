"""'One-glance' visual diagnostic signals: squint mass diff, lineart overlay, and named-line check.

All functions return per-region / per-line diagnostic ``findings`` with image locations
and measurements. They intentionally do **not** return pass/fail verdicts: glance signals
exist to locate *where* a render diverges from a reference, never as an acceptance gate.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

from . import lines as lines_mod
from . import trace

ImageInput = str | Path | Image.Image | np.ndarray


def _to_rgb(src: ImageInput) -> np.ndarray:
    if isinstance(src, Image.Image):
        return np.asarray(src.convert("RGB"), dtype=np.float64)
    if isinstance(src, np.ndarray):
        arr = np.asarray(src, dtype=np.float64)
        if arr.ndim == 2:
            arr = np.repeat(arr[..., None], 3, axis=2)
        return arr[..., :3]
    return np.asarray(Image.open(src).convert("RGB"), dtype=np.float64)


def _match_size(ref_rgb: np.ndarray, ren_rgb: np.ndarray) -> np.ndarray:
    if ref_rgb.shape[:2] == ren_rgb.shape[:2]:
        return ren_rgb
    h, w = ref_rgb.shape[:2]
    im = Image.fromarray(np.clip(ren_rgb, 0, 255).astype(np.uint8)).resize((w, h), Image.Resampling.LANCZOS)
    return np.asarray(im, dtype=np.float64)


def luminance(rgb: np.ndarray) -> np.ndarray:
    return 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]


def _rank_equalise(gray: np.ndarray, mask: np.ndarray) -> np.ndarray:
    from scipy.stats import rankdata

    out = np.zeros_like(gray, dtype=np.float64)
    vals = gray[mask]
    if len(vals) == 0:
        return out
    if float(vals.max() - vals.min()) < 1e-9:
        out[mask] = 0.5
        return out
    ranks = rankdata(vals, method="average") - 1.0
    out[mask] = ranks / max(len(vals) - 1, 1)
    return out


def _squint_grid(
    gray: np.ndarray,
    mask: np.ndarray,
    *,
    cell: int = 24,
    levels: int = 5,
    blur: float = 0.8,
) -> tuple[np.ndarray, np.ndarray]:
    eq = _rank_equalise(gray, mask)
    h, w = gray.shape
    gh, gw = max(4, h // max(1, int(cell))), max(4, w // max(1, int(cell)))
    small = (
        np.asarray(Image.fromarray((eq * 255).astype(np.uint8)).resize((gw, gh), Image.Resampling.BILINEAR), dtype=np.float64)
        / 255.0
    )
    sm = (
        np.asarray(
            Image.fromarray(mask.astype(np.uint8) * 255).resize((gw, gh), Image.Resampling.BILINEAR), dtype=np.float64
        )
        > 127.0
    )
    blurred = ndimage.gaussian_filter(small, blur)
    if levels >= 2:
        quant = np.round(np.clip(blurred, 0.0, 1.0) * (levels - 1)) / (levels - 1)
    else:
        quant = blurred
    return quant, sm


def squint_compare(
    ref: ImageInput,
    render: ImageInput,
    *,
    mask: np.ndarray | None = None,
    cell: int = 24,
    levels: int = 5,
    top_k: int = 5,
    out: str | Path | None = None,
) -> dict[str, Any]:
    """Compare blurred + quantised light/dark masses between ``ref`` and ``render``.

    Returns mean absolute mass difference, correlation, and top-k mismatch hotspot findings
    in pixel coordinates. Does not return pass/fail.
    """
    ref_rgb = _to_rgb(ref)
    ren_rgb = _match_size(ref_rgb, _to_rgb(render))
    h, w = ref_rgb.shape[:2]
    m = np.ones((h, w), dtype=bool) if mask is None else np.asarray(mask, dtype=bool)

    sq_ref, sm = _squint_grid(luminance(ref_rgb), m, cell=cell, levels=levels)
    sq_ren, _ = _squint_grid(luminance(ren_rgb), m, cell=cell, levels=levels)
    diff = np.abs(sq_ref - sq_ren)

    valid = sm if sm.any() else np.ones_like(sm, dtype=bool)
    mad = float(diff[valid].mean())
    std_ref = float(sq_ref[valid].std())
    std_ren = float(sq_ren[valid].std())
    if std_ref > 1e-9 and std_ren > 1e-9:
        corr = float(np.corrcoef(sq_ref[valid], sq_ren[valid])[0, 1])
    else:
        corr = 1.0 if mad < 1e-6 else 0.0

    # Locate top mismatch cells in full-image pixel coordinates
    gh, gw = diff.shape
    masked_diff = np.where(valid, diff, -1.0)
    flat_idx = np.argsort(masked_diff.ravel())[::-1]
    findings: list[dict[str, Any]] = []
    for idx in flat_idx[: max(1, int(top_k))]:
        gy, gx = divmod(int(idx), gw)
        val = float(masked_diff[gy, gx])
        if val <= 0.0:
            break
        cx = (gx + 0.5) * w / gw
        cy = (gy + 0.5) * h / gh
        findings.append(
            {
                "kind": "squint_mass_diff",
                "location_px": [round(cx, 1), round(cy, 1)],
                "cell": [gx, gy],
                "diff": round(val, 4),
                "ref_tone": round(float(sq_ref[gy, gx]), 3),
                "render_tone": round(float(sq_ren[gy, gx]), 3),
            }
        )

    out_str: str | None = None
    if out is not None:
        # Three-panel visual: ref squint | render squint | diff heatmap (red)
        def _up(gray_01: np.ndarray) -> Image.Image:
            arr = np.repeat((np.clip(gray_01, 0, 1) * 255).astype(np.uint8)[..., None], 3, axis=2)
            return Image.fromarray(arr).resize((w, h), Image.Resampling.NEAREST)

        heat = np.zeros((gh, gw, 3), dtype=np.uint8)
        heat[..., 0] = (np.clip(diff, 0, 1) * 255).astype(np.uint8)
        heat[..., 1] = (np.clip(1.0 - diff, 0, 1) * 60).astype(np.uint8)
        heat_im = Image.fromarray(heat).resize((w, h), Image.Resampling.NEAREST)
        canvas = Image.new("RGB", (w * 3 + 12, h + 24), (20, 20, 20))
        d = ImageDraw.Draw(canvas)
        for i, (im, lbl) in enumerate(((_up(sq_ref), "ref squint"), (_up(sq_ren), "render squint"), (heat_im, "diff"))):
            x = i * (w + 6)
            d.text((x + 4, 4), lbl, fill=(240, 240, 180))
            canvas.paste(im, (x, 24))
        out_p = Path(out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(out_p, quality=90)
        out_str = str(out_p)

    res: dict[str, Any] = {
        "mean_abs_diff": round(mad, 4),
        "correlation": round(corr, 4),
        "grid_shape": [gh, gw],
        "findings": findings,
    }
    if out_str is not None:
        res["image"] = out_str
    return res


def extract_ridge_lines(gray: np.ndarray, mask: np.ndarray, *, keep: float = 0.12, sigma: float = 2.0) -> np.ndarray:
    """Thin blurred gradient magnitude to 1-pixel ridges, keeping the strongest ``keep`` share."""
    gb = ndimage.gaussian_filter(gray, sigma)
    gx, gy = ndimage.sobel(gb, axis=1), ndimage.sobel(gb, axis=0)
    mag = np.hypot(gx, gy)
    ang = (np.round(np.arctan2(gy, gx) / (np.pi / 4.0)) % 4).astype(int)
    nms = np.zeros_like(mag, dtype=bool)
    for k, (dy, dx) in enumerate(((0, 1), (1, 1), (1, 0), (1, -1))):
        a = np.roll(mag, (dy, dx), (0, 1))
        b = np.roll(mag, (-dy, -dx), (0, 1))
        nms |= (ang == k) & (mag >= a) & (mag >= b)
    vals = mag[mask & nms]
    if len(vals) == 0 or float(vals.max()) < 1e-6:
        return np.zeros_like(mask, dtype=bool)
    thr = float(np.quantile(vals, 1.0 - keep))
    return nms & mask & (mag >= thr) & (mag > 1e-6)


def lineart_compare(
    ref: ImageInput,
    render: ImageInput,
    *,
    mask: np.ndarray | None = None,
    keep: float = 0.12,
    tol_px: float = 4.0,
    out: str | Path | None = None,
) -> dict[str, Any]:
    """Extract ridge lineart from both images, overlay them, and locate mismatched edge clusters.

    Does not return pass/fail.
    """
    ref_rgb = _to_rgb(ref)
    ren_rgb = _match_size(ref_rgb, _to_rgb(render))
    h, w = ref_rgb.shape[:2]
    m = np.ones((h, w), dtype=bool) if mask is None else np.asarray(mask, dtype=bool)

    ep = extract_ridge_lines(luminance(ref_rgb), m, keep=keep)
    em = extract_ridge_lines(luminance(ren_rgb), m, keep=keep)

    dm = ndimage.distance_transform_edt(~em) if em.any() else np.full((h, w), np.inf)
    dp = ndimage.distance_transform_edt(~ep) if ep.any() else np.full((h, w), np.inf)
    recall = float((dm[ep] <= tol_px).mean()) if ep.any() else 0.0
    precision = float((dp[em] <= tol_px).mean()) if em.any() else 0.0
    f1 = 2.0 * recall * precision / (recall + precision + 1e-9)

    findings: list[dict[str, Any]] = []
    # Report largest connected components of unmatched reference and extra render edges
    for label_kind, unmatched in (
        ("missing_ref_edge", ep & (dm > tol_px)),
        ("extra_render_edge", em & (dp > tol_px)),
    ):
        dil = ndimage.binary_dilation(unmatched, iterations=2)
        labeled, count = ndimage.label(dil)
        clusters = []
        for cid in range(1, count + 1):
            pts_y, pts_x = np.nonzero(unmatched & (labeled == cid))
            if len(pts_x) < 5:
                continue
            clusters.append((len(pts_x), float(pts_x.mean()), float(pts_y.mean())))
        clusters.sort(reverse=True)
        for n_px, cx, cy in clusters[:3]:
            findings.append(
                {
                    "kind": label_kind,
                    "location_px": [round(cx, 1), round(cy, 1)],
                    "pixels": int(n_px),
                }
            )

    out_str: str | None = None
    if out is not None:
        overlay = np.full((h, w, 3), 24, dtype=np.uint8)
        overlay[ep] = (255, 60, 60)  # ref only: red
        overlay[em] = (60, 220, 255)  # render only: cyan
        both = ep & (dm <= tol_px)
        overlay[both] = (255, 255, 255)  # matched: white
        out_p = Path(out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(overlay).save(out_p, quality=92)
        out_str = str(out_p)

    res: dict[str, Any] = {
        "recall": round(recall, 4),
        "precision": round(precision, 4),
        "f1": round(f1, 4),
        "findings": findings,
    }
    if out_str is not None:
        res["image"] = out_str
    return res


def curve_sag(pts: np.ndarray) -> float:
    """Signed perpendicular displacement (px) of curve midpoint from the chord between its ends.

    Positive normal is chosen consistently so that ``n[1] >= 0`` (pointing down in image y),
    or ``n[0] >= 0`` for strictly vertical chords.
    """
    arr = np.asarray(pts, dtype=np.float64)
    a, b = arr[0], arr[-1]
    chord = b - a
    length = float(np.linalg.norm(chord))
    if length < 1e-9:
        return 0.0
    n = np.array([-chord[1], chord[0]], dtype=np.float64) / length
    if n[1] < -1e-9 or (abs(n[1]) <= 1e-9 and n[0] < 0):
        n = -n
    mid = arr[len(arr) // 2]
    return float(np.dot(mid - a, n))


def _curve_sag_on_chord(pts: np.ndarray, ref_start: np.ndarray, ref_end: np.ndarray) -> float:
    """Measure midpoint displacement of ``pts`` against the reference chord's signed normal."""
    arr = np.asarray(pts, dtype=np.float64)
    chord = ref_end - ref_start
    length = float(np.linalg.norm(chord))
    if length < 1e-9:
        return 0.0
    n = np.array([-chord[1], chord[0]], dtype=np.float64) / length
    if n[1] < -1e-9 or (abs(n[1]) <= 1e-9 and n[0] < 0):
        n = -n
    mid = arr[len(arr) // 2]
    # Subtract chord offset at midpoint of pts' endpoints so pure translation doesn't masquerade as sag
    ends_mid = 0.5 * (arr[0] + arr[-1])
    return float(np.dot(mid - ends_mid, n))


def check_named_lines(
    ref_lines: dict[str, Any] | str | Path,
    render: ImageInput,
    *,
    mask: np.ndarray | None = None,
    search: float = 20.0,
    found_ratio: float = 0.35,
    sag_threshold: float = 4.0,
    out: str | Path | None = None,
) -> dict[str, Any]:
    """Check every named traced line against ``render``: found, offset (px), and bend direction.

    Returns per-line diagnostic ``findings`` with locations and measurements. Does not return pass/fail.
    """
    doc = lines_mod.load(ref_lines) if isinstance(ref_lines, (str, Path)) else lines_mod.normalize(ref_lines)
    ren_rgb = _to_rgb(render)
    h, w = ren_rgb.shape[:2]
    g = trace.gradient(ren_rgb, sigma=1.2)
    area = np.ones((h, w), dtype=bool) if mask is None else np.asarray(mask, dtype=bool)
    area_vals = g[area]
    ref_strength = float(np.quantile(area_vals[area_vals > 1e-3], 0.90)) if np.any(area_vals > 1e-3) else 0.0

    findings: list[dict[str, Any]] = []
    drawn_pairs: list[tuple[str, np.ndarray, np.ndarray, str]] = []

    for item in doc["lines"]:
        line_id = item["id"]
        kind = item["kind"]
        closed = bool(item.get("closed", False))
        if "circle" in item:
            cx, cy, r = item["circle"]
            th = np.linspace(0, 2 * np.pi, 36, endpoint=False)
            raw_pts = np.column_stack([cx + r * np.cos(th), cy + r * np.sin(th)])
            closed = True
        else:
            raw_pts = np.asarray(item["pts"], dtype=np.float64)

        p = trace.densify(np.vstack([raw_pts, raw_pts[:1]]) if closed else raw_pts, step=4.0)
        if not closed and len(p) > 6:
            p = p[1:-1]
        mid_pt = p[len(p) // 2]

        ref_sag = _curve_sag_on_chord(p, p[0], p[-1]) if (not closed and len(p) >= 5) else None
        eff_search = float(search)
        if ref_sag is not None and abs(ref_sag) > sag_threshold:
            # Ensure opposite-bend arcs separated by ~2*|sag| remain reachable along the normal
            eff_search = max(eff_search, abs(ref_sag) * 2.5 + 10.0)

        q = trace.snap(ren_rgb, p, search=eff_search, smooth=2.5, sigma=1.2, min_gradient=5.0)
        if len(q) >= 6:
            q = trace.fit_clean(q, raw_pts, closed=closed, straight=False, tol=2.5)
        q_resamp = q[np.linspace(0, len(q) - 1, len(p)).astype(int)]

        qy = np.clip(q_resamp[:, 1], 0.0, h - 1.0)
        qx = np.clip(q_resamp[:, 0], 0.0, w - 1.0)
        edge_vals = ndimage.map_coordinates(g, [qy, qx], order=1, mode="nearest")
        strength = float(np.median(edge_vals) / ref_strength) if ref_strength > 1e-6 else 0.0
        found = bool(strength >= found_ratio)
        offset_px = float(np.median(np.linalg.norm(q_resamp - p, axis=1)))

        bend_direction = "n/a"
        ren_sag: float | None = None
        if ref_sag is not None:
            ren_sag = _curve_sag_on_chord(q_resamp, p[0], p[-1])
            if abs(ref_sag) <= sag_threshold:
                bend_direction = "straight"
            elif not found:
                bend_direction = "missing"
            elif np.sign(ref_sag) == np.sign(ren_sag) and abs(ren_sag) > 0.3 * abs(ref_sag):
                bend_direction = "same"
            elif np.sign(ref_sag) != np.sign(ren_sag) and abs(ren_sag) > 0.25 * abs(ref_sag):
                bend_direction = "opposite"
            else:
                bend_direction = "flat"

        if not found:
            note = "missing"
        elif bend_direction == "opposite":
            note = "opposite_bend"
        elif bend_direction == "flat":
            note = "flattened_bend"
        elif offset_px > 8.0:
            note = "offset"
        else:
            note = "aligned"

        finding: dict[str, Any] = {
            "id": line_id,
            "kind": kind,
            "location_px": [round(float(mid_pt[0]), 1), round(float(mid_pt[1]), 1)],
            "found": found,
            "strength": round(strength, 3),
            "offset_px": round(offset_px, 2),
            "bend_direction": bend_direction,
            "note": note,
        }
        if ref_sag is not None:
            finding["sag_ref_px"] = round(float(ref_sag), 2)
            finding["sag_render_px"] = round(float(ren_sag), 2) if ren_sag is not None else 0.0
        findings.append(finding)
        drawn_pairs.append((line_id, p, q_resamp, note))

    out_str: str | None = None
    if out is not None:
        vis = Image.fromarray(np.clip(ren_rgb, 0, 255).astype(np.uint8))
        d = ImageDraw.Draw(vis)
        note_colors = {
            "aligned": (50, 230, 80),
            "offset": (255, 200, 40),
            "opposite_bend": (255, 45, 45),
            "flattened_bend": (255, 130, 40),
            "missing": (220, 60, 220),
        }
        for lid, p_ref, q_ren, note in drawn_pairs:
            d.line([tuple(pt) for pt in p_ref], fill=(255, 220, 0), width=1)
            col = note_colors.get(note, (255, 60, 60))
            if note != "missing":
                d.line([tuple(pt) for pt in q_ren], fill=col, width=2)
            m_pt = p_ref[len(p_ref) // 2]
            d.text((float(m_pt[0]) + 4, float(m_pt[1]) + 2), f"{lid}:{note}", fill=col)
        out_p = Path(out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        vis.save(out_p, quality=92)
        out_str = str(out_p)

    res: dict[str, Any] = {"findings": findings}
    if out_str is not None:
        res["image"] = out_str
    return res


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="mechharness.vision glance",
        description="Diagnostic visual signals (never a pass/fail gate)",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_sq = sub.add_parser("squint", help="Squint mass difference between ref and render")
    p_sq.add_argument("ref")
    p_sq.add_argument("render")
    p_sq.add_argument("--cell", type=int, default=24)
    p_sq.add_argument("--out", default=None)

    p_la = sub.add_parser("lineart", help="Ridge lineart overlay between ref and render")
    p_la.add_argument("ref")
    p_la.add_argument("render")
    p_la.add_argument("--tol", type=float, default=4.0)
    p_la.add_argument("--out", default=None)

    p_ln = sub.add_parser("lines", help="Check named traced lines against render")
    p_ln.add_argument("lines_json")
    p_ln.add_argument("render")
    p_ln.add_argument("--search", type=float, default=20.0)
    p_ln.add_argument("--out", default=None)

    args = parser.parse_args(argv)
    if args.cmd == "squint":
        res = squint_compare(args.ref, args.render, cell=args.cell, out=args.out)
    elif args.cmd == "lineart":
        res = lineart_compare(args.ref, args.render, tol_px=args.tol, out=args.out)
    elif args.cmd == "lines":
        res = check_named_lines(args.lines_json, args.render, search=args.search, out=args.out)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
