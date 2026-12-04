"""Nominal and negative-control checks for ``frustum-interlock``."""

from __future__ import annotations

import json
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from mechharness.form.body import manifold_to_trimesh
from mechharness.form.combine import project_lines_to_view, seam
from mechharness.vision import glance

CASES: dict[str, dict[str, Any]] = {
    "nominal": {
        "params": {},
        "expected": "pass",
        "reason": None,
        "doc": "Nominal interlocked frusta: horizontal rear seam (u<0.29) dropping after slope_break_u.",
    },
    "no_inset": {
        "params": {"hump_inset_pct": 0.0},
        "expected": "fail",
        "reason": "seam_missing_or_degenerate",
        "doc": "Negative control 1: equal-width upper/lower bodies (hump_inset_pct=0) eliminate the side step seam.",
    },
    "early_slope_break": {
        "params": {"slope_break_u": 0.50},
        "expected": "fail",
        "reason": "seam_offset",
        "doc": "Negative control 2: shifting slope_break_u from 0.70 to 0.50 triggers vision.glance named-line offset.",
    },
}


def _load_entry():
    entry_path = Path(__file__).resolve().with_name("entry.py")
    spec = spec_from_file_location("_form_frustum_interlock_entry", entry_path)
    assert spec is not None and spec.loader is not None
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _evaluate_side_seam(
    seam_doc: dict[str, Any],
    *,
    length: float,
    height: float,
    slope_break_u: float,
    merge_u: float,
) -> dict[str, Any]:
    """Check whether the extracted side seam exists, is level for u<0.29, and drops after slope_break_u."""
    lines = seam_doc.get("lines", [])
    if not lines:
        return {
            "found": False,
            "reason": "seam_missing_or_degenerate",
            "n_lines": 0,
            "u_span": 0.0,
        }

    # Evaluate the single longest continuous side-seam polyline (not disconnected sliver fragments)
    primary = lines[0]
    pts_all = np.asarray(primary["pts_3d"], dtype=float)
    # u = 1 - x / length (u=0 rear at x=L, u=1 nose at x=0)
    us = 1.0 - pts_all[:, 0] / float(length)
    zs = pts_all[:, 2]

    # Restrict to points with real flank exposure (|y| > 5% of length) to detect side-wall degeneracy
    flank_mask = np.abs(pts_all[:, 1]) > 0.05 * float(length)
    if int(flank_mask.sum()) < 6:
        return {
            "found": False,
            "reason": "seam_missing_or_degenerate",
            "n_lines": len(lines),
            "flank_points": int(flank_mask.sum()),
            "u_span": 0.0,
        }

    u_f = us[flank_mask]
    z_f = zs[flank_mask]
    u_min, u_max = float(u_f.min()), float(u_f.max())
    u_span = u_max - u_min

    # Require seam to run from rear zone (<0.20) past slope_break_u
    if u_span < 0.45 or u_min > 0.20:
        return {
            "found": False,
            "reason": "seam_missing_or_degenerate",
            "n_lines": len(lines),
            "u_min": round(u_min, 4),
            "u_max": round(u_max, 4),
            "u_span": round(u_span, 4),
        }

    # 1. Rear zone u < 0.29 should be nearly horizontal (small z spread relative to height)
    rear_mask = u_f < 0.29
    if int(rear_mask.sum()) < 2:
        return {
            "found": False,
            "reason": "seam_missing_in_rear_zone",
            "u_min": round(u_min, 4),
            "u_max": round(u_max, 4),
            "u_span": round(u_span, 4),
        }
    rear_z_range = float(z_f[rear_mask].max() - z_f[rear_mask].min())
    rear_level = rear_z_range <= 0.06 * height

    # 2. After slope_break_u, z must descend clearly as u increases toward merge_u
    post_mask = (u_f >= slope_break_u - 0.03) & (u_f <= merge_u + 0.02)
    if int(post_mask.sum()) < 2:
        return {
            "found": False,
            "reason": "seam_missing_after_slope_break",
            "u_min": round(u_min, 4),
            "u_max": round(u_max, 4),
            "u_span": round(u_span, 4),
        }
    order = np.argsort(u_f[post_mask])
    u_post = u_f[post_mask][order]
    z_post = z_f[post_mask][order]
    # Fit linear slope dz/du after slope_break_u
    post_slope = float(np.polyfit(u_post, z_post, 1)[0])
    post_drop = float(z_post[0] - z_post[-1])
    post_descending = post_slope < -0.35 * height and post_drop > 0.06 * height

    passed = rear_level and post_descending
    reason = None
    if not rear_level:
        reason = "rear_seam_not_horizontal"
    elif not post_descending:
        reason = "post_break_seam_not_descending"

    return {
        "found": True,
        "passed": passed,
        "reason": reason,
        "n_lines": len(lines),
        "u_min": round(u_min, 4),
        "u_max": round(u_max, 4),
        "u_span": round(u_span, 4),
        "rear_z_range": round(rear_z_range, 4),
        "rear_level": rear_level,
        "post_slope_dz_du": round(post_slope, 4),
        "post_drop": round(post_drop, 4),
        "post_descending": post_descending,
    }


