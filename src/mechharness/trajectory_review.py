"""Review a supplied piecewise-linear driver path with native CAD geometry.

Every commanded interval gets a midpoint, then time, resolved joint motion and
sampled clearance control further subdivision. A pass applies to sampled poses.
The checker does not plan a path, solve changing attachment constraints, or
prove continuous clearance between samples.
"""

from __future__ import annotations

from bisect import bisect_left
from collections import deque
import json
import math
from pathlib import Path
from typing import Any

from . import backend, kinematics, modes
from .motion_review import _finite_number, _normalize_checks, _normalize_samples


_DEFAULTS = {
    "max_time_step": .125,
    "max_angle_step_deg": 10.0,
    "max_linear_step_mm": 5.0,
    "near_clearance_mm": 1.0,
    "near_time_step": .02,
    "max_samples": 513,
    "observed_linear_tolerance_mm": .05,
    "observed_angle_tolerance_deg": .05,
}
_MATRIX_TOLERANCE = 1e-6


def _options(options: dict[str, Any] | None) -> dict[str, Any]:
    if options is None:
        return dict(_DEFAULTS)
    if not isinstance(options, dict) or options.keys() - _DEFAULTS.keys():
        raise ValueError(f"trajectory options must use keys from {tuple(_DEFAULTS)}")
    result = {**_DEFAULTS, **options}
    budget = result["max_samples"]
    if type(budget) is not int or budget < 2:
        raise ValueError("max_samples must be an integer >= 2")
    for key in result.keys() - {"max_samples"}:
        value = _finite_number(result[key], key)
        if value < 0 or (value == 0 and key in {"max_time_step", "max_angle_step_deg", "max_linear_step_mm", "near_time_step"}):
            raise ValueError(f"invalid nonpositive trajectory setting {key}: {value}")
        result[key] = value
    if result["near_time_step"] > result["max_time_step"]:
        raise ValueError("near_time_step cannot exceed max_time_step")
    return result


def _rigid_matrix(value: Any) -> list[list[float]]:
    if not isinstance(value, (tuple, list)) or len(value) != 4 or any(
        not isinstance(row, (tuple, list)) or len(row) != 4 for row in value
    ):
        raise ValueError("pose must be a 4 x 4 homogeneous matrix")
    m = [[_finite_number(x, "matrix value") for x in row] for row in value]
    if any(abs(a - b) > _MATRIX_TOLERANCE for a, b in zip(m[3], [0., 0., 0., 1.])):
        raise ValueError("matrix contains a projective component")
    if any(abs(sum(m[k][i]*m[k][j] for k in range(3)) - (i == j)) > _MATRIX_TOLERANCE
           for i in range(3) for j in range(3)):
        raise ValueError("matrix contains scale or shear")
    r, s, t = m[:3]
    determinant = r[0]*(s[1]*t[2] - s[2]*t[1]) - r[1]*(s[0]*t[2] - s[2]*t[0]) + r[2]*(s[0]*t[1] - s[1]*t[0])
    if abs(determinant - 1.) > _MATRIX_TOLERANCE:
        raise ValueError("matrix does not preserve handedness")
    return m


def _pose_error(expected: list, actual: list) -> tuple[float, float]:
    distance = math.dist([r[3] for r in expected[:3]], [r[3] for r in actual[:3]])
    trace = sum(expected[i][j] * actual[i][j] for i in range(3) for j in range(3))
    angle = math.degrees(math.acos(min(1., max(-1., (trace - 1.) / 2.))))
    return distance, angle


def _interpolate(a: dict, b: dict, fraction: float) -> dict:
    return {key: (1. - fraction) * a[key] + fraction * b[key] for key in a}


