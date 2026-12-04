"""Per-part fidelity measurements in a caller-supplied, shared image frame."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import binary_erosion, binary_fill_holes, distance_transform_edt

from .reference import ReferenceError, _mask_iou, _open_image, _sha256_file


class GeometryReviewError(ValueError):
    """A geometry review input is invalid or missing required evidence."""


COLORS = {"background": (29, 36, 44), "matched": (111, 128, 133),
          "missing": (246, 128, 88), "excess": (83, 197, 220)}


def _named(items, label):
    if not isinstance(items, list):
        raise GeometryReviewError(f"{label} must be a list")
    known = set()
    for item in items:
        name = item.get("id") if isinstance(item, dict) else None
        if not isinstance(name, str) or not name.strip() or name in known:
            raise GeometryReviewError(f"{label} needs unique nonempty item ids")
        known.add(name)
        yield item


def _number(value, label, *, minimum=0, maximum=math.inf):
    try:
        valid = (not isinstance(value, bool) and isinstance(value, (int, float))
                 and math.isfinite(value) and minimum <= value <= maximum)
    except OverflowError:
        valid = False
    if not valid:
        raise GeometryReviewError(f"{label} must be finite and in [{minimum}, {maximum}]")
    return float(value)


def _point(value, label):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise GeometryReviewError(f"{label} must contain [x, y] coordinates")
    return [_number(x, label, minimum=-math.inf) for x in value]


def _mask(part, key):
    value = part.get(key)
    if not isinstance(value, (str, Path)) or not value:
        raise GeometryReviewError(f"{part['id']}.{key} must name a mask image")
    path = Path(value).resolve()
    try:
        image = _open_image(path).convert("L")
        return np.asarray(image) > 127, {"path": str(path), "sha256": _sha256_file(path)}
    except (ReferenceError, OSError) as exc:
        raise GeometryReviewError(str(exc)) from exc


def _bbox(mask):
    y, x = np.nonzero(mask)
    if x.size == 0:
        return None
    return [int(x.min()), int(y.min()), int(x.max()) + 1, int(y.max()) + 1]


def _directed(source_edge, target_edge):
    """Distances between pixel-centre contours, with the worst pair retained."""
    distance, nearest = distance_transform_edt(~target_edge, return_indices=True)
    y, x = np.nonzero(source_edge)
    samples = distance[y, x]
    worst = int(np.argmax(samples))
    sy, sx = int(y[worst]), int(x[worst])
    ty, tx = (int(i) for i in nearest[:, sy, sx])
    return {"p95_px": float(np.percentile(samples, 95)), "max_px": float(samples[worst]),
            "witness": {"from_px": [sx, sy], "to_px": [tx, ty],
                        "delta_px": [tx - sx, ty - sy]}}


def _status(checks):
    if "fail" in checks:
        return "fail"
    if checks and all(check == "pass" for check in checks):
        return "pass"
    return "diagnostic"


def _verdict(value, limit, minimum=False):
    if value is None:
        return "diagnostic"
    passed = value >= limit if minimum else value <= limit
    return "pass" if passed else "fail"


def _measure_part(part):
    reference, reference_input = _mask(part, "reference_mask_path")
    candidate, candidate_input = _mask(part, "candidate_mask_path")
    if reference.shape != candidate.shape:
        raise GeometryReviewError(f"{part['id']} masks need the same dimensions and frozen frame")
    ref_box, cand_box = _bbox(reference), _bbox(candidate)
    if ref_box is None:
        raise GeometryReviewError(f"{part['id']} reference mask has no visible foreground")
    boundary_scope = part.get("boundary_scope", "all")
    if boundary_scope not in ("all", "external"):
        raise GeometryReviewError(f"{part['id']}.boundary_scope must be all or external")
    boundary = None
    width_delta = height_delta = None
    if cand_box is not None:
        ref_outline, cand_outline = reference, candidate
        if boundary_scope == "external":
            ref_outline, cand_outline = binary_fill_holes(reference), binary_fill_holes(candidate)
        ref_edge = ref_outline & ~binary_erosion(ref_outline)
        cand_edge = cand_outline & ~binary_erosion(cand_outline)
        boundary = {"reference_to_candidate": _directed(ref_edge, cand_edge),
                    "candidate_to_reference": _directed(cand_edge, ref_edge)}
        width_delta = (cand_box[2] - cand_box[0]) - (ref_box[2] - ref_box[0])
        height_delta = (cand_box[3] - cand_box[1]) - (ref_box[3] - ref_box[1])
    missing, excess = reference & ~candidate, candidate & ~reference
    iou = _mask_iou(reference, candidate)
    metrics = {"silhouette_iou": iou, "missing_px": int(missing.sum()),
               "excess_px": int(excess.sum()), "reference_bbox_px": ref_box,
               "candidate_bbox_px": cand_box, "width_delta_px": width_delta,
               "height_delta_px": height_delta, "boundary_scope": boundary_scope, "directed_boundary": boundary}
    available = {
        "min_iou": iou,
        "max_boundary_error_px": max(m["max_px"] for m in boundary.values()) if boundary else None,
        "max_width_error_px": abs(width_delta) if width_delta is not None else None,
        "max_height_error_px": abs(height_delta) if height_delta is not None else None,
    }
    tolerances = part.get("tolerances", {})
    if not isinstance(tolerances, dict) or set(tolerances) - available.keys():
        raise GeometryReviewError(f"{part['id']} has an unknown tolerance, options are {list(available)}")
    checks = {}
    for key, raw in tolerances.items():
        limit = _number(raw, key, maximum=1 if key == "min_iou" else math.inf)
        value = available[key]
        checks[key] = {"value": value, "limit": limit, "status": _verdict(value, limit, key == "min_iou")}
    if cand_box is None:
        checks["candidate_present"] = {"status": "fail", "reason": "candidate mask has no visible foreground"}
    report = {"id": part["id"], "status": _status([v["status"] for v in checks.values()]),
              "inputs": {"reference_mask": reference_input, "candidate_mask": candidate_input},
              "metrics": metrics, "checks": checks}
    pixels = np.empty((*reference.shape, 3), dtype=np.uint8)
    pixels[:] = COLORS["background"]
    pixels[reference & candidate] = COLORS["matched"]
    pixels[missing] = COLORS["missing"]
    pixels[excess] = COLORS["excess"]
    return report, Image.fromarray(pixels)


def _landmark(item):
    reference = _point(item.get("reference"), f"{item['id']}.reference")
    candidate = _point(item.get("candidate"), f"{item['id']}.candidate")
    delta = [b - a for a, b in zip(reference, candidate)]
    error = math.hypot(*delta)
    limit = _number(item["tolerance_px"], "tolerance_px") if "tolerance_px" in item else None
    return {"id": item["id"], "reference": reference, "candidate": candidate,
            "delta_px": delta, "error_px": error, "tolerance_px": limit,
            "status": _verdict(error, limit) if limit is not None else "diagnostic"}


def _proportion(item, landmarks):
    def span(key, domain):
        names = item.get(key)
        if not isinstance(names, list) or len(names) != 2 or any(not isinstance(n, str) or n not in landmarks for n in names):
            raise GeometryReviewError(f"{item['id']}.{key} must name two view landmarks")
        a, b = (landmarks[n][domain] for n in names)
        delta = [end - start for start, end in zip(a, b)]
        axis = item.get(f"{key}_axis", "distance")
        if axis not in ("x", "y", "distance"):
            raise GeometryReviewError(f"{item['id']}.{key}_axis must be x, y or distance")
        return math.hypot(*delta) if axis == "distance" else delta[0 if axis == "x" else 1]

    ratios = {}
    for domain in ("reference", "candidate"):
        width = span("denominator", domain)
        if abs(width) <= 1e-12:
            raise GeometryReviewError(f"{item['id']} denominator has zero span in {domain}")
        ratios[domain] = span("numerator", domain) / width
    delta = ratios["candidate"] - ratios["reference"]
    limit = _number(item["tolerance"], "proportion tolerance") if "tolerance" in item else None
    return {"id": item["id"], **ratios, "delta": delta, "tolerance": limit,
            "status": _verdict(abs(delta), limit) if limit is not None else "diagnostic"}


def _calibration(view):
    scale = view.get("calibration")
    if scale is None:
        return {"status": "unknown", "reason": "no calibrated orthographic scale supplied"}
    if (not isinstance(scale, dict) or scale.get("projection") != "orthographic"
            or not isinstance(scale.get("evidence"), str) or not scale["evidence"].strip()):
        raise GeometryReviewError("calibration requires orthographic projection and a nonempty evidence description")
    mm_per_px = _number(scale.get("mm_per_px"), "calibration.mm_per_px", minimum=1e-12)
    return {"status": "supplied_orthographic", "mm_per_px": mm_per_px, "evidence": scale["evidence"]}


def _grid(view, calibration):
    spec = view.get("grid")
    if spec is None:
        return None
    if not isinstance(spec, dict) or ("step_px" in spec) == ("step_mm" in spec):
        raise GeometryReviewError("grid requires exactly one of step_px or step_mm")
    if "step_mm" in spec and calibration["status"] == "unknown":
        raise GeometryReviewError("a millimetre grid needs a calibrated orthographic scale")
    if "step_mm" in spec:
        step = _number(spec["step_mm"], "grid.step_mm") / calibration["mm_per_px"]
    else:
        step = _number(spec["step_px"], "grid.step_px")
    if not math.isfinite(step) or step < 2:
        raise GeometryReviewError("grid spacing must resolve to at least two pixels")
    return {"step_px": step, "origin_px": _point(spec.get("origin_px", [0, 0]), "grid.origin_px")}


def _draw_grid(image, grid):
    step = grid["step_px"]
    draw = ImageDraw.Draw(image, "RGBA")
    for axis, extent in enumerate(image.size):
        phase = grid["origin_px"][axis] % step
        for n in range(max(0, math.ceil((extent - phase) / step))):
            i = round(phase + n * step)
            ends = ((i, 0), (i, image.height)) if axis == 0 else ((0, i), (image.width, i))
            draw.line(ends, fill=(232, 240, 248, 60))


def geometry_review(spec: dict, output_dir: str | Path) -> dict:
    """Compare aligned mask sets and landmarks supplied by the project.

    Coordinates are pixel centres in a shared immutable view with y down.
    A geometry pass is scoped to explicitly supplied tolerances. No camera is
    fitted or silently rescaled here, and physical scale needs caller evidence.
    """
    if not isinstance(spec, dict):
        raise GeometryReviewError("geometry review spec must be an object")
    out = Path(output_dir).resolve()
    views, overlays = [], []
    for vi, view in enumerate(_named(spec.get("views"), "views"), 1):
        alignment = view.get("alignment_note")
        if alignment is not None and not isinstance(alignment, str):
            raise GeometryReviewError(f"{view['id']}.alignment_note must be text")
        calibration = _calibration(view)
        scale = calibration.get("mm_per_px")
        grid = _grid(view, calibration)
        size = None
        parts = []
        for pi, part in enumerate(_named(view.get("parts", []), f"{view['id']}.parts"), 1):
            measured, overlay = _measure_part(part)
            if size is not None and size != overlay.size:
                raise GeometryReviewError(f"{view['id']} part masks must share a single fixed image size")
            size = overlay.size
            if scale is not None:
                metrics = measured["metrics"]
                for axis in ("width", "height"):
                    value = metrics[f"{axis}_delta_px"]
                    metrics[f"{axis}_delta_mm"] = value * scale if value is not None else None
            if grid is not None:
                _draw_grid(overlay, grid)
            file = out / f"view-{vi:02d}-part-{pi:02d}.png"
            measured["overlay_path"] = str(file)
            overlays.append((file, overlay))
            parts.append(measured)
        points = {item["id"]: _landmark(item)
                  for item in _named(view.get("landmarks", []), f"{view['id']}.landmarks")}
        if scale is not None:
            for point in points.values():
                point["error_mm"] = point["error_px"] * scale
        proportions = [_proportion(item, points)
                       for item in _named(view.get("proportions", []), f"{view['id']}.proportions")]
        if not parts and not points:
            raise GeometryReviewError(f"{view['id']} requires at least one part or landmark")
        if grid is not None and not parts:
            raise GeometryReviewError(f"{view['id']} grid needs mask images for its pixel frame")
        events = [p["status"] for p in parts] + [p["status"] for p in proportions]
        events.extend(p["status"] for p in points.values() if p["tolerance_px"] is not None)
        views.append({"id": view["id"], "status": _status(events), "image_size_px": size,
                      "alignment_note": alignment, "calibration": calibration, "grid": grid, "parts": parts,
                      "landmarks": list(points.values()), "proportions": proportions})
    if not views:
        raise GeometryReviewError("geometry review requires at least one view")
    report_path = out / "geometry-review.json"
    report = {"schema": "mechharness.geometry_review/v1", "status": _status([v["status"] for v in views]),
              "scope": "caller-aligned 2D evidence and supplied tolerances", "overlay_colors_rgb": COLORS,
              "report_path": str(report_path), "views": views}
    out.mkdir(parents=True, exist_ok=True)
    for file, overlay in overlays:
        overlay.save(file)
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    return report
