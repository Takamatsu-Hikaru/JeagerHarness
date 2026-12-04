"""Conservative interval clearance for piecewise-linear open-chain CAD motion."""

from __future__ import annotations

from collections import deque
from itertools import product
import json
import math
from pathlib import Path

from . import backend, kinematics
from .motion_review import _finite_number, _normalize_checks, _normalize_samples
from .trajectory_review import _distance_witness, _interpolate


def _volume(a, b):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    common = BRepAlgoAPI_Common(a.wrapped, b.wrapped)
    if not common.IsDone():
        raise RuntimeError("OCCT solid intersection did not complete")
    properties = GProp_GProps()
    BRepGProp.VolumeProperties_s(common.Shape(), properties)
    return max(0., float(properties.Mass()))


def _boxes_overlap(a, b, gap):
    """Axis-aligned bounds test; disjoint boxes imply disjoint solids."""
    p, q = a.bounding_box(), b.bounding_box()
    return all(lo_p <= hi_q + gap and lo_q <= hi_p + gap for lo_p, hi_p, lo_q, hi_q in (
        (p.min.X, p.max.X, q.min.X, q.max.X), (p.min.Y, p.max.Y, q.min.Y, q.max.Y),
        (p.min.Z, p.max.Z, q.min.Z, q.max.Z)))


def _measure(a, b, margin):
    """Return closest points, a containment-safe distance and the overlap volume.

    OCCT's shape distance is a boundary distance: a solid fully embedded in
    another reports its gap to the outer skin, not zero. The overlap volume is
    therefore computed whenever the bounds meet, and any positive overlap
    forces the distance to zero so containment can never pass as clearance.
    """
    points, distance = _distance_witness(a, b)
    volume = _volume(a, b) if _boxes_overlap(a, b, margin) else 0.
    return points, (0. if volume > 0 else distance), volume


def _chain(indices, instance):
    joints = indices["incoming_joint"]
    parts = indices["instances"]
    chain = []
    while instance is not None:
        joint = joints.get(instance)
        chain.append((instance, joint))
        instance = joint["parent"] if joint else parts[instance].get("parent_id")
    return list(reversed(chain))


def _speed_bound(chain, radii, instances, left, right):
    """Return max movement from midpoint, expressed in the pair's common datum."""
    reach = radii
    movement = 0.
    for instance, joint in reversed(chain):
        pose = kinematics.pose_matrix(instances[instance].get("pose"))
        reach += math.hypot(*(row[3] for row in pose[:3]))
        if joint is None:
            continue
        kind = joint["type"]
        if kind == "revolute":
            angle = abs(left.get(joint["id"], 0.) - right.get(joint["id"], 0.)) / 2
            movement += 2 * reach * math.sin(min(angle, math.pi) / 2)
        elif kind == "prismatic":
            # Undriven joints rest at 0, exactly as kinematics.solve places them.
            a, b = left.get(joint["id"], 0.), right.get(joint["id"], 0.)
            movement += abs(a - b) / 2
            reach += max(abs(a), abs(b))
        reach += math.hypot(*joint.get("origin", [0., 0., 0.]))
    return movement