def _observed_review(frames: list[dict] | None, expected_hashes: dict, expected_at: Any, options: dict) -> dict:
    if frames is None:
        return {"status": "not_checked", "sample_count": 0, "issues": []}
    if not isinstance(frames, list) or not frames:
        raise ValueError("observed_frames must be a non-empty list of {t, parts}")

    issues = []
    last_t = -math.inf
    for frame in frames:
        if not isinstance(frame, dict) or not isinstance(frame.get("parts"), list):
            raise ValueError("each observed frame needs t and a list of parts")
        at = _finite_number(frame.get("t"), "observed frame time")
        if at <= last_t:
            raise ValueError("observed frame times must be strictly increasing")
        last_t = at
        expected = expected_at(at)
        seen = set()

        def issue(code: str, part_id: str, **details: Any) -> None:
            issues.append({"t": at, "part": part_id, "code": code, **details})

        for part in frame["parts"]:
            part_id = part.get("id") if isinstance(part, dict) else None
            if not isinstance(part_id, str) or not part_id:
                raise ValueError("each observed part needs a non-empty canonical id")
            if part_id in seen:
                issue("duplicate_part", part_id)
                continue
            seen.add(part_id)
            if part_id not in expected_hashes:
                issue("unexpected_part", part_id)
                continue
            if part.get("geometry_hash") != expected_hashes[part_id]:
                issue("geometry_changed_or_unverified", part_id)
            try:
                transform = _rigid_matrix(part.get("transform"))
            except ValueError as exc:
                issue("non_rigid_transform", part_id, reason=str(exc))
                continue
            distance, angle = _pose_error(expected[part_id], transform)
            if distance > options["observed_linear_tolerance_mm"] or angle > options["observed_angle_tolerance_deg"]:
                issue("does_not_follow_fk", part_id, position_error_mm=distance, angle_error_deg=angle)
        for part_id in sorted(expected_hashes.keys() - seen):
            issue("missing_part", part_id)
    return {"status": "fail" if issues else "pass", "sample_count": len(frames), "issues": issues}


def _end_mode_review(manifest: dict, transition_id: str | None, left: dict, right: dict) -> dict:
    if transition_id is None:
        return {"status": "not_checked", "reason": "transition_id not supplied"}
    info = modes.validate_modes(manifest)
    transition = info["transitions"].get(transition_id)
    if transition is None:
        raise ValueError(f"unknown transition {transition_id!r}")

    def endpoint(mode_id: str, keyframe: dict) -> dict:
        declared = info["modes"][mode_id]["drivers"]
        # An omitted joint in the trajectory is at its native default/rest,
        # not the requested mode value that we are trying to verify.
        actual = {**dict.fromkeys(declared, 0.), **keyframe["drivers"]}
        result = modes.check_mates(manifest, mode_id, actual)
        mismatches = []
        for joint, target in declared.items():
            goal = _finite_number(target, f"mode driver {joint}")
            if not math.isclose(actual[joint], goal, rel_tol=0., abs_tol=1e-6):
                mismatches.append({"joint": joint, "observed": actual[joint], "required": goal})
        result["driver_mismatches"] = mismatches
        if mismatches:
            result["status"] = "fail"
        # A mode that declares no mates has nothing to dock; its drivers were still
        # compared above. Accept it as an endpoint, but say so instead of calling it a pass.
        result["endpoint_ok"] = result["status"] == "pass" or (
            result["status"] == "not_checked" and not result.get("mates") and not result.get("issues"))
        if result["endpoint_ok"] and result["status"] != "pass":
            result["endpoint_note"] = "no_mates_declared"
        return result

    start = endpoint(transition["from"], left)
    end = endpoint(transition["to"], right)
    graph = modes.check_conservation(manifest)
    issues = [issue for issue in graph["issues"]
              if issue.get("transition") == transition_id or issue.get("mode") in {transition["from"], transition["to"]}]
    failed = issues or not start["endpoint_ok"] or not end["endpoint_ok"]
    return {"status": "fail" if failed else "pass", "transition_id": transition_id,
            "start_mates": start, "end_mates": end, "declared_graph_issues": issues}


def _requires_split(a: dict, b: dict, joints: dict, options: dict) -> bool:
    dt = b["t"] - a["t"]
    if dt > options["max_time_step"]:
        return True
    step_limits = {"revolute": math.radians(options["max_angle_step_deg"]), "prismatic": options["max_linear_step_mm"]}
    for joint_id in a["coordinates"].keys() & b["coordinates"].keys():
        limit = step_limits.get(joints[joint_id]["type"], math.inf)
        if abs(a["coordinates"][joint_id] - b["coordinates"][joint_id]) > limit:
            return True
    if dt <= options["near_time_step"] or options["near_clearance_mm"] == 0.:
        return False
    return any(0. <= p["distance_mm"] - (p["min_distance"] or 0.) < options["near_clearance_mm"]
               for frame in (a, b) for p in frame["pairs"] if p["status"] == "pass")


