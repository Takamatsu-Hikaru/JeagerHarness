"""Nominal and negative-control verification checks for reversible_dock."""

from __future__ import annotations

import argparse
import json
from itertools import combinations
from pathlib import Path

from mechharness import backend, kinematics, modes
from mechharness.swept_clearance import review_swept_clearance


SEATS = ["seat_0", "seat_1", "seat_2"]
NOMINAL = (
    "assemble",
    "disassemble",
    "seated_datum",
    "released_withdrawal_probe",
    "clear_removed_end",
    "assembly_state_boundary",
    "disassembly_state_boundary",
)
# Each negative control must fail for exactly this reason. A fail caused by
# anything else (another pair, a joint limit, an unproved interval) is
# incidental and does not count as the control demonstrating its point.
NEGATIVE_CONTROLS = {
    "premature_insertion": {"status": "fail", "reason": "solid_overlap", "pair": ["tongue", "gate"]},
    "partly_seated_gate_closure": {"status": "fail", "reason": "solid_overlap", "pair": ["tongue", "gate"]},
    "off_seat_datum": {"status": "fail", "reason": "mate_position_error", "mates": SEATS},
    "locked_withdrawal_probe": {"status": "fail", "reason": "solid_overlap", "pair": ["tongue", "gate"]},
}
CASES = {
    "nominal": {"params": {}, "expected": "pass", "reason": None},
    "premature_insertion": {
        "params": {},
        "expected": "fail",
        "reason": "solid_overlap",
        "pair": ["tongue", "gate"],
    },
    "partly_seated_gate_closure": {
        "params": {},
        "expected": "fail",
        "reason": "solid_overlap",
        "pair": ["tongue", "gate"],
    },
    "off_seat_datum": {
        "params": {},
        "expected": "fail",
        "reason": "mate_position_error",
        "mates": SEATS,
    },
    "locked_withdrawal_probe": {
        "params": {},
        "expected": "fail",
        "reason": "solid_overlap",
        "pair": ["tongue", "gate"],
    },
}
COVERAGE = {
    "retention": "nominal rigid obstruction along the declared single extraction axis",
    "actuation": "explicit gate-lift and tongue slide, fixed-orientation nominal guides",
    "proof": "piecewise linear joint-driver separation for three named B-rep pairs",
    "spring_force_wear_transverse_extraction": "not_checked",
    "supporting_hardware_manufacturing": "not_checked",
}


def route(*poses):
    return [{"t": n, "drivers": {"slide": slide, "lift": lift}} for n, (slide, lift) in enumerate(poses)]


def _swept_observation(report, declared):
    """Every collision witness must be a positive-volume overlap of the declared pair."""
    observed = {"status": report["status"], "reason": report["summary"].get("reason")}
    if "joint_limit_witness" in report["summary"]:
        return {**observed, "joint_limit_witness": report["summary"]["joint_limit_witness"]}, False
    if not report.get("report_path"):
        return observed, False
    data = json.loads(Path(report["report_path"]).read_text(encoding="utf-8"))
    allowed = {(c["a"], c["b"]): c["max_intersection_volume"] for c in data["checks"]}
    witnesses = [
        {
            "a": w["a"],
            "b": w["b"],
            "overlap_mm3": w["overlap_mm3"],
            "time_s": w.get("midpoint_s", w.get("keyframe_s")),
        }
        for w in data["witnesses"]
    ]
    observed["witnesses"] = witnesses
    matched = (
        report["status"] == "fail"
        and bool(witnesses)
        and all(
            sorted((w["a"], w["b"])) == sorted(declared["pair"])
            and w["overlap_mm3"] > allowed.get((w["a"], w["b"]), allowed.get((w["b"], w["a"]), 0.0))
            for w in witnesses
        )
    )
    return observed, matched


def _mate_observation(report, declared):
    """The declared seat mates, and only those, must miss on position with kinematics clean."""
    failing = [m for m in report["mates"] if m["status"] != "pass"]
    observed = {
        "status": report["status"],
        "issues": report["issues"],
        "failing_mates": [
            {key: m[key] for key in ("mate", "position_error_mm", "axis_error_deg")}
            for m in failing
        ],
    }
    matched = (
        report["status"] == "fail"
        and not report["issues"]
        and sorted(m["mate"] for m in failing) == sorted(declared["mates"])
        and all(
            m["position_error_mm"] > m["tolerance"]["position"]
            and m["axis_error_deg"] <= m["tolerance"]["axis_deg"]
            for m in failing
        )
    )
    return observed, matched