def review_swept_clearance(manifest, spec, output_dir):
    """Certify positive separation by bounding point motion away from each midpoint.

    Cartesian distance is 1-Lipschitz under movement of either rigid shape.
    Chord bounds for each joint compose under the triangle inequality. A
    common moving ancestry is removed because distance is rigid-invariant.
    """
    indices = kinematics.validate_scene(manifest)
    checks = _normalize_checks(spec["checks"])
    samples = _normalize_samples(spec["inputs"])
    if len(samples) < 2 or any(b["t"] <= a["t"] for a, b in zip(samples, samples[1:])):
        raise ValueError("swept_clearance needs two or more increasing keyframes")
    budget = spec.get("max_intervals", 768)
    if type(budget) is not int or budget < 1:
        raise ValueError("max_intervals must be a positive integer")
    time_limit = _finite_number(spec.get("min_interval_s", .001), "min_interval_s")
    margin = _finite_number(spec.get("numerical_margin_mm", 1e-5), "numerical_margin_mm")
    if time_limit <= 0 or margin <= 0:
        raise ValueError("min_interval_s and numerical_margin_mm must be positive")
    instances = indices["instances"]
    pairs = []
    for check in checks:
        a, b = check["a"], check["b"]
        if a == b or a not in instances or b not in instances:
            raise ValueError("swept checks require two existing, distinct instances")
        if check["min_distance"] is None:
            check["min_distance"] = 0.
        if check["min_distance"] < 0:
            raise ValueError("min_distance must be nonnegative")
        left, right = _chain(indices, a), _chain(indices, b)
        shared = 0
        while shared < min(len(left), len(right)) and left[shared][0] == right[shared][0]:
            shared += 1
        pairs.append((check, left[shared:], right[shared:]))

    coverage = {"interpolation": "piecewise_linear_joint_drivers", "motion": "conservative_open_chain_point_displacement",
                "contact_and_latching": "not_checked", "unspecified_pairs": "not_checked"}
    base = {"coverage": coverage, "summary": {"pair_count": len(checks), "intervals_visited": 0}}
    # Transmission outputs move nonlinearly in their input, so the per-joint
    # chord bound does not apply to them. Only joints in the relative (unshared)
    # chain of a checked pair can change that pair's distance; a common moving
    # ancestor is a rigid motion of both shapes and leaves distance unchanged.
    coupled = {rel["output"]: rel["id"] for rel in indices["transmissions"]}
    blocked = sorted({(check["a"], check["b"], joint["id"]) for check, *chains in pairs
                      for chain in chains for _, joint in chain if joint and joint["id"] in coupled})
    if blocked:
        return {**base, "status": "not_checked", "summary": {
            **base["summary"], "reason": "transmission motion bounds are unsupported",
            "transmission_driven_joints": [{"a": a, "b": b, "joint": joint, "transmission": coupled[joint]}
                                           for a, b, joint in blocked]}}
    watched = {check[key] for check in checks for key in ("a", "b")}
    canonical = backend.load_shapes(manifest)
    shapes = {part: canonical[instances[part]["definition_id"]] for part in watched}
    radii = {}
    for part, shape in shapes.items():
        bounds = shape.bounding_box()
        radii[part] = max(math.hypot(*corner) for corner in product(
            (bounds.min.X, bounds.max.X), (bounds.min.Y, bounds.max.Y), (bounds.min.Z, bounds.max.Z)))
    defaults = {key: _finite_number(value, f"default driver {key}") for key, value in (manifest.get("drivers") or {}).items()}
    keys = set(defaults).union(*(sample["drivers"] for sample in samples))
    proven, unresolved, witnesses = [], [], []
    for sample in samples:
        sample["drivers"] = {key: sample["drivers"].get(key, defaults.get(key, 0.)) for key in keys}
        _, matrices, issues = kinematics.solve(manifest, sample["drivers"])
        if issues:
            return {**base, "status": "fail", "summary": {**base["summary"], "joint_limit_witness": {"t": sample["t"], "issues": issues}}}
        posed = {part: backend.transform_shape(shapes[part], matrices[part]) for part in watched}
        for check in checks:
            a, b = check["a"], check["b"]
            points, distance, volume = _measure(posed[a], posed[b], margin)
            if distance + margin < check["min_distance"] or volume > check["max_intersection_volume"]:
                witnesses.append({"a": a, "b": b, "keyframe_s": sample["t"], "drivers": sample["drivers"],
                                  "distance_mm": distance, "overlap_mm3": volume, "closest_points": points})

    queue = deque((left, right, list(range(len(pairs)))) for left, right in zip(samples, samples[1:]))
    visited = 0
    while queue and visited < budget and not witnesses:
        left, right, pending = queue.popleft()
        visited += 1
        t0, t1 = left["t"], right["t"]
        midpoint = {"t": t0 / 2 + t1 / 2, "drivers": _interpolate(left["drivers"], right["drivers"], .5)}
        _, matrices, _ = kinematics.solve(manifest, midpoint["drivers"])
        pair_parts = {pairs[index][0][key] for index in pending for key in ("a", "b")}
        posed = {part: backend.transform_shape(shapes[part], matrices[part]) for part in pair_parts}
        subdivide = []
        for index in pending:
            check, a_chain, b_chain = pairs[index]
            a, b = check["a"], check["b"]
            points, distance, volume = _measure(posed[a], posed[b], margin)
            bound = _speed_bound(a_chain, radii[a], instances, left["drivers"], right["drivers"])
            bound += _speed_bound(b_chain, radii[b], instances, left["drivers"], right["drivers"])
            lower = distance - bound - margin
            row = {"a": a, "b": b, "interval_s": [t0, t1], "midpoint_s": midpoint["t"],
                   "midpoint_distance_mm": distance, "max_relative_displacement_mm": bound, "lower_clearance_mm": lower}
            if lower > check["min_distance"]:
                proven.append(row)
                continue
            if distance + margin < check["min_distance"] or volume > check["max_intersection_volume"]:
                witnesses.append({**row, "drivers": midpoint["drivers"], "overlap_mm3": volume, "closest_points": points})
            elif t1 - t0 <= time_limit or not t0 < midpoint["t"] < t1:
                unresolved.append(row)
            else:
                subdivide.append(index)
        if subdivide:
            queue.extend(((left, midpoint, subdivide), (midpoint, right, subdivide)))
    queued = [{"interval_s": [left["t"], right["t"]], "pair_indices": pending} for left, right, pending in queue]
    status = "fail" if witnesses else "not_checked" if unresolved or queued else "pass"
    summary = {"pair_count": len(checks), "intervals_visited": visited, "proved_intervals": len(proven),
               "unresolved_count": len(unresolved) + len(queued), "first_collision": witnesses[0] if witnesses else None,
               "min_proved_clearance_mm": min((r["lower_clearance_mm"] for r in proven), default=None)}
    path = Path(output_dir) / "swept-clearance.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"status": status, "coverage": coverage, "summary": summary, "checks": checks,
                                "numeric_margin_mm": margin, "proved": proven, "unresolved": unresolved,
                                "queue": queued, "witnesses": witnesses}, indent=2, allow_nan=False), encoding="utf-8")
    return {"status": status, "coverage": coverage, "summary": summary, "report_path": str(path)}


