"""Nominal and negative-control verification checks for captured_hinge."""

from __future__ import annotations

import hashlib
import json
import math
import sys
from importlib.util import module_from_spec, spec_from_file_location
from itertools import combinations
from pathlib import Path

from mechharness import backend, modes
from mechharness.motion_review import review_motion
from mechharness.pin_fit import review_pin_fit


CASES = {
    "nominal": {
        "params": {},
        "expected": "pass",
        "reason": None,
    },
    "bad": {
        "params": {"pin_axial_shift_mm": 4.0, "pin_head": False},
        "expected": "fail",
        "reason": "insufficient_engaged_support_bands",
        "check": "pin_fit",
        "support": "fork",
        "reasons": ["insufficient_engaged_support_bands"],
    },
}


def _worst(statuses) -> str:
    statuses = list(statuses)
    return next((s for s in ("error", "fail", "not_checked") if s in statuses), "pass")


def _pin_fit_negative(report: dict, declared: dict) -> dict:
    """Return what failed and whether it is exactly the declared support loss."""
    expected_reasons = declared.get("reasons") or [declared["reason"]]
    failing = [row for row in report["results"] if row["status"] != "pass"]
    observed = sorted({(row["support"], row["status"], tuple(row.get("reasons", ()))) for row in failing})
    matched = (
        report["status"] == declared["expected"]
        and bool(failing)
        and all(
            row["support"] == declared["support"]
            and row["status"] == declared["expected"]
            and row.get("reasons") == expected_reasons
            for row in failing
        )
    )
    return {
        "matched": matched,
        "failing_rows": [
            {"support": support, "status": status, "reasons": list(reasons)}
            for support, status, reasons in observed
        ],
    }


def _write_case_source(entry_path: Path, params: dict, case_dir: Path) -> Path:
    if not params:
        return entry_path
    source = case_dir / "case_scene.py"
    source.write_text(
        "from importlib.util import module_from_spec, spec_from_file_location\n"
        "from pathlib import Path\n\n"
        f"_ENTRY = Path({str(entry_path)!r})\n"
        f"_PARAMS = {params!r}\n\n"
        "def build():\n"
        "    spec = spec_from_file_location('_mechlib_hinge_case_entry', _ENTRY)\n"
        "    mod = module_from_spec(spec)\n"
        "    spec.loader.exec_module(mod)\n"
        "    return mod.build_parts(**_PARAMS)\n",
        encoding="utf-8",
    )
    return source


def run(case_name: str, output_dir: str | Path, *, render: bool = False, keep_evidence: bool = True) -> dict:
    """Execute one declared case of captured_hinge and return the unified envelope."""
    if case_name not in CASES:
        raise ValueError(f"Unknown case {case_name!r}; expected one of {tuple(CASES)}")
    declared = CASES[case_name]
    case_dir = Path(output_dir).resolve()
    case_dir.mkdir(parents=True, exist_ok=True)
    entry_path = Path(__file__).resolve().with_name("entry.py")
    source = _write_case_source(entry_path, declared.get("params") or {}, case_dir)

    scene = backend.build_scene(source, case_dir / "geometry")
    samples = [
        {"t": fraction / 4, "drivers": {"fold": fraction * math.pi / 8}}
        for fraction in range(5)
    ]
    fit = review_pin_fit(scene, {
        "joint": "fold",
        "pin": {"instance": "pin", "radius_mm": 2.0},
        "supports": [
            {"instance": "fork", "radius_mm": 2.15, "min_bands": 2, "min_each_band_mm": 2.5},
            {"instance": "leaf", "radius_mm": 2.15, "min_each_band_mm": 5.0},
        ],
        "tolerances": {"min_radial_clearance_mm": 0.10},
        "samples": samples,
    })
    mates = {state: modes.check_mates(scene, state) for state in ("closed", "open")}
    pair_checks = [
        {"a": first, "b": second}
        for first, second in combinations(("fork", "leaf", "pin", "keeper"), 2)
    ]
    motion = review_motion(scene, samples, pair_checks, case_dir / "motion")
    if not keep_evidence:
        motion.pop("evidence_path", None)

    statuses = [fit["status"], motion["status"], *(report["status"] for report in mates.values())]
    status = _worst(statuses)
    coverage = {
        "pin_fit": fit.get("coverage"),
        "motion": motion.get("coverage", "sampled_poses_only"),
        "modes": sorted(mates),
    }

    reason = None
    negative_control = None
    if declared["expected"] == "fail":
        negative = _pin_fit_negative(fit, declared)
        others = [motion["status"], *(mate["status"] for mate in mates.values())]
        other_ok = _worst(others) == "pass"
        negative_control = {**negative, "other_checks_pass": other_ok}
        if negative["matched"] and other_ok:
            reason = declared["reason"]
        elif negative["matched"] and not other_ok:
            reason = "incidental_failure"
        else:
            observed_reasons = sorted({r for row in negative["failing_rows"] for r in row["reasons"]})
            reason = ",".join(observed_reasons) if observed_reasons else ("unexpected_pass" if status == "pass" else "unexpected_failure")
    elif status != "pass":
        first_issue = (fit.get("summary") or {}).get("first_issue") or {}
        observed_reasons = first_issue.get("reasons") or []
        reason = ",".join(observed_reasons) if observed_reasons else "nominal_check_failed"

    result = {
        "ok": status != "error",
        "status": status,
        "coverage": coverage,
        "evidence_path": None,
        "reason": reason,
        "pin_fit": fit,
        "mode_mates": mates,
        "motion": motion,
    }
    if negative_control is not None:
        result["negative_control"] = negative_control
    if keep_evidence:
        fit_path = case_dir / "pin-fit.json"
        fit_path.write_text(json.dumps(fit, indent=2), encoding="utf-8")
        result["pin_fit_evidence_path"] = str(fit_path)
        ev_path = case_dir / "check.json"
        result["evidence_path"] = str(ev_path)
        ev_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    if render:
        result["renders"] = {
            state: backend.render_scene(
                scene, case_dir / f"{state}.png", pose["drivers"], view="iso", highlight=["pin", "keeper"]
            )
            for state, pose in zip(("closed", "open"), (samples[0], samples[-1]))
        }
    return result
