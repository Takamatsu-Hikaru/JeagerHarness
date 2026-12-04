"""Nominal and negative-control checks for ``mirror-twin``."""

from __future__ import annotations

import json
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from typing import Any

import numpy as np

from mechharness.form.combine import intersect, union

CASES: dict[str, dict[str, Any]] = {
    "nominal": {
        "params": {"mirror_exceptions_bug": False},
        "expected": "pass",
        "reason": None,
        "doc": "Nominal mirror twin: bounding boxes symmetric across mirror plane, exception bores NOT mirrored.",
    },
    "mirrored_exception": {
        "params": {"mirror_exceptions_bug": True},
        "expected": "fail",
        "reason": "exception_mirrored",
        "doc": "Negative control: exception bores erroneously mirrored onto the twin must fail the check.",
    },
}


def _load_entry():
    entry_path = Path(__file__).resolve().with_name("entry.py")
    spec = spec_from_file_location("_form_mirror_twin_entry", entry_path)
    assert spec is not None and spec.loader is not None
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def verify_mirror_meta(meta: dict[str, Any], entry, *, bbox_tol: float = 0.05) -> dict[str, Any]:
    """Verify bounding-box symmetry and that declared exceptions were NOT mirrored onto the twin."""
    source_parts = meta["source_parts"]
    twin_parts = meta["twin_parts"]
    normal = meta["plane_normal"]
    offset = float(meta["plane_offset"])
    exceptions = meta["exceptions"]

    # 1. Bounding-box symmetry check across the mirror plane
    src_bbox = entry._combined_bbox(source_parts)
    twin_bbox = entry._combined_bbox(twin_parts)
    expected_twin_bbox = entry.mirror_bbox(src_bbox, normal, offset)
    bbox_err = float(np.max(np.abs(np.asarray(twin_bbox) - np.asarray(expected_twin_bbox))))
    bbox_symmetric = bbox_err <= bbox_tol

    source_union = union(list(source_parts.values()))
    twin_union = union(list(twin_parts.values()))

    # 2. Exception non-mirroring check
    exc_reports: list[dict[str, Any]] = []
    any_exception_failed = False
    first_reason: str | None = None

    for exc in exceptions:
        name = exc["name"]
        kind = exc["kind"]
        probe_src = exc["solid"]
        probe_mir = entry.mirror_solid(probe_src, normal, offset)

        # Restrict probe to the interior region of the base envelope so external air doesn't skew volume ratio
        src_ov = float(intersect(source_union, probe_src).volume())
        twin_ov = float(intersect(twin_union, probe_mir).volume())
        probe_vol = max(float(probe_src.volume()), 1e-9)

        if kind == "hole":
            # In a valid hole exception:
            # - source has the hole cut out -> src_ov is ~0
            # - twin did NOT mirror the hole -> twin has solid material filling the mirrored bore region!
            src_has_hole = src_ov < 0.02 * probe_vol
            # Compare solid volume inside the mirrored probe on twin (should be substantial, > 30% of cylinder)
            twin_is_solid = twin_ov > 0.30 * probe_vol
            passed = src_has_hole and twin_is_solid
            exc_reason = None
            if not src_has_hole:
                exc_reason = "source_missing_exception_hole"
            elif not twin_is_solid:
                exc_reason = "exception_mirrored"
        else:
            # Additive boss/part exception: present on source, absent on twin
            src_has_feat = src_ov > 0.50 * probe_vol
            twin_lacks_feat = twin_ov < 0.05 * probe_vol
            passed = src_has_feat and twin_lacks_feat
            exc_reason = None
            if not src_has_feat:
                exc_reason = "source_missing_exception_feature"
            elif not twin_lacks_feat:
                exc_reason = "exception_mirrored"

        if not passed:
            any_exception_failed = True
            if first_reason is None:
                first_reason = exc_reason

        exc_reports.append(
            {
                "name": name,
                "kind": kind,
                "passed": passed,
                "reason": exc_reason,
                "source_overlap_ratio": round(src_ov / probe_vol, 4),
                "twin_mirrored_overlap_ratio": round(twin_ov / probe_vol, 4),
            }
        )

    if not bbox_symmetric and first_reason is None:
        first_reason = "bbox_asymmetric"

    return {
        "passed": bbox_symmetric and not any_exception_failed,
        "reason": first_reason,
        "bbox_symmetric": bbox_symmetric,
        "bbox_max_error": round(bbox_err, 5),
        "source_bbox": [round(v, 3) for v in src_bbox],
        "twin_bbox": [round(v, 3) for v in twin_bbox],
        "expected_twin_bbox": [round(v, 3) for v in expected_twin_bbox],
        "exceptions": exc_reports,
    }


def run(
    case: str,
    out_dir: str | Path,
    *,
    source_entry: Any = None,
    exceptions: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Run one declared check case for ``mirror-twin`` and return unified result dict."""
    if case not in CASES:
        raise ValueError(f"Unknown case {case!r}; expected one of {tuple(CASES)}")

    declared = CASES[case]
    params = dict(declared["params"])
    case_dir = Path(out_dir).resolve()
    case_dir.mkdir(parents=True, exist_ok=True)

    entry = _load_entry()
    meta = entry.build_with_meta(source_entry=source_entry, params=params, exceptions=exceptions)
    eval_res = verify_mirror_meta(meta, entry)

    status = "pass" if eval_res["passed"] else "fail"
    reason = eval_res["reason"]

    evidence_path = case_dir / "check.json"
    result: dict[str, Any] = {
        "ok": True,
        "status": status,
        "coverage": {
            "case": case,
            "expected": declared["expected"],
            "checks": ["bbox_symmetry", "exception_non_mirroring"],
        },
        "evidence_path": str(evidence_path),
        "reason": reason,
        "mirror_eval": eval_res,
        "curves": [c.describe() for c in entry.CURVES()],
    }
    evidence_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return result