def _mode_end(report):
    if report["status"] == "pass":
        return "pass"
    if report["status"] == "not_checked" and not report["mates"] and not report["issues"]:
        return "unmeasured"
    return "fail"


def _worst(statuses):
    return next((s for s in ("error", "fail", "not_checked") if s in statuses), "pass")


def run(
    case_name: str,
    output_dir: str | Path,
    *,
    keep_evidence: bool = True,
    source: str | Path | None = None,
    scene: dict | None = None,
) -> dict:
    """Execute one declared case of reversible_dock and return the unified envelope."""
    if case_name not in CASES:
        raise ValueError(f"Unknown case {case_name!r}; expected one of {tuple(CASES)}")
    declared = CASES[case_name]
    case_dir = Path(output_dir).resolve()
    case_dir.mkdir(parents=True, exist_ok=True)
    if scene is None:
        src = Path(source) if source else Path(__file__).resolve().with_name("entry.py")
        scene = backend.build_scene(src, case_dir / "native")

    checks = [{"a": a, "b": b, "min_distance": 0.05} for a, b in combinations(("housing", "tongue", "gate"), 2)]
    latch_pair = [{"a": "tongue", "b": "gate", "min_distance": 0}]

    def sweep(label, inputs, pairs=checks):
        return review_swept_clearance(scene, {"inputs": inputs, "checks": pairs}, case_dir / label)

    if case_name == "nominal":
        mode_index = modes.validate_modes(scene)
        path = ((-20, 0), (-20, 6), (0, 6), (0, 0))
        insertion, removal = route(*path), route(*reversed(path))
        assembled = sweep("assembled", insertion)
        disassembled = sweep("disassembled", removal)
        released_probe = sweep("released-extraction", route((0, 6), (-1, 6)), latch_pair)
        locked = modes.check_mates(scene, "locked", {"slide": 0, "lift": 0})
        removed = backend.measure_scene(scene, {"type": "bounds", "part": "tongue"}, insertion[0]["drivers"])
        housing = backend.measure_scene(scene, {"type": "bounds", "part": "housing"})
        removal_gap = housing["bounds"]["min"][0] - removed["bounds"]["max"][0]
        transitions = {}
        for name, steps in (("assemble", insertion), ("disassemble", removal)):
            definition = mode_index["transitions"][name]
            start, finish = steps[0], steps[-1]
            a = modes.check_mates(scene, definition["from"], start["drivers"])
            b = modes.check_mates(scene, definition["to"], finish["drivers"])
            driver_states_match = (
                start["drivers"] == mode_index["modes"][definition["from"]]["drivers"]
                and finish["drivers"] == mode_index["modes"][definition["to"]]["drivers"]
            )
            event = finish if name == "assemble" else steps[1]
            _, transforms, limits = kinematics.solve(scene, event["drivers"])
            gate_clear = event["drivers"]["lift"] == (0 if name == "assemble" else 6)
            tongue_at_datum = event["drivers"]["slide"] == 0
            ends = {definition["from"]: _mode_end(a), definition["to"]: _mode_end(b)}
            measured = "pass" in ends.values() and "fail" not in ends.values()
            transitions[name] = {
                "start": a,
                "finish": b,
                "unmeasured_modes": sorted(mode for mode, verdict in ends.items() if verdict == "unmeasured"),
                "status": (
                    "pass"
                    if measured and driver_states_match and gate_clear and tongue_at_datum and not limits
                    else "fail"
                ),
                "event": {
                    "time": event["t"],
                    "drivers": event["drivers"],
                    **definition["steps"][0],
                    "poses_at_event": {part: transforms[part] for part in ("tongue", "gate")},
                },
            }
        nominal = {
            "assemble": assembled["status"],
            "disassemble": disassembled["status"],
            "seated_datum": locked["status"],
            "released_withdrawal_probe": released_probe["status"],
            "clear_removed_end": "pass" if removal_gap > 0 else "fail",
            "assembly_state_boundary": transitions["assemble"]["status"],
            "disassembly_state_boundary": transitions["disassemble"]["status"],
        }
        status = _worst(list(nominal.values()))
        result = {
            "ok": status != "error",
            "status": status,
            "coverage": COVERAGE,
            "evidence_path": None,
            "reason": None if status == "pass" else "nominal_check_failed",
            "expected": "pass",
            "matches_expected": status == "pass",
            "checks": nominal,
            "install_order": {
                "assemble": ["lift gate", "slide tongue to the declared seated datum", "lower gate into through recess"],
                "disassemble": ["lift gate to release", "withdraw tongue through guide", "return gate"],
            },
            "removed_axial_gap_mm": removal_gap,
            "mode_sequences": transitions,
            "assembly_clearance": assembled,
            "disassembly_clearance": disassembled,
            "released_probe": released_probe,
            "locked_datum": locked,
        }
    else:
        negatives = {
            "premature_insertion": ("blocked_insertion", lambda: sweep("blocked-insertion", route((-20, 0), (0, 0)))),
            "partly_seated_gate_closure": ("blocked_gate", lambda: sweep("blocked-gate", route((-1, 6), (-1, 0)))),
            "off_seat_datum": ("off_seat_datum", lambda: modes.check_mates(scene, "locked", {"slide": -1, "lift": 0})),
            "locked_withdrawal_probe": (
                "locked_probe",
                lambda: sweep("locked-extraction", route((0, 0), (-1, 0)), latch_pair),
            ),
        }
        report_key, runner = negatives[case_name]
        raw = runner()
        judge = _mate_observation if declared["reason"] == "mate_position_error" else _swept_observation
        observed, matched = judge(raw, declared)
        status = raw["status"]
        reason = declared["reason"] if matched else "mismatched_failure"
        result = {
            "ok": status != "error",
            "status": status,
            "coverage": COVERAGE,
            "evidence_path": None,
            "reason": reason,
            "expected": declared,
            "matches_expected": matched,
            "observed": observed,
            "negative_control": {"matched": matched, "other_checks_pass": matched, "observed": observed},
            "report_key": report_key,
            "raw": raw,
        }

    if keep_evidence:
        ev_path = case_dir / "check.json"
        result["evidence_path"] = str(ev_path)
        ev_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return result


