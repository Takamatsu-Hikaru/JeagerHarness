"""Nominal and negative-control acceptance checks for recessed_double_axis."""

from __future__ import annotations

import json
from itertools import combinations
from math import pi
from pathlib import Path

from mechharness import backend
from mechharness.pin_fit import review_pin_fit
from mechharness.trajectory_review import review_trajectory


PARTS = ("fixed_frame", "vertical_pin", "pivot", "horizontal_pin", "arm_socket")
# The withdrawn trunnion must fail only because the pivot's bore loses its
# engaged band; every other check of that case is expected to pass.
NEGATIVE_CONTROLS = {
    "bad": {
        "status": "fail",
        "check": "horizontal",
        "support": "pivot",
        "reasons": ["insufficient_engaged_support_bands"],
    },
}
CASES = {
    "nominal": {
        "params": {},
        "expected": "pass",
        "reason": None,
    },
    "bad": {
        "params": {"horizontal_withdrawal_mm": 4.0},
        "expected": "fail",
        "reason": "insufficient_engaged_support_bands",
        "check": "horizontal",
        "support": "pivot",
        "reasons": ["insufficient_engaged_support_bands"],
    },
}
SAMPLES = [
    {"t": 0.0, "drivers": {"sweep": 0.0, "fold": 0.0}},
    {"t": 0.5, "drivers": {"sweep": pi / 3, "fold": 0.0}},
    {"t": 1.0, "drivers": {"sweep": pi / 3, "fold": pi / 2}},
]


def pin_specs(*, clearance=0.15, ear_minimum=1.4, socket_minimum=3.8):
    return {
        "vertical": {
            "joint": "sweep",
            "samples": SAMPLES,
            "pin": {"instance": "vertical_pin", "radius_mm": 1.8, "radius_tolerance_mm": 0.02},
            "supports": [
                {
                    "instance": "fixed_frame",
                    "radius_mm": 1.8 + clearance,
                    "min_bands": 2,
                    "min_each_band_mm": ear_minimum,
                    "radius_tolerance_mm": 0.02,
                },
                {
                    "instance": "pivot",
                    "radius_mm": 1.8 + clearance,
                    "min_each_band_mm": 6.3,
                    "radius_tolerance_mm": 0.02,
                },
            ],
            "tolerances": {"min_radial_clearance_mm": clearance - 0.04},
        },
        "horizontal": {
            "joint": "fold",
            "samples": SAMPLES,
            "pin": {"instance": "horizontal_pin", "radius_mm": 1.4, "radius_tolerance_mm": 0.02},
            "supports": [
                {
                    "instance": "pivot",
                    "radius_mm": 1.4 + clearance,
                    "min_each_band_mm": 4.2,
                    "radius_tolerance_mm": 0.02,
                },
                {
                    "instance": "arm_socket",
                    "radius_mm": 1.4 + clearance,
                    "min_each_band_mm": socket_minimum,
                    "radius_tolerance_mm": 0.02,
                },
            ],
            "tolerances": {"min_radial_clearance_mm": clearance - 0.04},
        },
    }


def trajectory_spec():
    return {
        "inputs": SAMPLES,
        "checks": [{"a": a, "b": b} for a, b in combinations(PARTS, 2)],
        "transition_id": "deploy",
        "options": {"near_clearance_mm": 0},
    }


def _worst(statuses) -> str:
    statuses = list(statuses)
    return next((s for s in ("error", "fail", "not_checked") if s in statuses), "pass")


def _pin_fit_negative(report: dict, declared: dict) -> dict:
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
        "    spec = spec_from_file_location('_mechlib_recessed_case_entry', _ENTRY)\n"
        "    mod = module_from_spec(spec)\n"
        "    spec.loader.exec_module(mod)\n"
        "    return mod.build_parts(**_PARAMS)\n",
        encoding="utf-8",
    )
    return source


def run(case_name: str, output_dir: str | Path, *, keep_evidence: bool = True) -> dict:
    """Execute one declared case of recessed_double_axis and return the unified envelope."""
    if case_name not in CASES:
        raise ValueError(f"Unknown case {case_name!r}; expected one of {tuple(CASES)}")
    declared = CASES[case_name]
    case_dir = Path(output_dir).resolve()
    case_dir.mkdir(parents=True, exist_ok=True)
    entry_path = Path(__file__).resolve().with_name("entry.py")
    source = _write_case_source(entry_path, declared.get("params") or {}, case_dir)

    scene = backend.build_scene(source, case_dir / "native")
    motion = trajectory_spec()
    axes = {key: review_pin_fit(scene, check) for key, check in pin_specs().items()}
    trajectory = review_trajectory(
        scene,
        motion["inputs"],
        motion["checks"],
        case_dir,
        options=motion["options"],
        transition_id=motion["transition_id"],
    )

    vertical_summary = {"status": axes["vertical"]["status"], "summary": axes["vertical"]["summary"]}
    horizontal_summary = {"status": axes["horizontal"]["status"], "summary": axes["horizontal"]["summary"]}
    trajectory_summary = {"status": trajectory["status"], "coverage": trajectory["coverage"]}
    status = _worst([vertical_summary["status"], horizontal_summary["status"], trajectory_summary["status"]])

    reason = None
    negative_control = None
    if declared["expected"] == "fail":
        target_key = declared["check"]
        negative = _pin_fit_negative(axes[target_key], declared)
        others = [
            row["status"]
            for key, row in (
                ("vertical", vertical_summary),
                ("horizontal", horizontal_summary),
                ("trajectory", trajectory_summary),
            )
            if key != target_key
        ]
        other_ok = _worst(others) == "pass"
        negative_control = {**negative, "other_checks_pass": other_ok}
        if negative["matched"] and other_ok:
            reason = declared["reason"]
        elif negative["matched"] and not other_ok:
            reason = "incidental_failure"
        else:
            observed_reasons = sorted({r for row in negative["failing_rows"] for r in row["reasons"]})
            reason = ",".join(observed_reasons) if observed_reasons else (
                "unexpected_pass" if status == "pass" else "unexpected_failure"
            )
    elif status != "pass":
        reason = "nominal_check_failed"

    result = {
        "ok": status != "error",
        "status": status,
        "coverage": {
            "vertical": axes["vertical"].get("coverage"),
            "horizontal": axes["horizontal"].get("coverage"),
            "trajectory": trajectory.get("coverage"),
        },
        "evidence_path": None,
        "reason": reason,
        "vertical": vertical_summary,
        "horizontal": horizontal_summary,
        "trajectory": trajectory_summary,
    }
    if negative_control is not None:
        result["negative_control"] = negative_control
    if keep_evidence:
        ev_path = case_dir / "check.json"
        result["evidence_path"] = str(ev_path)
        ev_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return result