def _distance_witness(a: Any, b: Any) -> tuple[list[dict], float]:
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape

    solver = BRepExtrema_DistShapeShape(a.wrapped, b.wrapped)
    if not solver.IsDone():
        raise RuntimeError("OCCT shape proximity did not complete")
    distance = _finite_number(solver.Value(), "native shape distance")
    if not solver.NbSolution():
        return [], distance
    pa, pb = solver.PointOnShape1(1), solver.PointOnShape2(1)
    return [{"a_mm": [pa.X(), pa.Y(), pa.Z()], "b_mm": [pb.X(), pb.Y(), pb.Z()]}], distance


def _pair_measure(check: dict, a: Any, b: Any) -> dict:
    points, distance = _distance_witness(a, b)
    volume = _finite_number(backend._intersection_volume(a, b), "native overlap volume")
    if distance < 0 or volume < 0:
        raise RuntimeError("negative native distance or solid overlap volume")
    reasons = []
    if check["min_distance"] is not None and distance < check["min_distance"]:
        reasons.append("minimum_clearance")
    if volume > check["max_intersection_volume"]:
        reasons.append("solid_overlap")
    return {**check, "status": "fail" if reasons else "pass", "reasons": reasons,
            "distance_mm": distance, "overlap_mm3": volume, "closest_points": points}


