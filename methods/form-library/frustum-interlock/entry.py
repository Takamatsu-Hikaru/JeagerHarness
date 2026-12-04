"""frustum-interlock: two rounded frusta interlocked by a growing bevel shoulder.

Extracted from the proven multi-body construction in ``geometry.py``:
- ``lower``: wide, low base with vertical side walls and an outward-sloping top bevel that
  starts at ~zero width at the rear and widens forward toward a rounded blunt nose.
- ``upper``: taller, narrower crowned hump riding on ``lower``, highest over the rear dome,
  tapering down and inward, and tucking into ``lower`` at ``merge_u``.
- The visible side seam is NOT drawn manually — it arises naturally where ``upper`` meets
  ``lower``.
"""

from __future__ import annotations

from typing import Any

import manifold3d as md
import numpy as np

from mechharness.form.body import SectionBody, bez, grid
from mechharness.form.curves import FormCurve, ease

PARAMS: dict[str, dict[str, Any]] = {
    "length": {
        "default": 100.0,
        "unit": "scale",
        "range": [20.0, 500.0],
        "doc": "Overall length scale along X (u=0 rear to u=1 nose tip).",
    },
    "height_ratio": {
        "default": 0.58,
        "unit": "ratio",
        "range": [0.30, 0.90],
        "doc": "Peak roof height as a fraction of length.",
    },
    "base_width_ratio": {
        "default": 0.285,
        "unit": "ratio",
        "range": [0.15, 0.50],
        "doc": "Base half-width at the rear as a fraction of length.",
    },
    "hump_inset_pct": {
        "default": 0.22,
        "unit": "ratio",
        "range": [0.0, 0.45],
        "doc": "Lateral inset of the upper hump relative to base half-width (0 = flush walls, no step).",
    },
    "slope_break_u": {
        "default": 0.70,
        "unit": "ratio",
        "range": [0.38, 0.80],
        "doc": "Station u along length where the upper/deck slope breaks steeper toward the nose.",
    },
    "merge_u": {
        "default": 0.83,
        "unit": "ratio",
        "range": [0.60, 0.94],
        "doc": "Station u where the upper hump tucks completely into the lower base.",
    },
    "bevel_growth": {
        "default": 1.0,
        "unit": "ratio",
        "range": [0.0, 2.0],
        "doc": "Multiplier controlling how strongly the lower bevel widens from rear to front.",
    },
}


def _resolve_params(overrides: dict[str, Any]) -> dict[str, float]:
    resolved = {k: float(spec["default"]) for k, spec in PARAMS.items()}
    for k, v in overrides.items():
        if k not in PARAMS:
            raise ValueError(f"Unknown parameter {k!r}; expected one of {tuple(PARAMS)}")
        resolved[k] = float(v)
    return resolved