def _render_two_tone_side(
    parts: dict[str, Any],
    bounds: list[list[float]],
    out_path: Path,
    *,
    size: tuple[int, int] = (512, 512),
    margin: float = 1.25,
) -> Path:
    """Render an orthographic side view with distinct tones for lower/upper bodies matching clay_views framing."""
    lo = np.asarray(bounds[0], dtype=float)
    hi = np.asarray(bounds[1], dtype=float)
    center = 0.5 * (lo + hi)
    res_x, res_y = int(size[0]), int(size[1])

    span_r = float(hi[0] - lo[0])
    span_u = float(hi[2] - lo[2])
    aspect = res_x / max(1, res_y)
    ortho_scale = max(span_r, span_u * aspect) * float(margin)
    view_w = ortho_scale
    view_h = ortho_scale / aspect

    palette = {
        "lower": np.array([195.0, 195.0, 195.0]),
        "upper": np.array([52.0, 102.0, 62.0]),
    }
    light_dir = np.array([-0.25, -0.82, 0.52], dtype=float)
    light_dir /= np.linalg.norm(light_dir)

    draw_items: list[tuple[float, list[tuple[float, float]], tuple[int, int, int]]] = []
    for name, solid in parts.items():
        mesh = manifold_to_trimesh(solid)
        verts = np.asarray(mesh.vertices, dtype=float)
        faces = np.asarray(mesh.faces, dtype=np.int64)
        tris = verts[faces]
        v0, v1, v2 = tris[:, 0], tris[:, 1], tris[:, 2]
        normals = np.cross(v1 - v0, v2 - v0)
        norms = np.linalg.norm(normals, axis=1, keepdims=True)
        normals = np.divide(normals, np.where(norms > 1e-12, norms, 1.0))

        # Back-face cull triangles facing away from the -Y side camera
        vis = normals[:, 1] < 0.05
        tris = tris[vis]
        normals = normals[vis]
        if len(tris) == 0:
            continue

        px = ((tris[:, :, 0] - center[0]) / view_w + 0.5) * res_x
        py = (0.5 - (tris[:, :, 2] - center[2]) / view_h) * res_y
        depth_y = tris[:, :, 1].mean(axis=1)
        lambert = 0.72 + 0.28 * np.clip(normals @ light_dir, 0.0, 1.0)
        base_col = palette.get(name, np.array([160.0, 160.0, 160.0]))
        cols = np.clip(lambert[:, None] * base_col[None, :], 0, 255).astype(np.uint8)

        for i in range(len(tris)):
            poly = [(float(px[i, 0]), float(py[i, 0])), (float(px[i, 1]), float(py[i, 1])), (float(px[i, 2]), float(py[i, 2]))]
            draw_items.append((float(depth_y[i]), poly, (int(cols[i, 0]), int(cols[i, 1]), int(cols[i, 2]))))

    # Painter's sort: largest Y (farthest from -Y camera) first
    draw_items.sort(key=lambda it: it[0], reverse=True)
    img = Image.new("RGB", (res_x, res_y), (165, 165, 165))
    d = ImageDraw.Draw(img)
    for _, poly, col in draw_items:
        d.polygon(poly, fill=col)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    return out_path


