"""Native motion review: sampled-pose collision and clearance evidence.

``review_motion(manifest, samples, checks, output_dir)`` evaluates the real
kinematics at every supplied sample and measures the actual transformed native
geometry for every ``a``/``b`` instance pair.  It is deliberately conservative:

* a sample with kinematic issues (for example a clamped joint limit) is never a
  pass for that frame;
* an unknown instance/joint or an impossible measurement is an ``error``, never
  a pass;
* collision/clearance uses ``measure_scene`` on the real shapes, never bounding
  boxes.

Coverage is explicitly ``sampled_poses_only``: no continuous collision claim is
made between samples.  Callers set exact per-pair tolerances, so expected
contacts are not silently suppressed.
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from numbers import Real
from pathlib import Path
from typing import Any

from . import backend

__all__ = ["review_motion", "DEFAULT_MAX_INTERSECTION_VOLUME"]

DEFAULT_MAX_INTERSECTION_VOLUME = 1e-6

_EVIDENCE_SCHEMA = "mechharness.motion_review/v1"

_INTERFERENCE_STATUSES = ("interfering", "touching", "clear")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _finite_number(value: Any, what: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{what} must be a finite number, got {value!r}")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{what} must be finite, got {value!r}")
    return number


def _nonnegative(value: Any, what: str) -> float:
    number = _finite_number(value, what)
    if number < 0.0:
        raise ValueError(f"{what} must be non-negative, got {value!r}")
    return number


def _normalize_samples(samples: Any) -> list[dict[str, Any]]:
    if not isinstance(samples, list) or not samples:
        raise ValueError("review_motion requires a non-empty list of samples")
    normalized: list[dict[str, Any]] = []
    for index, sample in enumerate(samples):
        if not isinstance(sample, dict):
            raise ValueError(f"sample {index} must be a dict with 't' and 'drivers'")
        t = _finite_number(sample["t"], f"sample {index} 't'") if "t" in sample else 0.0
        drivers = sample.get("drivers", {})
        if not isinstance(drivers, dict):
            raise ValueError(f"sample {index} 'drivers' must be a dict")
        normalized_drivers: dict[str, float] = {}
        for joint_id, value in drivers.items():
            normalized_drivers[str(joint_id)] = _finite_number(
                value, f"sample {index} driver {joint_id!r}"
            )
        normalized.append({"t": t, "drivers": normalized_drivers})
    return normalized


def _normalize_checks(checks: Any) -> list[dict[str, Any]]:
    if not isinstance(checks, list) or not checks:
        raise ValueError("review_motion requires a non-empty list of checks")
    normalized: list[dict[str, Any]] = []
    for index, check in enumerate(checks):
        if not isinstance(check, dict):
            raise ValueError(f"check {index} must be a dict")
        a = check.get("a")
        b = check.get("b")
        if not isinstance(a, str) or not a:
            raise ValueError(f"check {index} 'a' must be a non-empty instance id")
        if not isinstance(b, str) or not b:
            raise ValueError(f"check {index} 'b' must be a non-empty instance id")
        entry: dict[str, Any] = {
            "a": a,
            "b": b,
            "min_distance": None,
            "max_intersection_volume": DEFAULT_MAX_INTERSECTION_VOLUME,
        }
        if "min_distance" in check:
            entry["min_distance"] = _nonnegative(check["min_distance"], f"check {index} 'min_distance'")
        if "max_intersection_volume" in check:
            entry["max_intersection_volume"] = _nonnegative(
                check["max_intersection_volume"], f"check {index} 'max_intersection_volume'"
            )
        normalized.append(entry)
    return normalized


def _error_info(exc: Exception) -> dict[str, str]:
    return {"type": type(exc).__name__, "message": str(exc)}


def _record_failure(
    first_failures: list[dict[str, Any]], frame: dict[str, Any], pair: dict[str, Any]
) -> None:
    if len(first_failures) >= 10:
        return
    reasons = list(pair.get("failed_checks") or [])
    if pair.get("status") == "error":
        error = pair.get("error") or {}
        reasons.append(f"error:{error.get('type', 'unknown')}")
    first_failures.append(
        {
            "t": frame["t"],
            "drivers": frame["drivers"],
            "a": pair["a"],
            "b": pair["b"],
            "status": pair["status"],
            "reasons": reasons,
            "distance": pair.get("distance"),
            "intersection_volume": pair.get("intersection_volume"),
        }
    )


def _error_pair(index: int, check: dict[str, Any], exc: Exception) -> dict[str, Any]:
    return {
        "index": index,
        "a": check["a"],
        "b": check["b"],
        "status": "error",
        "distance": None,
        "intersection_volume": None,
        "min_distance": check["min_distance"],
        "max_intersection_volume": check["max_intersection_volume"],
        "failed_checks": [],
        "issues": [],
        "error": _error_info(exc),
    }


def _track_minmax(
    min_distances: dict[str, float],
    max_intersection_volumes: dict[str, float],
    check: dict[str, Any],
    pair: dict[str, Any],
) -> None:
    key = f"{check['a']}|{check['b']}"
    distance = pair.get("distance")
    volume = pair.get("intersection_volume")
    if distance is not None:
        min_distances[key] = (
            distance if key not in min_distances else min(min_distances[key], float(distance))
        )
    if volume is not None:
        max_intersection_volumes[key] = (
            volume
            if key not in max_intersection_volumes
            else max(max_intersection_volumes[key], float(volume))
        )


def _validate_measurement(measurement: Any, what: str) -> None:
    """Require a complete, finite interference measurement.

    An unsupported measurement type/status or a missing/non-finite distance or
    intersection volume is an error -- it must never be reported as a pass.
    """
    if not isinstance(measurement, dict):
        raise ValueError(f"{what} must be a dict, got {type(measurement).__name__}")
    if measurement.get("type") != "interference":
        raise ValueError(f"{what} type must be 'interference', got {measurement.get('type')!r}")
    status = measurement.get("status")
    if status not in _INTERFERENCE_STATUSES:
        raise ValueError(f"{what} status must be one of {_INTERFERENCE_STATUSES}, got {status!r}")
    _nonnegative(measurement.get("distance"), f"{what} 'distance'")
    _nonnegative(measurement.get("intersection_volume"), f"{what} 'intersection_volume'")


def _frame_status(frame: dict[str, Any]) -> str:
    if frame.get("error"):
        return "error"
    statuses = [pair.get("status") for pair in frame.get("pairs", [])]
    if not statuses:
        return "pass"
    if "error" in statuses:
        return "error"
    if "fail" in statuses:
        return "fail"
    return "pass"


def _overall_status(frames: list[dict[str, Any]]) -> str:
    status = "pass"
    for frame in frames:
        if frame["status"] == "error":
            status = "error"
            break
        for pair in frame["pairs"]:
            if pair["status"] == "error":
                return "error"
            if pair["status"] == "fail":
                status = "fail"
    return status


def review_motion(
    manifest: dict[str, Any],
    samples: list[dict[str, Any]],
    checks: list[dict[str, Any]],
    output_dir: str | Path,
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Review sampled poses against per-pair native clearance/collision thresholds.

    Returns a compact status/summary plus an evidence path; the complete
    per-frame/per-pair evidence is also written to ``output_dir``.  An optional
    ``context`` dict (for example revision provenance) is persisted verbatim in
    the evidence JSON.
    """
    if not isinstance(manifest, dict):
        raise ValueError("manifest must be a dict")
    if context is not None and not isinstance(context, dict):
        raise ValueError("context must be a dict")
    samples = _normalize_samples(samples)
    checks = _normalize_checks(checks)
    # A review sample overrides the project's saved starting pose. Preserve
    # unspecified inputs so a partial driver request cannot silently reset
    # other joints to zero while checking an assembly.
    defaults = manifest.get("drivers") or {}
    if not isinstance(defaults, dict):
        raise ValueError("manifest drivers must be a dict")
    defaults = {str(k): _finite_number(v, f"default driver {k!r}") for k, v in defaults.items()}
    for sample in samples:
        sample["requested_drivers"] = dict(sample["drivers"])
        sample["drivers"] = {**defaults, **sample["drivers"]}

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    frames: list[dict[str, Any]] = []
    first_failures: list[dict[str, Any]] = []
    min_distances: dict[str, float] = {}
    max_intersection_volumes: dict[str, float] = {}
    measured_count = 0
    issue_count = 0

    for sample_index, sample in enumerate(samples):
        frame: dict[str, Any] = {
            "index": sample_index,
            "t": sample["t"],
            "drivers": sample["drivers"],
            "status": "pass",
            "coordinates": None,
            "issues": [],
            "error": None,
            "pairs": [],
        }

        try:
            evaluated = backend.evaluate(manifest, sample["drivers"])
        except Exception as exc:  # noqa: BLE001 - structural/motion errors become evidence
            frame["status"] = "error"
            frame["error"] = _error_info(exc)
            for check_index, check in enumerate(checks):
                pair = _error_pair(check_index, check, exc)
                frame["pairs"].append(pair)
                _record_failure(first_failures, frame, pair)
            frames.append(frame)
            continue

        frame["coordinates"] = evaluated["coordinates"]
        frame["issues"] = list(evaluated["issues"])
        issue_count += len(frame["issues"])

        for check_index, check in enumerate(checks):
            pair: dict[str, Any] = {
                "index": check_index,
                "a": check["a"],
                "b": check["b"],
                "status": "pass",
                "distance": None,
                "intersection_volume": None,
                "min_distance": check["min_distance"],
                "max_intersection_volume": check["max_intersection_volume"],
                "failed_checks": [],
                "issues": frame["issues"],
                "error": None,
            }
            try:
                measurement = backend.measure_scene(
                    manifest,
                    {"type": "interference", "a": check["a"], "b": check["b"]},
                    sample["drivers"],
                )
                _validate_measurement(measurement, f"check {check_index}")
            except Exception as exc:  # noqa: BLE001 - unknown reference/measurement is an error
                pair["status"] = "error"
                pair["error"] = _error_info(exc)
                frame["pairs"].append(pair)
                _record_failure(first_failures, frame, pair)
                continue

            pair["distance"] = measurement.get("distance")
            pair["intersection_volume"] = measurement.get("intersection_volume")
            _track_minmax(min_distances, max_intersection_volumes, check, pair)
            measured_count += 1

            reasons: list[str] = []
            if frame["issues"]:
                reasons.append("kinematic_issue")
            max_volume = check["max_intersection_volume"]
            if (
                max_volume is not None
                and pair["intersection_volume"] is not None
                and float(pair["intersection_volume"]) > float(max_volume)
            ):
                reasons.append("intersection_volume")
            min_distance = check["min_distance"]
            if (
                min_distance is not None
                and pair["distance"] is not None
                and float(pair["distance"]) < float(min_distance)
            ):
                reasons.append("min_distance")
            pair["failed_checks"] = reasons
            if reasons:
                pair["status"] = "fail"

            frame["pairs"].append(pair)
            if pair["status"] != "pass":
                _record_failure(first_failures, frame, pair)

        frame["status"] = _frame_status(frame)
        frames.append(frame)

    status = _overall_status(frames)
    summary = {
        "status": status,
        "checked_count": len(samples) * len(checks),
        "measured_count": measured_count,
        "sample_count": len(samples),
        "check_count": len(checks),
        "issue_count": issue_count,
        "coverage": "sampled_poses_only",
        "continuous_collision_check": "not_claimed",
        "first_failures": first_failures,
        "failing_times": [entry["t"] for entry in first_failures],
        "failing_drivers": [entry["drivers"] for entry in first_failures],
        "failing_pairs": [[entry["a"], entry["b"]] for entry in first_failures],
        "minimum_distances": min_distances,
        "maximum_intersection_volumes": max_intersection_volumes,
    }

    evidence = {
        "schema": _EVIDENCE_SCHEMA,
        "created_at": _now(),
        "coverage": "sampled_poses_only",
        "samples": samples,
        "checks": checks,
        "frames": frames,
        "summary": summary,
    }
    if context is not None:
        evidence["context"] = context
    evidence_path = output_dir / "review-evidence.json"
    evidence_path.write_text(json.dumps(evidence, indent=2, ensure_ascii=False), encoding="utf-8")

    return {
        "ok": True,
        "status": status,
        "coverage": "sampled_poses_only",
        "continuous_collision_check": "not_claimed",
        "summary": summary,
        "evidence_path": str(evidence_path),
        "sample_count": len(samples),
        "check_count": len(checks),
        "frames": frames,
    }