def make_curves(**params: Any) -> list[FormCurve]:
    """Return the 5 named FormCurves (<= 6) driving ``frustum-interlock``."""
    p = _resolve_params(params)
    L = p["length"]
    H = L * p["height_ratio"]
    W = L * p["base_width_ratio"]
    sb = p["slope_break_u"]
    mu = max(p["merge_u"], sb + 0.10)

    mid_u = 0.29 + 0.50 * (sb - 0.29)
    post_u = sb + 0.55 * (mu - sb)

    # 1. roof: flat rear dome, front face slope, tucking cleanly below deck right at merge_u
    roof = FormCurve(
        "roof",
        [
            (0.00, 1.00 * H, 0.0),
            (0.24, 1.00 * H, -0.02 * H),
            (mid_u, 0.89 * H, -0.65 * H),
            (sb, 0.70 * H, -1.30 * H),
            (post_u, 0.51 * H, -1.65 * H),
            (mu, 0.34 * H, -1.30 * H),
        ],
        doc="Upper hump crown profile: flat rear dome, face slope, tucking into lower body at merge_u.",
    )

    # 2. deck: lower body upper landing / natural seam height.
    #    Nearly level for u < 0.29, gently descending to slope_break_u, then dropping sharply into the nose.
    deck = FormCurve(
        "deck",
        [
            (0.00, 0.74 * H, 0.0),
            (0.27, 0.74 * H, -0.02 * H),
            (mid_u, 0.69 * H, -0.28 * H),
            (sb, 0.58 * H, -0.95 * H),
            (post_u, 0.46 * H, -1.25 * H),
            (mu, 0.36 * H, -0.95 * H),
            (0.95, 0.26 * H, -0.65 * H),
            (1.00, 0.20 * H, -1.30 * H),
        ],
        doc="Lower body deck & natural seam line: level in rear zone, breaking steeper after slope_break_u.",
    )

    # 3. shoulder_foot: outer edge of the vertical wall where the outward-sloping bevel begins.
    shoulder_foot = FormCurve(
        "shoulder_foot",
        [
            (0.00, 0.48 * H, 0.0),
            (0.28, 0.48 * H, -0.04 * H),
            (sb, 0.36 * H, -0.38 * H),
            (0.90, 0.27 * H, -0.50 * H),
            (1.00, 0.17 * H, -1.00 * H),
        ],
        doc="Lower side-wall shoulder fold line (bottom boundary of the outward-sloping bevel).",
    )

    # 4. sill: lower skirt bottom boundary.
    sill = FormCurve(
        "sill",
        [
            (0.00, 0.13 * H, 0.0),
            (0.30, 0.13 * H, 0.0),
            (0.70, 0.14 * H, 0.02 * H),
            (0.92, 0.15 * H, 0.06 * H),
            (1.00, 0.16 * H, 0.10 * H),
        ],
        doc="Lower body sole/skirt base height.",
    )

    # 5. half_width: plan half-width of the lower body, full width at rear, tapering gently to nose.
    half_width = FormCurve(
        "half_width",
        [
            (0.00, 1.00 * W, 0.0),
            (0.30, 1.00 * W, -0.03 * W),
            (0.68, 0.95 * W, -0.22 * W),
            (0.88, 0.86 * W, -0.65 * W),
            (1.00, 0.72 * W, -1.50 * W),
        ],
        doc="Base plan half-width from rear to rounded blunt nose.",
    )

    return [roof, deck, shoulder_foot, sill, half_width]


class _CurveList(list):
    """List of default FormCurves that is also callable with custom params."""

    def __call__(self, **params: Any) -> list[FormCurve]:
        return make_curves(**params)


CURVES = _CurveList(make_curves())


