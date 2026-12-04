"""stepped-block: extruded body section with 3-point rear arc trim and lower rear step.

Directly generalized from ``door_block.py`` using dimensionless ratios and ``mechharness.form``:
- Cross-section extruded straight along X (``SectionBody``).
- Rear upper boundary trimmed by a circle defined by 3 proportional anchor points.
- Lower portion extends rearward below the knee to form a two-level stepped block.
"""

from __future__ import annotations

import math
from typing import Any

import manifold3d as md
import numpy as np

from mechharness.form.body import SectionBody, grid
from mechharness.form.combine import intersect, union
from mechharness.form.curves import FormCurve

PARAMS: dict[str, dict[str, Any]] = {
    "length": {
        "default": 100.0,
        "unit": "scale",
        "range": [20.0, 500.0],
        "doc": "Reference length scale (all other dimensions are ratios of this scale).",
    },
    "height_ratio": {
        "default": 0.60,
        "unit": "ratio",
        "range": [0.30, 1.00],
        "doc": "Car-body roof height as a fraction of reference length (1 / 1.67 in door_block).",
    },
    "width_ratio": {
        "default": 0.31,
        "unit": "ratio",
        "range": [0.15, 0.55],
        "doc": "Outer sill half-width as a fraction of reference length.",
    },
    "front_u": {
        "default": 0.29,
        "unit": "ratio",
        "range": [0.15, 0.60],
        "doc": "Forward extent ahead of u=0 as a fraction of length.",
    },
    "step_length_ratio": {
        "default": 0.14,
        "unit": "ratio",
        "range": [0.0, 0.35],
        "doc": "Rearward extension length of the lower step behind the arc knee (0 = no rear step).",
    },
    "step_height_ratio": {
        "default": 0.515,
        "unit": "ratio",
        "range": [0.25, 0.70],
        "doc": "Rear edge height of the lower step as a fraction of body height.",
    },
    "arc_top_u": {
        "default": 0.08,
        "unit": "ratio",
        "range": [0.02, 0.20],
        "doc": "Station u where the 3-point rear seam arc meets the roof.",
    },
    "arc_mid_height_ratio": {
        "default": 0.73,
        "unit": "ratio",
        "range": [0.55, 0.88],
        "doc": "Height fraction where the 3-point rear seam arc crosses u=0.",
    },
    "knee_blend_ratio": {
        "default": 0.23,
        "unit": "ratio",
        "range": [0.05, 0.50],
        "doc": "Blend from step_height to arc_mid_height defining the rear knee height.",
    },
}


def _resolve_params(overrides: dict[str, Any]) -> dict[str, float]:
    resolved = {k: float(spec["default"]) for k, spec in PARAMS.items()}
    for k, v in overrides.items():
        if k not in PARAMS:
            raise ValueError(f"Unknown parameter {k!r}; expected one of {tuple(PARAMS)}")
        resolved[k] = float(v)
    return resolved


def circle_from_3pts(
    a: tuple[float, float],
    b: tuple[float, float],
    c: tuple[float, float],
) -> tuple[tuple[float, float], float]:
    """Compute circumcircle ``((cx, cz), radius)`` through three non-collinear XZ points."""
    (ax, az), (bx, bz), (cx, cz) = a, b, c
    d = 2.0 * (ax * (bz - cz) + bx * (cz - az) + cx * (az - bz))
    if abs(d) < 1e-12:
        raise ValueError(f"Three arc anchor points are collinear: {a}, {b}, {c}")
    ux = ((ax * ax + az * az) * (bz - cz) + (bx * bx + bz * bz) * (cz - az) + (cx * cx + cz * cz) * (az - bz)) / d
    uz = ((ax * ax + az * az) * (cx - bx) + (bx * bx + bz * bz) * (ax - cx) + (cx * cx + cz * cz) * (bx - ax)) / d
    r = math.hypot(ax - ux, az - uz)
    return (ux, uz), r


def _compute_arc_geometry(p: dict[str, float]) -> dict[str, float]:
    L = p["length"]
    H = L * p["height_ratio"]
    z_step = p["step_height_ratio"] * H
    z_mid = p["arc_mid_height_ratio"] * H

    a_pt = (p["arc_top_u"] * L, 0.96 * H)
    b_pt = (0.0, z_mid)
    c_pt = (-0.047 * L, z_step)
    (pin_x, pin_z), radius = circle_from_3pts(a_pt, b_pt, c_pt)

    z_knee = z_step + p["knee_blend_ratio"] * (z_mid - z_step)
    rad_arg = max(radius * radius - (z_knee - pin_z) ** 2, 1e-9)
    x_knee = pin_x - math.sqrt(rad_arg)
    x_step = x_knee - p["step_length_ratio"] * L
    x_front = p["front_u"] * L

    return {
        "L": L,
        "H": H,
        "W": L * p["width_ratio"],
        "pin_x": pin_x,
        "pin_z": pin_z,
        "radius": radius,
        "z_step": z_step,
        "z_knee": z_knee,
        "x_knee": x_knee,
        "x_step": x_step,
        "x_front": x_front,
    }