def review_trajectory(
    manifest: dict, samples: list[dict], checks: list[dict], output_dir: str | Path, *,
    options: dict | None = None, observed_frames: list[dict] | None = None,
    transition_id: str | None = None, context: dict | None = None,
) -> dict:
    """Review native sampled geometry, optional observed poses and declared end mates.

    Observation fingerprints are supplied by the exporter and checked against
    the manifest's BRep geometry fingerprints. Coordinates must already be in
    the canonical part-local and scene-world frames used by forward kinematics.
    """
    options = _options(options)
    indexed = kinematics.validate_scene(manifest)
    instances, definitions, joints = (indexed[key] for key in ("instances", "definitions", "joints"))
    samples = _normalize_samples(samples)
    times = [sample["t"] for sample in samples]
    if len(times) < 2 or any(b <= a or not math.isfinite(b-a) for a, b in zip(times, times[1:])):
        raise ValueError("trajectory needs at least two strictly increasing sample times")
    if len(times) > options["max_samples"]:
        raise ValueError("max_samples is smaller than the number of supplied keyframes")
    checks = _normalize_checks(checks)
    for check in checks:
        a, b = check["a"], check["b"]
        if a not in instances or b not in instances or a == b:
            raise ValueError(f"a watched pair must name two distinct canonical instance IDs: {a!r}, {b!r}")
    defaults = {key: _finite_number(value, f"driver {key}") for key, value in (manifest.get("drivers") or {}).items()}
    commanded = set(defaults).union(*(s["drivers"] for s in samples))
    for sample in samples:
        sample["drivers"] = {key: sample["drivers"].get(key, defaults.get(key, 0.)) for key in sorted(commanded)}
    end_mode = _end_mode_review(manifest, transition_id, samples[0], samples[-1])

    shapes = backend.load_shapes(manifest)
    pair_ids = set().union(*({c["a"], c["b"]} for c in checks))
    snapshots: dict[float, dict] = {}

    def sample_pose(at: float, drivers: dict) -> None:
        frame: dict[str, Any] = {"t": at, "drivers": drivers, "coordinates": {}, "pairs": [], "issues": []}
        snapshots[at] = frame
        try:
            evaluated = backend.evaluate(manifest, drivers)
            frame["coordinates"], frame["issues"] = evaluated["coordinates"], evaluated["issues"]
            transforms = evaluated["transforms"]
            if transforms.keys() != instances.keys():
                raise ValueError("forward evaluation added or lost a canonical instance ID")
            world_matrices = {iid: _rigid_matrix(matrix) for iid, matrix in transforms.items()}
            posed = {iid: backend.transform_shape(shapes[instances[iid]["definition_id"]], world_matrices[iid])
                     for iid in pair_ids}
        except Exception as exc:
            frame["error"] = {"type": type(exc).__name__, "message": str(exc)}
            return
        for check in checks:
            try:
                frame["pairs"].append(_pair_measure(check, posed[check["a"]], posed[check["b"]]))
            except Exception as exc:
                frame["pairs"].append({**check, "status": "error", "error": {"type": type(exc).__name__, "message": str(exc)}})

    for sample in samples:
        sample_pose(sample["t"], sample["drivers"])
    unresolved = []
    intervals = deque((a, b, True) for a, b in zip(times, times[1:]))
    while intervals:
        a, b, mandatory = intervals.popleft()
        left, right = snapshots[a], snapshots[b]
        if not mandatory and not _requires_split(left, right, joints, options):
            continue
        mid = a / 2. + b / 2.
        if len(snapshots) >= options["max_samples"] or not a < mid < b:
            unresolved.append([a, b])
            continue
        sample_pose(mid, _interpolate(left["drivers"], right["drivers"], .5))
        intervals.extend(((a, mid, False), (mid, b, False)))

    def expected_at(at: float) -> dict:
        index = bisect_left(times, at)
        if index == len(times) or at < times[0]:
            raise ValueError(f"observed frame {at} lies outside supplied trajectory")
        if times[index] == at:
            drivers = samples[index]["drivers"]
        else:
            fraction = (at - times[index - 1]) / (times[index] - times[index - 1])
            drivers = _interpolate(samples[index - 1]["drivers"], samples[index]["drivers"], fraction)
        return backend.evaluate(manifest, drivers)["transforms"]

    hashes = {iid: definitions[inst["definition_id"]].get("properties", {}).get("geometry_hash")
              for iid, inst in instances.items()}
    if observed_frames is not None and any(not value for value in hashes.values()):
        raise ValueError("observed-part review requires a native geometry fingerprint for each canonical part")
    observations = _observed_review(observed_frames, hashes, expected_at, options)

    frames = [snapshots[at] for at in sorted(snapshots)]
    witnesses = []
    failures = []
    for i, check in enumerate(checks):
        scans = [{"t": frame["t"], "drivers": frame["drivers"], **frame["pairs"][i]}
                 for frame in frames if i < len(frame["pairs"]) and frame["pairs"][i]["status"] != "error"]
        if scans:
            closest = min(scans, key=lambda p: (p["distance_mm"], -p["overlap_mm3"]))
            deepest = max(scans, key=lambda p: p["overlap_mm3"])
            witnesses.append({"a": check["a"], "b": check["b"], "closest": closest, "largest_overlap": deepest})
        failures.extend(p for p in scans if p["status"] == "fail")
    has_errors = any(f.get("error") or any(p["status"] == "error" for p in f["pairs"]) for f in frames)
    limit_times = [f["t"] for f in frames if f["issues"]]
    status = "pass"
    if has_errors:
        status = "error"
    elif failures or limit_times or end_mode["status"] == "fail" or observations["status"] == "fail":
        status = "fail"
    elif unresolved:
        status = "not_checked"

    coverage = {"motion": "adaptive_discrete_samples_only", "continuous_collision": "not_checked",
                "path_search": "not_checked", "native_identity": "canonical_manifest_and_rigid_fk",
                "observed_parts": observations["status"], "terminal_mates": end_mode["status"],
                "switch_geometry_and_final_stability": "not_checked"}
    summary = {"status": status, "seed_sample_count": len(samples), "sample_count": len(frames),
               "part_count": len(instances), "pair_count": len(checks),
               "observed_part_issue_count": len(observations["issues"]),
               "max_sample_gap_s": max(b["t"] - a["t"] for a, b in zip(frames, frames[1:])),
               "unresolved_interval_count": len(unresolved), "kinematic_issue_count": len(limit_times),
               "pair_failure_count": len(failures), "first_pair_failures": sorted(failures, key=lambda p: p["t"])[:5],
               "witnesses": witnesses}
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    evidence_path = output_dir / "trajectory-evidence.json"
    evidence = {"schema": "mechharness.trajectory_review/v1", "coverage": coverage, "summary": summary,
                "context": context, "options": options, "keyframes": samples, "frames": frames,
                "canonical_parts": hashes, "observed_parts": observations, "end_modes": end_mode,
                "intervals_needing_more_samples": unresolved}
    evidence_path.write_text(json.dumps(evidence, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    return {"ok": True, "status": status, "coverage": coverage, "summary": summary, "evidence_path": str(evidence_path)}