def _build_sections(p: dict[str, float]) -> tuple[SectionBody, SectionBody]:
    L = p["length"]
    H = L * p["height_ratio"]
    W = L * p["base_width_ratio"]
    inset_pct = p["hump_inset_pct"]
    mu = max(p["merge_u"], p["slope_break_u"] + 0.10)
    bevel_growth = p["bevel_growth"]

    roof, deck, shoulder_foot, sill, half_width = make_curves(**p)

    def abscissa(u: float, y: float) -> float:
        w = max(half_width(u), 1e-3)
        v = min(abs(y) / w, 1.0)
        bow = 0.055 * L * ease(0.78, 1.0, u) * (1.0 - np.sqrt(max(0.0, 1.0 - 0.94 * v * v)))
        return L * (1.0 - u) + bow

    def shoulder_run(u: float) -> float:
        if inset_pct <= 1e-9:
            return 0.0
        inset = W * inset_pct
        # Rear bevel width starts near zero at u=0 and widens forward with bevel_growth
        growth = bevel_growth * (0.72 * ease(0.24, 0.72, u) + 0.28 * ease(0.68, 0.92, u))
        run = inset * (0.04 + growth)
        return min(run, 0.65 * half_width(u))

    def lower_section(u: float) -> list[list[float]]:
        w = half_width(u)
        run = shoulder_run(u)
        dz = deck(u)
        edge = min(shoulder_foot(u), dz - 0.02 * H)
        h = min(sill(u), edge - 0.02 * H)

        if inset_pct <= 1e-9:
            # Flush vertical wall all the way up to deck (zero bevel step)
            half: list[tuple[float, float]] = [(w, h), (w, edge)]
            for t in grid(8, 0.0, 1.0)[1:]:
                half.append((w, edge + (dz - edge) * t))
            for t in grid(8, 0.0, 1.0)[1:]:
                half.append((w * (1.0 - t), dz + 0.006 * H * (1.0 - (1.0 - t) ** 2)))
        else:
            half = [(w, h), (w, edge)]
            # Distinct flat-ish outward bevel facet so lighting clearly shows the shoulder step
            for t in grid(8, 0.0, 1.0)[1:]:
                pt = bez(
                    (w, edge),
                    (w - 0.22 * run, edge + 0.35 * (dz - edge)),
                    (w - 0.72 * run, edge + 0.85 * (dz - edge)),
                    (w - run, dz),
                    float(t),
                )
                half.append((float(pt[0]), float(pt[1])))
            for t in grid(8, 0.0, 1.0)[1:]:
                half.append(((w - run) * (1.0 - t), dz + 0.006 * H * (1.0 - (1.0 - t) ** 2)))

        yz = list(half) + [(-y, z) for y, z in reversed(half[:-1])]
        yz.extend((float(y), h) for y in grid(16, -w, w)[1:-1])
        return [[abscissa(u, y), y, z] for y, z in yz]

    def upper_section(u: float) -> list[list[float]]:
        w_base = half_width(u)
        run = shoulder_run(u)
        dz = deck(u)
        rz = roof(u)
        dip = 0.05 * H
        z_bot = min(dz - dip, rz - 0.04 * H)

        if inset_pct <= 1e-9:
            # Flush side wall identical in width to lower body (no step on the flanks)
            w_cowl = w_base
            cw = max(w_cowl * (0.76 - 0.12 * ease(0.30, 0.72, u)), 0.05 * W)
        else:
            # Clearly inset inside lower's bevel shoulder so upper cheek lands on lower's deck
            lip = 0.14 * W * inset_pct
            w_cowl = max(w_base - run - lip, 0.12 * W)
            cw = max(w_cowl * (0.76 - 0.14 * ease(0.30, 0.72, u)), 0.05 * W)

        crown_drop = (0.015 + 0.015 * ease(0.28, 0.65, u)) * H
        z_top = max(z_bot + 0.02 * H, rz - crown_drop)
        z_knee = z_bot + 0.45 * (z_top - z_bot)

        half: list[tuple[float, float]] = [(w_cowl, z_bot), (w_cowl, z_knee)]
        for t in grid(8, 0.0, 1.0)[1:]:
            pt = bez(
                (w_cowl, z_knee),
                (w_cowl - 0.10 * (w_cowl - cw), z_knee + 0.55 * (z_top - z_knee)),
                (cw + 0.45 * (w_cowl - cw), z_top - 0.06 * (z_top - z_knee)),
                (cw, z_top),
                float(t),
            )
            half.append((float(pt[0]), float(pt[1])))
        for t in grid(8, 0.0, 1.0)[1:]:
            half.append((cw * (1.0 - t), rz - crown_drop * (1.0 - t) ** 2))

        yz = list(half) + [(-y, z) for y, z in reversed(half[:-1])]
        return [[abscissa(u, y), y, z] for y, z in yz]

    # Share identical u-stations across [0, mu] so flush walls (hump_inset_pct=0) align exactly
    upper_stations = grid(56, 0.0, mu)
    nose_stations = grid(16, mu, 1.0)[1:]
    lower_stations = np.concatenate([upper_stations, nose_stations])

    lower_body = SectionBody(
        "lower",
        lower_stations,
        lower_section,
        material="grey",
        tip_surface=lambda y: abscissa(1.0, y),
    )
    upper_body = SectionBody(
        "upper",
        upper_stations,
        upper_section,
        material="body",
    )
    return lower_body, upper_body


def build(**params: Any) -> dict[str, md.Manifold]:
    """Build ``frustum-interlock`` and return ``{"lower": Manifold, "upper": Manifold}``."""
    p = _resolve_params(params)
    lower_body, upper_body = _build_sections(p)
    return {
        "lower": lower_body.to_manifold(),
        "upper": upper_body.to_manifold(),
    }