def _check_seam_with_glance(
    ref_seam_doc: dict[str, Any],
    ref_bounds: list[list[float]],
    candidate_parts: dict[str, Any],
    work_dir: Path,
    *,
    offset_threshold_px: float = 8.0,
) -> dict[str, Any]:
    """Render candidate two-tone side view and run ``vision.glance.check_named_lines`` against ref seam."""
    side_png = _render_two_tone_side(candidate_parts, ref_bounds, work_dir / "side_two_tone.png", size=(512, 512))

    primary_lines = sorted(
        ref_seam_doc.get("lines", []),
        key=lambda ln: len(ln.get("pts_3d", [])),
        reverse=True,
    )[:1]
    if not primary_lines:
        return {"passed": False, "reason": "seam_missing_or_degenerate", "side_png": str(side_png)}

    # Keep the clear side-flank portion of the seam (exclude the 1-px front merge tip)
    x_span = max(ref_bounds[1][0] - ref_bounds[0][0], 1e-6)
    flank_pts3 = [
        pt
        for pt in primary_lines[0]["pts_3d"]
        if abs(pt[1]) > 0.05 * x_span and (1.0 - (pt[0] - ref_bounds[0][0]) / x_span) <= 0.76
    ]
    if len(flank_pts3) < 4:
        flank_pts3 = list(primary_lines[0]["pts_3d"])

    ref_subset = {
        "photo": str(side_png),
        "lines": [
            {
                "id": "seam_side",
                "kind": "intersection",
                "pts": [[p[0], p[2]] for p in flank_pts3],
                "pts_3d": flank_pts3,
                "closed": False,
            }
        ],
    }
    ref_px_doc = project_lines_to_view(
        ref_subset,
        (ref_bounds[0], ref_bounds[1]),
        view="side",
        size=(512, 512),
        photo=str(side_png),
    )

    # Also check the sloped forward zone (u >= 0.35) directly so a shift in slope_break_u stands out
    sloped_pts3 = [pt for pt in flank_pts3 if (1.0 - (pt[0] - ref_bounds[0][0]) / x_span) >= 0.35]
    if len(sloped_pts3) >= 4:
        sloped_px = project_lines_to_view(
            {
                "photo": str(side_png),
                "lines": [
                    {
                        "id": "seam_slope_zone",
                        "kind": "intersection",
                        "pts": [[p[0], p[2]] for p in sloped_pts3],
                        "pts_3d": sloped_pts3,
                        "closed": False,
                    }
                ],
            },
            (ref_bounds[0], ref_bounds[1]),
            view="side",
            size=(512, 512),
            photo=str(side_png),
        )
        ref_px_doc["lines"].extend(sloped_px["lines"])

    diag_img = work_dir / "glance_named_lines.png"
    glance_res = glance.check_named_lines(
        ref_px_doc,
        side_png,
        search=32.0,
        found_ratio=0.30,
        out=diag_img,
    )

    findings = glance_res.get("findings", [])
    max_offset = max((float(f.get("offset_px", 0.0)) for f in findings), default=0.0)
    any_missing = any(not f.get("found", False) for f in findings)
    any_offset = any(
        f.get("note") in ("offset", "missing", "opposite_bend", "flattened_bend")
        or float(f.get("offset_px", 0.0)) > offset_threshold_px
        for f in findings
    )

    return {
        "passed": not (any_missing or any_offset),
        "reason": "seam_offset" if (any_missing or any_offset) else None,
        "max_offset_px": round(max_offset, 2),
        "findings": findings,
        "side_png": str(side_png),
        "diagnostic_image": str(diag_img),
    }


def run(case: str, out_dir: str | Path, *, run_glance: bool | None = None) -> dict[str, Any]:
    """Run one declared check case for ``frustum-interlock`` and return unified result dict."""
    if case not in CASES:
        raise ValueError(f"Unknown case {case!r}; expected one of {tuple(CASES)}")

    declared = CASES[case]
    params = dict(declared["params"])
    case_dir = Path(out_dir).resolve()
    case_dir.mkdir(parents=True, exist_ok=True)

    entry = _load_entry()
    resolved = {k: float(v["default"]) for k, v in entry.PARAMS.items()}
    resolved.update({k: float(v) for k, v in params.items()})
    length = resolved["length"]
    height = length * resolved["height_ratio"]

    parts = entry.build(**params)
    side_seam = seam(parts["lower"], parts["upper"], tol=0.5, view="side", side_filter="neg_y")
    seam_eval = _evaluate_side_seam(
        side_seam,
        length=length,
        height=height,
        slope_break_u=resolved["slope_break_u"],
        merge_u=resolved["merge_u"],
    )

    # Run vision.glance named-line check automatically for early_slope_break (or whenever requested)
    should_glance = (case == "early_slope_break") if run_glance is None else bool(run_glance)
    glance_eval: dict[str, Any] | None = None
    if should_glance:
        nom_parts = entry.build()
        nom_seam = seam(nom_parts["lower"], nom_parts["upper"], tol=0.5, view="side", side_filter="neg_y")
        lo_a = np.minimum(
            np.asarray(nom_parts["lower"].bounding_box()[:3]),
            np.asarray(nom_parts["upper"].bounding_box()[:3]),
        )
        hi_a = np.maximum(
            np.asarray(nom_parts["lower"].bounding_box()[3:]),
            np.asarray(nom_parts["upper"].bounding_box()[3:]),
        )
        glance_eval = _check_seam_with_glance(
            nom_seam,
            [lo_a.tolist(), hi_a.tolist()],
            parts,
            case_dir,
        )

    reasons: list[str] = []
    if not seam_eval.get("found") or not seam_eval.get("passed", False):
        if seam_eval.get("reason"):
            reasons.append(str(seam_eval["reason"]))
    if glance_eval is not None and not glance_eval.get("passed", False):
        if glance_eval.get("reason"):
            reasons.append(str(glance_eval["reason"]))

    status = "pass" if not reasons else "fail"
    reason = reasons[0] if reasons else None

    evidence_path = case_dir / "check.json"
    result: dict[str, Any] = {
        "ok": True,
        "status": status,
        "coverage": {
            "case": case,
            "expected": declared["expected"],
            "checks": ["seam_geometry"] + (["glance_named_lines"] if glance_eval is not None else []),
        },
        "evidence_path": str(evidence_path),
        "reason": reason,
        "seam_eval": seam_eval,
        "glance_eval": glance_eval,
        "curves": [c.describe() for c in entry.CURVES(**params)],
    }
    evidence_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return result
