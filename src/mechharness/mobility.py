"""Open-tree driver count and local linear rank of optional port constraints.

When the scene declares mates, the open-tree count is not the mobility of the mechanism the
designer intends, so a request without ``mode`` returns not_checked instead of ignoring them.
The constraint rank uses a tolerance relative to the Jacobian scale:
``rank_tolerance_rel * max(rows, cols) * largest_singular_value`` (default rel 1e-6, above the
central-difference error). An explicit absolute ``rank_tolerance`` still overrides it.
"""

import math

import numpy as np

from . import kinematics, modes


def review_mobility(manifest, spec):
    idx = kinematics.validate_scene(manifest)
    joints = idx["joints"]
    locked = {name for name, joint in joints.items()
              if joint.get("limits") and joint["limits"][0] == joint["limits"][1]}
    independent = sorted(set(joints) - set(idx["incoming_transmission"]) - locked
                         - {name for name, joint in joints.items() if joint["type"] == "fixed"})
    configuration = {**(manifest.get("drivers") or {}), **spec.get("drivers", {})}
    mode_id = spec.get("mode")
    info = modes.validate_modes(manifest)
    active = []
    if mode_id is not None:
        active = [info["mates"][key] for key in sorted(info["modes"][mode_id]["mates"])]
        configuration = {**(manifest.get("drivers") or {}), **info["modes"][mode_id]["drivers"], **spec.get("drivers", {})}
    configuration = {**{name: 0. for name in independent},
                     **{name: joints[name]["limits"][0] for name in locked if name not in idx["incoming_transmission"]},
                     **configuration}
    coords, transforms, issues = kinematics.solve(manifest, configuration)
    roots = sorted(inst["id"] for inst in idx["instances"].values()
                   if inst["id"] not in idx["incoming_joint"] and inst.get("parent_id") is None)
    summary = {"joint_coordinates": independent, "independent_tree_coordinates": len(independent),
               "fixed_root_frames": roots, "mode": mode_id, "active_mates": [mate["id"] for mate in active]}
    coverage = {"tree": "declared_roots_treated_as_fixed", "closure": "local_linearized_partial_port_constraints",
                "closed_loop_motion_solver": "not_checked", "global_finite_mobility": "not_checked"}
    expected = spec.get("expected_dof")
    if expected is not None and (type(expected) is not int or expected < 0):
        raise ValueError("expected_dof must be a nonnegative integer")
    if issues:
        return {"status": "fail", "summary": {**summary, "joint_limit_issues": issues}, "coverage": coverage}
    if idx["transmissions"] and active:
        return {"status": "not_checked", "summary": {**summary, "reason": "port rank with transmissions unsupported"},
                "coverage": coverage}
    if mode_id is None and info["mates"]:
        return {"status": "not_checked",
                "summary": {**summary, "declared_mates": sorted(info["mates"]),
                            "reason": "scene declares mates; pass mode to include them (open-tree count would ignore them)"},
                "coverage": {**coverage, "closure": "not_checked"}}
    if not active:
        summary["local_mobility"] = len(independent)
        status = "diagnostic" if expected is None else "pass" if expected == len(independent) else "fail"
        return {"status": status, "summary": summary, "coverage": coverage}

    step = float(spec.get("difference_step", 1e-5))
    absolute_tol = spec.get("rank_tolerance")
    rank_tol = float(absolute_tol) if absolute_tol is not None else 1.
    relative_tol = float(spec.get("rank_tolerance_rel", 1e-6))
    length = float(spec.get("axis_weight_mm", 10.))
    if not all(math.isfinite(value) and value > 0 for value in (step, rank_tol, relative_tol, length)):
        raise ValueError("difference_step, rank_tolerance, rank_tolerance_rel and axis_weight_mm must be positive and finite")
    ports = modes._ports(manifest)

    def residual(matrices):
        def world(port):
            matrix = np.asarray(matrices[modes._owner(port)])
            record = ports[port]
            point = matrix[:3, :3] @ record.get("position", [0., 0., 0.]) + matrix[:3, 3]
            axis = record.get("axis", [0., 0., 1.])
            axis = matrix[:3, :3] @ np.asarray(kinematics._normalize(axis, "port axis"))
            return point, axis

        values = []
        for mate in active:
            pa, aa = world(mate["a"])
            pb, ab = world(mate["b"])
            delta = pb - pa
            if mate["type"] == "prismatic":
                delta -= aa * (delta @ aa)
            values.extend(delta)
            if mate["type"] != "coincident":
                values.extend(length * np.cross(aa, ab))
        return np.asarray(values)

    fit = modes.check_mates(manifest, mode_id, configuration)
    if fit["status"] != "pass":
        return {"status": "fail", "summary": {**summary, "mate_errors": fit["mates"]}, "coverage": coverage}
    at_limit = [name for name in independent if joints[name].get("limits") and
                not joints[name]["limits"][0] + step < coords[name] < joints[name]["limits"][1] - step]
    if at_limit:
        return {"status": "not_checked", "summary": {**summary, "at_derivative_limit": at_limit}, "coverage": coverage}
    columns = []
    for name in independent:
        _, plus, _ = kinematics.solve(manifest, {**configuration, name: coords[name] + step})
        _, minus, _ = kinematics.solve(manifest, {**configuration, name: coords[name] - step})
        columns.append((residual(plus) - residual(minus)) / (2 * step))
    rank = 0
    values = np.array([])
    threshold = 0.
    if columns:
        jacobian = np.stack(columns, axis=1)
        values = np.linalg.svd(jacobian, compute_uv=False)
        # Central differences carry round-off of about eps * |coordinates| / step; never count that as rank.
        scale = max([float(np.abs(np.asarray(m)[:3, 3]).max()) for m in transforms.values()] +
                    [float(np.abs(record.get("position", [0., 0., 0.])).max()) for record in ports.values()] + [0.])
        noise_floor = 100 * np.finfo(float).eps * (1. + scale) / step
        relative = relative_tol * max(jacobian.shape) * (float(values[0]) if values.size else 0.)
        threshold = rank_tol if absolute_tol is not None else max(relative, noise_floor)
        rank = int((values > threshold).sum())
    dof = len(independent) - rank
    summary.update(local_mobility=dof, constraint_rank=rank, singular_values=values.tolist(),
                   rank_threshold=threshold, rank_threshold_kind="absolute" if absolute_tol is not None else "relative",
                   tested_residual_mm=float(np.linalg.norm(residual(transforms))),
                   rigid_mate_clocking="not_checked")
    status = "diagnostic" if expected is None else "pass" if expected == dof else "fail"
    if any(mate["type"] == "rigid" for mate in active):
        status = "not_checked"
    return {"status": status, "summary": summary, "coverage": coverage}