def plan_clearance(manifest, spec, output_dir):
    """Try each legal unwrapped route for one revolute coordinate."""
    idx = kinematics.validate_scene(manifest)
    driver = spec["joint"]
    joint = idx["joints"].get(driver)
    if not joint or joint["type"] != "revolute" or joint.get("limits") is None:
        raise ValueError("plan_clearance needs a revolute joint with finite limits")
    low, high = (_finite_number(x, "joint limit") for x in joint["limits"])
    start = _finite_number(spec["start_rad"], "start_rad")
    target = _finite_number(spec["target_rad"], "target_rad")
    if not low <= start <= high or low > high:
        raise ValueError("start_rad is outside the joint limits")
    min_turn, max_turn = math.ceil((low - target) / math.tau - 1e-12), math.floor((high - target) / math.tau + 1e-12)
    budget = spec.get("max_routes", 16)
    if type(budget) is not int or budget < 1:
        raise ValueError("max_routes must be a positive integer")
    duration = _finite_number(spec.get("duration_s", 1.), "duration_s")
    if duration <= 0:
        raise ValueError("duration_s must be positive")
    fixed = {**(manifest.get("drivers") or {}), **spec.get("fixed_drivers", {})}
    sweep_options = spec.get("sweep_options", {})
    if not isinstance(sweep_options, dict) or sweep_options.keys() - {"max_intervals", "min_interval_s", "numerical_margin_mm"}:
        raise ValueError("sweep_options accepts only interval budget and numerical resolution settings")
    attempts = []
    path = Path(output_dir) / "plan-clearance.json"
    selected = None
    if min_turn <= max_turn:
        center = min(max(round((start - target) / math.tau), min_turn), max_turn)
        turns = range(max(min_turn, center - budget), min(max_turn, center + budget) + 1)
        for turn in sorted(turns, key=lambda n: (abs(target + n * math.tau - start), -n))[:budget]:
            end = min(high, max(low, target + math.tau * turn))
            route = [{"t": 0., "drivers": {**fixed, driver: start}}, {"t": duration, "drivers": {**fixed, driver: end}}]
            check = review_swept_clearance(manifest, {"checks": spec["checks"], "inputs": route, **sweep_options},
                                           path.parent / f"route-{len(attempts) + 1}")
            attempts.append({"target_rad": end, **check})
            if check["status"] == "pass":
                selected = route
                break
    coverage = {"search": "single_revolute_coordinate_equivalent_unwrapped_endpoints",
                "mode_switch_and_multijoint_search": "not_checked"}
    summary = {"routes_tested": len(attempts), "legal_equivalent_endpoints": max(0, max_turn - min_turn + 1),
               "path_found": selected is not None, "selected_route": selected,
               "route_verdicts": [{"target_rad": case["target_rad"], "status": case["status"]} for case in attempts]}
    # A definite fail needs every legal endpoint tried and each one refuted;
    # a budget cut or an inconclusive sweep leaves the search not_checked.
    exhausted = bool(attempts) and len(attempts) == summary["legal_equivalent_endpoints"]
    summary["all_legal_routes_tested"] = exhausted
    refuted = exhausted and all(case["status"] == "fail" for case in attempts)
    status = "pass" if selected is not None else "fail" if refuted else "not_checked"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"status": status, "coverage": coverage, "summary": summary,
                                "attempts": attempts}, indent=2, allow_nan=False), encoding="utf-8")
    return {"status": status, "coverage": coverage, "summary": summary, "report_path": str(path)}