def make_curves(**params: Any) -> list[FormCurve]:
    """Return the named FormCurves describing the section crown and longitudinal step envelope."""
    p = _resolve_params(params)
    g = _compute_arc_geometry(p)
    L = g["L"]
    H = g["H"]

    # 1. roof_crown: cross-section roof arch height vs normalized lateral distance v in [0, 1]
    roof_crown = FormCurve(
        "roof_crown",
        [
            (0.00, 1.000 * H, 0.0),
            (0.51, 0.991 * H, -0.04 * H),
            (0.90, 0.965 * H, -0.14 * H),
            (1.00, 0.926 * H, -0.55 * H),
        ],
        doc="Transverse roof crown profile from centerline (v=0) to upper side wall (v=1).",
    )

    # 2. longitudinal_top: upper envelope across the rear step, arc knee, and main roof block
    step_len = p["step_length_ratio"] * L
    if step_len > 1e-6:
        top_knots = [
            (g["x_step"] / L, g["z_step"], (g["z_knee"] - g["z_step"]) / max(step_len / L, 1e-3)),
            (g["x_knee"] / L, g["z_knee"], 1.4 * H),
            (p["arc_top_u"], 1.00 * H, 0.0),
            (p["front_u"], 1.00 * H, 0.0),
        ]
    else:
        top_knots = [
            (g["x_knee"] / L, g["z_knee"], 1.4 * H),
            (p["arc_top_u"], 1.00 * H, 0.0),
            (p["front_u"], 1.00 * H, 0.0),
        ]
    longitudinal_top = FormCurve(
        "longitudinal_top",
        top_knots,
        doc="Side-view top profile across the rear step ledge, arc cut, and extruded main block.",
    )
    return [roof_crown, longitudinal_top]


class _CurveList(list):
    def __call__(self, **params: Any) -> list[FormCurve]:
        return make_curves(**params)


CURVES = _CurveList(make_curves())


def _cross_xz(coords: list[tuple[float, float]], y_lo: float, y_hi: float) -> md.Manifold:
    """Extrude a 2D XZ polygon from ``y_lo`` to ``y_hi`` (matching ``geometry.py``)."""
    pts = np.asarray(coords, dtype=float)
    area2 = float(np.sum(pts[:, 0] * np.roll(pts[:, 1], -1) - pts[:, 1] * np.roll(pts[:, 0], -1)))
    if area2 < 0.0:
        pts = pts[::-1].copy()
    return md.CrossSection([pts]).extrude(float(y_hi - y_lo)).rotate((90.0, 0.0, 0.0)).translate((0.0, float(y_hi), 0.0))


def build(**params: Any) -> dict[str, md.Manifold]:
    """Build ``stepped-block`` and return ``{"block": Manifold}``."""
    p = _resolve_params(params)
    g = _compute_arc_geometry(p)
    L, H, W = g["L"], g["H"], g["W"]
    roof_crown, _ = make_curves(**p)

    # Outer cross-section (Y, Z) matching door_block.py's proportions (sill, slight step-in, vertical wall, arched roof)
    w_wall = 0.951 * W
    z_bot = 0.100 * H
    z_skirt = 0.435 * H

    half: list[tuple[float, float]] = [
        (W, z_bot),
        (W, z_skirt),
        (w_wall, z_skirt),
        (w_wall, roof_crown(1.0)),
    ]
    for v in grid(10, 1.0, 0.0)[1:]:
        half.append((w_wall * float(v), roof_crown(float(v))))
    outline_yz = half + [(-y, z) for y, z in reversed(half[:-1])]

    x_raw_min = min(g["x_step"], g["x_knee"]) - 0.08 * L
    x_front = g["x_front"]

    extruded = SectionBody(
        "raw_extrusion",
        grid(24, x_raw_min, x_front),
        lambda x: [[float(x), y, z] for y, z in outline_yz],
    ).to_manifold()

    # Upper trim volume: inside the 3-point seam arc cylinder and above z_knee
    y_span = 2.6 * W
    arc_cyl = (
        md.Manifold.cylinder(y_span, g["radius"], g["radius"], 96)
        .rotate((90.0, 0.0, 0.0))
        .translate((g["pin_x"], 0.5 * y_span, g["pin_z"]))
    )
    upper_box = md.Manifold.cube([x_front - x_raw_min + 0.4 * L, y_span, 1.5 * H]).translate(
        (x_raw_min - 0.2 * L, -0.5 * y_span, g["z_knee"])
    )
    upper_trim = intersect(arc_cyl, upper_box)

    # Lower trim volume: below z_knee, extending rearward by step_length_ratio * L
    x_pad_front = x_front + 0.10 * L
    z_pad_bot = -0.15 * H
    if p["step_length_ratio"] > 1e-6:
        lower_poly = [
            (g["x_knee"], g["z_knee"]),
            (g["x_step"], g["z_step"]),
            (g["x_step"], z_pad_bot),
            (x_pad_front, z_pad_bot),
            (x_pad_front, g["z_knee"]),
        ]
    else:
        lower_poly = [
            (g["x_knee"], g["z_knee"]),
            (g["x_knee"], z_pad_bot),
            (x_pad_front, z_pad_bot),
            (x_pad_front, g["z_knee"]),
        ]
    lower_trim = _cross_xz(lower_poly, -0.5 * y_span, 0.5 * y_span)

    block = intersect(extruded, union(upper_trim, lower_trim))
    if block.status() != md.Error.NoError or block.is_empty():
        raise ValueError(f"stepped-block boolean trim failed: status={block.status()}")
    return {"block": block}
