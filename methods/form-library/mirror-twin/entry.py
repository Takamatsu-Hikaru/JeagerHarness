"""mirror-twin: mirror a source part across a declared plane while honouring non-mirrored exceptions.

Captures the real-world left/right mould pattern (e.g. symmetric left/right train shells where
mounting bores or locator lugs exist on only one side and must NOT be mirrored to the twin).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

import manifold3d as md
import numpy as np

from mechharness.form.body import SectionBody, grid
from mechharness.form.combine import subtract, union
from mechharness.form.curves import FormCurve, ease

PLANE_NORMALS: dict[str, tuple[float, float, float]] = {
    "xz": (0.0, 1.0, 0.0),
    "yz": (1.0, 0.0, 0.0),
    "xy": (0.0, 0.0, 1.0),
}

PARAMS: dict[str, dict[str, Any]] = {
    "plane": {
        "default": "xz",
        "unit": "enum",
        "range": ["xz", "yz", "xy"],
        "doc": "Mirror plane ('xz' mirrors across Y, 'yz' across X, 'xy' across Z).",
    },
    "plane_offset_ratio": {
        "default": 0.0,
        "unit": "ratio",
        "range": [-2.0, 2.0],
        "doc": "Offset of the mirror plane along its normal as a ratio of source span.",
    },
    "gap_ratio": {
        "default": 0.06,
        "unit": "ratio",
        "range": [0.0, 0.50],
        "doc": "Split clearance between default half-shell and mirror plane as a ratio of half-width.",
    },
    "length": {
        "default": 100.0,
        "unit": "scale",
        "range": [20.0, 500.0],
        "doc": "Scale used only when building the default half-shell source (source_entry=None).",
    },
    "height_ratio": {
        "default": 0.52,
        "unit": "ratio",
        "range": [0.25, 0.90],
        "doc": "Height ratio of the default half-shell source.",
    },
    "half_width_ratio": {
        "default": 0.26,
        "unit": "ratio",
        "range": [0.12, 0.45],
        "doc": "Half-width ratio of the default half-shell source.",
    },
    "mirror_exceptions_bug": {
        "default": False,
        "unit": "bool",
        "range": [False, True],
        "doc": "Negative-control flag: if True, erroneously mirrors declared exception features onto the twin.",
    },
}

DEFAULT_EXCEPTIONS: list[dict[str, Any]] = [
    {
        "name": "rear_pivot_bore",
        "kind": "hole",
        "target": "shell",
        "u_ratio": 0.28,
        "z_ratio": 0.46,
        "radius_ratio": 0.075,
        "depth_ratio": 0.55,
        "doc": "Side pivot bore present on the source half only; must NOT mirror to the twin.",
    },
    {
        "name": "front_locator_bore",
        "kind": "hole",
        "target": "shell",
        "u_ratio": 0.66,
        "z_ratio": 0.34,
        "radius_ratio": 0.060,
        "depth_ratio": 0.55,
        "doc": "Forward locator bore present on the source half only; must NOT mirror to the twin.",
    },
]


def _resolve_params(params: Mapping[str, Any] | None = None, **extra: Any) -> dict[str, Any]:
    resolved: dict[str, Any] = {k: spec["default"] for k, spec in PARAMS.items()}
    merged: dict[str, Any] = {}
    if params:
        merged.update(params)
    merged.update(extra)
    for k, v in merged.items():
        if k not in PARAMS:
            raise ValueError(f"Unknown parameter {k!r}; expected one of {tuple(PARAMS)}")
        resolved[k] = v
    if str(resolved["plane"]).lower() not in PLANE_NORMALS:
        raise ValueError(f"Unknown mirror plane {resolved['plane']!r}; expected one of {tuple(PLANE_NORMALS)}")
    resolved["plane"] = str(resolved["plane"]).lower()
    return resolved


def make_curves(**params: Any) -> list[FormCurve]:
    """Return the named FormCurves driving the default half-shell source."""
    p = _resolve_params(params)
    L = float(p["length"])
    H = L * float(p["height_ratio"])
    W = L * float(p["half_width_ratio"])

    roof_profile = FormCurve(
        "roof_profile",
        [
            (0.00, 1.00 * H, 0.0),
            (0.32, 1.00 * H, -0.04 * H),
            (0.72, 0.72 * H, -1.05 * H),
            (1.00, 0.34 * H, -1.20 * H),
        ],
        doc="Default half-shell longitudinal roof height profile from rear (u=0) to front (u=1).",
    )
    flank_width = FormCurve(
        "flank_width",
        [
            (0.00, 1.00 * W, 0.0),
            (0.45, 0.98 * W, -0.08 * W),
            (0.82, 0.86 * W, -0.55 * W),
            (1.00, 0.68 * W, -1.10 * W),
        ],
        doc="Default half-shell outer flank width from mirror split plane to outer side wall.",
    )
    return [roof_profile, flank_width]


class _CurveList(list):
    def __call__(self, **params: Any) -> list[FormCurve]:
        return make_curves(**params)


CURVES = _CurveList(make_curves())


def mirror_solid(
    solid: md.Manifold,
    normal: Sequence[float],
    plane_offset: float = 0.0,
) -> md.Manifold:
    """Mirror ``solid`` across the plane ``dot(x, normal) = plane_offset``."""
    n = np.asarray(normal, dtype=float)
    n_norm = float(np.linalg.norm(n))
    if n_norm < 1e-12:
        raise ValueError("Mirror plane normal must be non-zero")
    n = n / n_norm
    shift = n * float(plane_offset)
    if abs(plane_offset) > 1e-12:
        return solid.translate((-shift).tolist()).mirror(n.tolist()).translate(shift.tolist())
    return solid.mirror(n.tolist())


def mirror_bbox(
    bbox: Sequence[float],
    normal: Sequence[float],
    plane_offset: float = 0.0,
) -> tuple[float, float, float, float, float, float]:
    """Return the exact mirrored axis-aligned bounding box across an axis-aligned plane."""
    lo = np.asarray(bbox[:3], dtype=float)
    hi = np.asarray(bbox[3:], dtype=float)
    n = np.asarray(normal, dtype=float)
    n = n / np.linalg.norm(n)
    axis = int(np.argmax(np.abs(n)))
    out_lo = lo.copy()
    out_hi = hi.copy()
    # Reflection of interval [a, b] across d is [2*d - b, 2*d - a]
    out_lo[axis] = 2.0 * float(plane_offset) - hi[axis]
    out_hi[axis] = 2.0 * float(plane_offset) - lo[axis]
    return (
        float(out_lo[0]),
        float(out_lo[1]),
        float(out_lo[2]),
        float(out_hi[0]),
        float(out_hi[1]),
        float(out_hi[2]),
    )


def _combined_bbox(parts: Mapping[str, md.Manifold]) -> tuple[float, float, float, float, float, float]:
    bbs = [np.asarray(s.bounding_box(), dtype=float) for s in parts.values() if not s.is_empty()]
    if not bbs:
        raise ValueError("Cannot compute bounding box of empty parts mapping")
    lo = np.min([b[:3] for b in bbs], axis=0)
    hi = np.max([b[3:] for b in bbs], axis=0)
    return (float(lo[0]), float(lo[1]), float(lo[2]), float(hi[0]), float(hi[1]), float(hi[2]))


def _default_half_shell(p: dict[str, Any]) -> dict[str, md.Manifold]:
    """Build the default right/source half-shell on the -Y side (visible in clay side/3/4 views)."""
    L = float(p["length"])
    H = L * float(p["height_ratio"])
    W = L * float(p["half_width_ratio"])
    gap = max(0.0, float(p["gap_ratio"]) * W)

    roof_profile, flank_width = make_curves(**p)

    def section(u: float) -> list[list[float]]:
        x = L * (1.0 - u)
        rz = roof_profile(u)
        w = max(flank_width(u), gap + 0.15 * W)
        y_in = -gap
        y_out = -w
        z_bot = 0.0
        z_bevel = 0.72 * rz
        y_crown = -(gap + 0.76 * (w - gap))
        pts_yz = [
            (y_in, z_bot),
            (y_out, z_bot),
            (y_out, z_bevel),
            (y_crown, rz),
            (y_in, rz),
        ]
        return [[x, y, z] for y, z in pts_yz]

    shell = SectionBody("shell", grid(40, 0.0, 1.0), section, material="body").to_manifold()
    return {"shell": shell}


def _build_exception_solid(
    exc: Mapping[str, Any],
    target_bbox: Sequence[float],
    normal: np.ndarray,
) -> md.Manifold:
    """Construct the 3D cutter/feature solid for a declared proportional exception."""
    if "solid" in exc and isinstance(exc["solid"], md.Manifold):
        return exc["solid"]

    lo = np.asarray(target_bbox[:3], dtype=float)
    hi = np.asarray(target_bbox[3:], dtype=float)
    span = hi - lo

    u_ratio = float(exc.get("u_ratio", 0.5))
    z_ratio = float(exc.get("z_ratio", 0.5))
    r_ratio = float(exc.get("radius_ratio", 0.08))
    depth_ratio = float(exc.get("depth_ratio", 0.50))

    x_pos = hi[0] - u_ratio * span[0]
    z_pos = lo[2] + z_ratio * span[2]
    radius = r_ratio * float(span[2])

    axis_idx = int(np.argmax(np.abs(normal)))
    if axis_idx == 1:
        # Bore enters from outer Y flank inward toward the mirror plane
        depth = max(depth_ratio * float(span[1]), 1e-2)
        if abs(lo[1]) >= abs(hi[1]):
            # Source sits on -Y side; outer flank is lo[1]
            y_start = lo[1] - 0.15 * depth
            y_end = lo[1] + depth
        else:
            # Source sits on +Y side; outer flank is hi[1]
            y_start = hi[1] - depth
            y_end = hi[1] + 0.15 * depth
        cyl_len = y_end - y_start
        return (
            md.Manifold.cylinder(cyl_len, radius, radius, 48)
            .rotate((90.0, 0.0, 0.0))
            .translate((float(x_pos), float(y_end), float(z_pos)))
        )
    if axis_idx == 0:
        depth = max(depth_ratio * float(span[0]), 1e-2)
        y_pos = lo[1] + u_ratio * span[1]
        x_start = lo[0] - 0.15 * depth if abs(lo[0]) >= abs(hi[0]) else hi[0] - depth
        x_end = lo[0] + depth if abs(lo[0]) >= abs(hi[0]) else hi[0] + 0.15 * depth
        return (
            md.Manifold.cylinder(x_end - x_start, radius, radius, 48)
            .rotate((0.0, 90.0, 0.0))
            .translate((float(x_start), float(y_pos), float(z_pos)))
        )
    # axis_idx == 2 (mirror across XY)
    depth = max(depth_ratio * float(span[2]), 1e-2)
    y_pos = lo[1] + z_ratio * span[1]
    z_start = lo[2] - 0.15 * depth if abs(lo[2]) >= abs(hi[2]) else hi[2] - depth
    z_end = lo[2] + depth if abs(lo[2]) >= abs(hi[2]) else hi[2] + 0.15 * depth
    return md.Manifold.cylinder(z_end - z_start, radius, radius, 48).translate(
        (float(x_pos), float(y_pos), float(z_start))
    )


def _load_source_parts(source_entry: Any, source_params: Mapping[str, Any] | None, resolved: dict[str, Any]) -> dict[str, md.Manifold]:
    if source_entry is None:
        return _default_half_shell(resolved)
    if isinstance(source_entry, Mapping):
        return dict(source_entry)
    if hasattr(source_entry, "build") and callable(source_entry.build):
        return dict(source_entry.build(**(source_params or {})))
    if callable(source_entry):
        return dict(source_entry(**(source_params or {})))
    raise TypeError(f"Unsupported source_entry type: {type(source_entry).__name__}")


def build_with_meta(
    source_entry: Any = None,
    params: Mapping[str, Any] | None = None,
    exceptions: Sequence[Mapping[str, Any] | str] | None = None,
    *,
    source_params: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build source + mirrored twin and return parts plus mirror/exception metadata for verification."""
    p = _resolve_params(params)
    normal = np.asarray(PLANE_NORMALS[p["plane"]], dtype=float)
    axis_idx = int(np.argmax(np.abs(normal)))

    base_parts = _load_source_parts(source_entry, source_params, p)
    base_bbox = _combined_bbox(base_parts)
    span_axis = float(base_bbox[3 + axis_idx] - base_bbox[axis_idx])
    plane_offset = float(p["plane_offset_ratio"]) * span_axis

    if exceptions is None:
        exc_list: list[dict[str, Any]] = [dict(e) for e in DEFAULT_EXCEPTIONS] if source_entry is None else []
    else:
        exc_list = [
            {"name": e, "kind": "part"} if isinstance(e, str) else dict(e)
            for e in exceptions
        ]

    source_parts: dict[str, md.Manifold] = dict(base_parts)
    twin_base_parts: dict[str, md.Manifold] = dict(base_parts)
    bug_mirror_exc = bool(p["mirror_exceptions_bug"])

    built_exceptions: list[dict[str, Any]] = []
    for idx, exc in enumerate(exc_list):
        exc_name = str(exc.get("name") or f"exception_{idx}")
        kind = str(exc.get("kind", "hole")).lower()
        target = str(exc.get("target") or next(iter(base_parts)))

        if kind == "part" and exc_name in base_parts:
            feat_solid = base_parts[exc_name]
            if not bug_mirror_exc:
                twin_base_parts.pop(exc_name, None)
            built_exceptions.append(
                {
                    "name": exc_name,
                    "kind": "part",
                    "target": exc_name,
                    "solid": feat_solid,
                    "doc": str(exc.get("doc", "")),
                }
            )
            continue

        if target not in source_parts:
            raise ValueError(f"Exception {exc_name!r} targets unknown part {target!r} (available: {tuple(source_parts)})")

        t_bbox = source_parts[target].bounding_box()
        feat_solid = _build_exception_solid(exc, t_bbox, normal)

        if kind == "hole":
            source_parts[target] = subtract(source_parts[target], feat_solid)
            if bug_mirror_exc:
                twin_base_parts[target] = subtract(twin_base_parts[target], feat_solid)
        elif kind == "boss":
            source_parts[target] = union(source_parts[target], feat_solid)
            if bug_mirror_exc:
                twin_base_parts[target] = union(twin_base_parts[target], feat_solid)
        else:
            raise ValueError(f"Unknown exception kind {kind!r}; expected 'hole', 'boss', or 'part'")

        built_exceptions.append(
            {
                "name": exc_name,
                "kind": kind,
                "target": target,
                "solid": feat_solid,
                "doc": str(exc.get("doc", "")),
            }
        )

    twin_parts: dict[str, md.Manifold] = {
        name: mirror_solid(solid, normal, plane_offset) for name, solid in twin_base_parts.items()
    }

    combined: dict[str, md.Manifold] = {}
    for name, solid in source_parts.items():
        combined[f"source_{name}"] = solid
    for name, solid in twin_parts.items():
        combined[f"twin_{name}"] = solid

    return {
        "parts": combined,
        "source_parts": source_parts,
        "twin_parts": twin_parts,
        "plane": p["plane"],
        "plane_normal": normal.tolist(),
        "plane_offset": plane_offset,
        "exceptions": built_exceptions,
    }


def build(
    source_entry: Any = None,
    params: Mapping[str, Any] | None = None,
    exceptions: Sequence[Mapping[str, Any] | str] | None = None,
    **extra_params: Any,
) -> dict[str, md.Manifold]:
    """Build mirrored twin parts and return ``{"source_<k>": Manifold, "twin_<k>": Manifold, ...}``."""
    merged_params = dict(params or {})
    merged_params.update(extra_params)
    meta = build_with_meta(source_entry=source_entry, params=merged_params, exceptions=exceptions)
    return meta["parts"]
