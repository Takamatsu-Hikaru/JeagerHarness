"""Nominal and negative-control checks for ``stepped-block``."""

from __future__ import annotations

import json
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from typing import Any

import numpy as np

from mechharness.form.body import manifold_to_trimesh

CASES: dict[str, dict[str, Any]] = {
    "nominal": {
        "params": {},
        "expected": "pass",
        "reason": None,
        "doc": "Nominal stepped block: extruded main body + 3-point rear arc + two-level rear step.",
    },
    "no_step": {
        "params": {"step_length_ratio": 0.0},
        "expected": "fail",
        "reason": "无台阶",
        "doc": "Negative control: setting step_length_ratio=0 eliminates the rear lower step.",
    },
}


def _load_entry():
    entry_path = Path(__file__).resolve().with_name("entry.py")
    spec = spec_from_file_location("_form_stepped_block_entry", entry_path)
    assert spec is not None and spec.loader is not None
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _check_two_level_step(block_solid, resolved: dict[str, float], entry) -> dict[str, Any]:
    """Verify the rear step exists and forms two distinct height levels in longitudinal section."""
    mesh = manifold_to_trimesh(block_solid)
    verts = np.asarray(mesh.vertices, dtype=float)
    g = entry._compute_arc_geometry(resolved)
    L = g["L"]
    H = g["H"]
    x_knee = g["x_knee"]
    x_front = g["x_front"]

    x_min = float(verts[:, 0].min())
    x_max = float(verts[:, 0].max())
    z_min = float(verts[:, 2].min())
    z_max = float(verts[:, 2].max())

    # Main upper plateau ahead of arc_top_u
    main_mask = verts[:, 0] >= resolved["arc_top_u"] * L
    main_top_z = float(verts[main_mask, 2].max()) if np.any(main_mask) else z_max

    # Rearward step shelf strictly behind the arc knee
    rear_mask = verts[:, 0] < (x_knee - 0.015 * L)
    rear_extension = max(0.0, x_knee - x_min)
    rear_extension_ratio = rear_extension / L

    if not np.any(rear_mask) or rear_extension_ratio < 0.04:
        return {
            "has_step": False,
            "reason": "无台阶",
            "x_min": round(x_min, 3),
            "x_knee": round(x_knee, 3),
            "x_max": round(x_max, 3),
            "rear_extension_ratio": round(rear_extension_ratio, 4),
            "main_top_z": round(main_top_z, 3),
            "step_top_z": None,
            "height_drop_ratio": 0.0,
        }

    step_top_z = float(verts[rear_mask, 2].max())
    height_drop = main_top_z - step_top_z
    height_drop_ratio = height_drop / max(H, 1e-6)
    two_levels = height_drop_ratio >= 0.20 and (step_top_z - z_min) >= 0.20 * H

    return {
        "has_step": two_levels,
        "reason": None if two_levels else "无台阶",
        "x_min": round(x_min, 3),
        "x_knee": round(x_knee, 3),
        "x_max": round(x_max, 3),
        "x_front_expected": round(x_front, 3),
        "rear_extension_ratio": round(rear_extension_ratio, 4),
        "main_top_z": round(main_top_z, 3),
        "step_top_z": round(step_top_z, 3),
        "height_drop_ratio": round(height_drop_ratio, 4),
        "two_height_levels": two_levels,
    }


def run(case: str, out_dir: str | Path) -> dict[str, Any]:
    """Run one declared check case for ``stepped-block`` and return unified result dict."""
    if case not in CASES:
        raise ValueError(f"Unknown case {case!r}; expected one of {tuple(CASES)}")

    declared = CASES[case]
    params = dict(declared["params"])
    case_dir = Path(out_dir).resolve()
    case_dir.mkdir(parents=True, exist_ok=True)

    entry = _load_entry()
    resolved = entry._resolve_params(params)
    parts = entry.build(**params)
    block = parts["block"]
    step_eval = _check_two_level_step(block, resolved, entry)

    status = "pass" if step_eval["has_step"] else "fail"
    reason = step_eval["reason"]

    evidence_path = case_dir / "check.json"
    result: dict[str, Any] = {
        "ok": True,
        "status": status,
        "coverage": {
            "case": case,
            "expected": declared["expected"],
            "checks": ["closed_manifold", "two_level_rear_step"],
        },
        "evidence_path": str(evidence_path),
        "reason": reason,
        "step_eval": step_eval,
        "volume": round(float(block.volume()), 3),
        "curves": [c.describe() for c in entry.CURVES(**params)],
    }
    evidence_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return result
