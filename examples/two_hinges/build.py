"""Two captured hinges instantiated at different positions and axes, then merged."""

from __future__ import annotations

import argparse
import json
import math
from itertools import combinations
from pathlib import Path

from mechharness.mechanism_library import instantiate, merge
from mechharness.runtime import Runtime


def build() -> dict:
    """Build a scene containing two independently posed captured hinges."""
    left = instantiate(
        "native.captured-hinge",
        prefix="left_",
        at_port={
            "port": "axis",
            "position": [0.0, 0.0, 0.0],
            "axis": [0.0, 0.0, 1.0],
            "ref": [1.0, 0.0, 0.0],
        },
    )
    right = instantiate(
        "native.captured-hinge",
        prefix="right_",
        at_port={
            "port": "axis",
            "position": [40.0, 0.0, 0.0],
            "axis": [1.0, 0.0, 0.0],
            "ref": [0.0, 1.0, 0.0],
        },
    )
    return merge(left, right)


def build_conflicting() -> dict:
    """Negative control: two hinges sharing the same prefix must fail merge()."""
    first = instantiate(
        "native.captured-hinge",
        prefix="dup_",
        at_port={
            "port": "axis",
            "position": [0.0, 0.0, 0.0],
            "axis": [0.0, 0.0, 1.0],
            "ref": [1.0, 0.0, 0.0],
        },
    )
    second = instantiate(
        "native.captured-hinge",
        prefix="dup_",
        at_port={
            "port": "axis",
            "position": [40.0, 0.0, 0.0],
            "axis": [1.0, 0.0, 0.0],
            "ref": [0.0, 1.0, 0.0],
        },
    )
    return merge(first, second)


def verify(output_dir: str | Path) -> dict:
    """Build the two-hinges scene via Runtime and verify pin_fit + trajectory for both hinges."""
    root = Path(output_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    runtime = Runtime(root / "workbench")
    runtime.project("create", name="Two hinges reuse verification", project_id="two_hinges")
    built = runtime.build("two_hinges", str(Path(__file__).resolve()))
    revision = built["revision"]

    hinges = {}
    for prefix in ("left_", "right_"):
        other = "right_" if prefix == "left_" else "left_"
        fold = f"{prefix}fold"
        other_fold = f"{other}fold"
        samples = [
            {"t": step / 4, "drivers": {fold: step * math.pi / 8, other_fold: 0.0}}
            for step in range(5)
        ]
        pin_spec = {
            "joint": fold,
            "pin": {"instance": f"{prefix}pin", "radius_mm": 2.0},
            "supports": [
                {"instance": f"{prefix}fork", "radius_mm": 2.15, "min_bands": 2, "min_each_band_mm": 2.5},
                {"instance": f"{prefix}leaf", "radius_mm": 2.15, "min_each_band_mm": 5.0},
            ],
            "tolerances": {"min_radial_clearance_mm": 0.10},
            "samples": samples,
        }
        pin_fit = runtime.engineering("pin_fit", pin_spec, "two_hinges", revision)
        own_parts = [f"{prefix}{name}" for name in ("fork", "leaf", "pin", "keeper")]
        pair_checks = [{"a": a, "b": b} for a, b in combinations(own_parts, 2)]
        pair_checks.append({"a": f"{prefix}leaf", "b": f"{other}fork"})
        pair_checks.append({"a": f"{prefix}leaf", "b": f"{other}leaf"})
        traj_spec = {
            "inputs": [
                {"t": 0.0, "drivers": {fold: 0.0, other_fold: 0.0}},
                {"t": 1.0, "drivers": {fold: math.pi / 2, other_fold: 0.0}},
            ],
            "checks": pair_checks,
            "transition_id": f"{prefix}unfold",
            "options": {"near_clearance_mm": 0},
        }
        trajectory = runtime.engineering("trajectory", traj_spec, "two_hinges", revision)
        hinges[prefix.rstrip("_")] = {"pin_fit": pin_fit, "trajectory": trajectory}

    conflict_error = None
    try:
        build_conflicting()
    except ValueError as exc:
        conflict_error = str(exc)

    positive_ok = all(
        hinges[side][check]["status"] == "pass"
        for side in ("left", "right")
        for check in ("pin_fit", "trajectory")
    )
    negative_ok = conflict_error is not None and "dup_fork" in conflict_error
    report = {
        "status": "pass" if positive_ok and negative_ok else "fail",
        "build": built,
        "hinges": hinges,
        "conflict_negative": {
            "raised": conflict_error is not None,
            "error": conflict_error,
        },
    }
    report_path = root / "verification.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = verify(args.output)
    print(json.dumps({
        "status": report["status"],
        "left_pin_fit": report["hinges"]["left"]["pin_fit"]["status"],
        "left_trajectory": report["hinges"]["left"]["trajectory"]["status"],
        "right_pin_fit": report["hinges"]["right"]["pin_fit"]["status"],
        "right_trajectory": report["hinges"]["right"]["trajectory"]["status"],
        "conflict_negative": report["conflict_negative"],
    }, indent=2, ensure_ascii=False))
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