def verify(output_dir: Path, cases=None, source=None):
    """Run the requested cases (default: all) and aggregate the report (compatibility helper)."""
    selected = tuple(CASES if cases is None else cases)
    unknown = set(selected) - set(CASES)
    if not selected or unknown:
        raise ValueError(f"unknown reversible-dock cases {sorted(unknown)}; expected some of {tuple(CASES)}")
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    src = Path(source) if source else Path(__file__).resolve().with_name("entry.py")
    scene = backend.build_scene(src, output_dir / "native")

    report = {"coverage": COVERAGE}
    results = {}
    for name in selected:
        row = run(name, output_dir / name, keep_evidence=True, source=src, scene=scene)
        results[name] = row
        if name == "nominal":
            for key in (
                "install_order",
                "removed_axial_gap_mm",
                "mode_sequences",
                "assembly_clearance",
                "disassembly_clearance",
                "released_probe",
                "locked_datum",
            ):
                report[key] = row[key]
        else:
            report[row["report_key"]] = row["raw"]

    matches = all(row["matches_expected"] for row in results.values())
    report.update({
        "status": "pass" if matches else "fail",
        "case_status": _worst([row["status"] for row in results.values()]),
        "matches_expected": matches,
        "cases": results,
        "demonstrated": {
            **results.get("nominal", {}).get("checks", {}),
            **{name: results[name]["status"] for name in NEGATIVE_CONTROLS if name in results},
        },
        "expected": {name: row["expected"] for name, row in results.items()},
    })
    (output_dir / "verification.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--case",
        action="append",
        choices=tuple(CASES),
        help="limit to one or more cases (default: all)",
    )
    arguments = parser.parse_args()
    output = arguments.output.resolve()
    report = verify(output, arguments.case)
    print(output / "verification.json")
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
