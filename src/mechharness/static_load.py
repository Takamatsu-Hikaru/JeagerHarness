"""Measure gravity load across a single kinematic joint cut using native solids."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from . import backend, kinematics
from .motion_review import _nonnegative, _normalize_samples


_LIMITS = {
    "max_joint_torque_nm": "holding_torque_abs_nm",
    "max_radial_reaction_n": "radial_reaction_n",
    "max_axial_reaction_n": "axial_reaction_abs_n",
    "max_bending_moment_nm": "bending_moment_nm",
}


def _selected_parts(index, cut):
    instances = index["instances"]
    incoming = index["incoming_joint"]
    parents = {part: incoming[part]["parent"] if part in incoming else item.get("parent_id")
               for part, item in instances.items()}

    def load_crosses_cut(part):
        while part is not None:
            if part == cut["child"]:
                return True
            part = parents[part]
        return False

    return [part for part in instances if load_crosses_cut(part)], parents


def _reaction_assumptions(index, manifest, parts, mode_id, cut):
    inside = set(parts)
    cross_mates = []
    declared_connections = manifest.get("mates") or manifest.get("modes") or manifest.get("transitions")
    if declared_connections or mode_id is not None:
        from .modes import validate_modes

        modes = validate_modes(manifest)
        if mode_id is None:
            mates = modes["mates"]
        else:
            mode = modes["modes"].get(mode_id)
            if mode is None:
                raise ValueError(f"unknown load mode {mode_id!r}")
            mates = {mid: modes["mates"][mid] for mid in mode["mates"]}
        for mid, mate in sorted(mates.items()):
            part_a, _, _ = mate["a"].rpartition(".")
            part_b, _, _ = mate["b"].rpartition(".")
            if (part_a in inside) != (part_b in inside):
                cross_mates.append(mid)
    sub_joints = {jid for jid, joint in index["joints"].items() if joint["child"] in inside}
    transmissions = [item["id"] for item in index["transmissions"]
                     if cut["id"] in {item["input"], item["output"]}
                     or (item["input"] in sub_joints) != (item["output"] in sub_joints)]
    return {"cross_cut_mates": cross_mates, "cross_cut_or_joint_transmissions": transmissions}


def _volume_properties(shape):
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    if not shape.solids() or not BRepCheck_Analyzer(shape.wrapped).IsValid():
        raise ValueError("static load needs valid native solids")
    properties = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape.wrapped, properties, True, True, False)
    volume = properties.Mass()
    centre = np.asarray(properties.CentreOfMass().Coord())
    tensor = properties.MatrixOfInertia()
    inertia = np.array([[tensor.Value(i, j) for j in range(1, 4)] for i in range(1, 4)])
    if volume <= 0 or not np.isfinite(volume) or not np.isfinite(centre).all() or not np.isfinite(inertia).all():
        raise ValueError("native solid has nonphysical volume properties")
    return volume, centre, inertia


def _subassembly_properties(index, manifest, parts, densities):
    shapes = backend.load_shapes(manifest)
    properties = {}
    table = {}
    for part in parts:
        definition = index["instances"][part]["definition_id"]
        density = _nonnegative(densities[part], f"density for {part}")
        if density == 0:
            table[part] = {
                "mass_kg": 0., "volume_mm3": None, "density_kg_m3": 0.,
                "local_com_mm": [0., 0., 0.], "local_inertia_at_com_kg_m2": [[0., 0., 0.] for _ in range(3)],
                "assumption": "explicit_massless_reference",
            }
            continue
        if definition not in properties:
            properties[definition] = _volume_properties(shapes[definition])
        volume, centre, inertia = properties[definition]
        mass = density * volume * 1e-9
        table[part] = {
            "mass_kg": mass, "volume_mm3": volume, "density_kg_m3": density,
            "local_com_mm": centre.tolist(), "local_inertia_at_com_kg_m2": (inertia * density * 1e-15).tolist(),
        }
    if not any(row["mass_kg"] > 0 for row in table.values()):
        raise ValueError("at least one selected solid must have positive mass")
    return table


def _pose(manifest, sample, cut, table, gravity, capacities):
    drivers = {**(manifest.get("drivers") or {}), **sample["drivers"]}
    _, transforms, issues = kinematics.solve(manifest, drivers)
    parent = np.asarray(transforms[cut["parent"]])
    pivot = parent[:3, :3] @ np.asarray(cut.get("origin", [0, 0, 0])) + parent[:3, 3]
    axis = parent[:3, :3] @ np.asarray(cut.get("axis", [0, 0, 1]), dtype=float)
    axis /= np.linalg.norm(axis)
    masses = np.array([item["mass_kg"] for item in table.values()])
    total_mass = float(masses.sum())
    matrices = np.asarray([transforms[part] for part in table])
    rotations = matrices[:, :3, :3]
    local_centres = np.asarray([item["local_com_mm"] for item in table.values()])
    world_centres = np.einsum("ijk,ik->ij", rotations, local_centres) + matrices[:, :3, 3]
    centre = masses @ world_centres / total_mass
    displacement = (world_centres - centre) * .001
    local_inertias = np.asarray([item["local_inertia_at_com_kg_m2"] for item in table.values()])
    rotated_inertias = rotations @ local_inertias @ rotations.transpose(0, 2, 1)
    parallel_axis = (np.sum(displacement**2, axis=1)[:, None, None] * np.eye(3)
                     - displacement[:, :, None] * displacement[:, None, :])
    world_inertia = (rotated_inertias + masses[:, None, None] * parallel_axis).sum(axis=0)
    forces = masses[:, None] * gravity
    part_moments = np.cross((world_centres - pivot) * .001, forces)
    reaction = -forces.sum(axis=0)
    holding = -part_moments.sum(axis=0)
    axial = float(reaction @ axis)
    torque = float(holding @ axis)
    values = {"holding_torque_abs_nm": abs(torque), "axial_reaction_abs_n": abs(axial),
              "bending_moment_nm": float(np.linalg.norm(holding - torque * axis)),
              "radial_reaction_n": float(np.linalg.norm(reaction - axial * axis))}
    checks = {
        limit: {"observed": values[_LIMITS[limit]], "limit": cap,
                "status": "pass" if values[_LIMITS[limit]] <= cap else "fail"}
        for limit, cap in capacities.items()
    }
    return {
        "t": sample["t"], "drivers": drivers, "checks": checks, "kinematic_issues": issues,
        "mass_kg": total_mass, "centre_of_mass_world_mm": centre.tolist(),
        "inertia_at_com_world_kg_m2": world_inertia.tolist(),
        "pivot_world_mm": pivot.tolist(), "axis_world": axis.tolist(),
        "reaction_world_n": reaction.tolist(), "holding_moment_world_nm": holding.tolist(),
        "holding_torque_signed_nm": torque, "axial_reaction_signed_n": axial, **values,
        "contributions": {
            part: {"com_world_mm": com.tolist(), "gravity_force_world_n": force.tolist(),
                   "gravity_moment_about_pivot_nm": moment.tolist()}
            for part, com, force, moment in zip(table, world_centres, forces, part_moments)
        },
    }


def review_static_load(manifest: dict, spec: dict, output_dir: str | Path) -> dict:
    """Compute posed mass properties and single-cut static wrench requirements."""
    index = kinematics.validate_scene(manifest)
    cut = index["joints"].get(spec["joint"])
    if not cut or cut["type"] != "revolute":
        raise ValueError("static_load requires an existing revolute joint")
    parts, parents = _selected_parts(index, cut)
    densities = spec["density_kg_m3"]
    if not isinstance(densities, dict) or set(densities) != set(parts):
        supplied = set(densities) if isinstance(densities, dict) else set()
        raise ValueError(f"density keys must cover exactly the moving subtree; missing {sorted(set(parts) - supplied)}, "
                         f"unexpected {sorted(supplied - set(parts))}")
    provided = spec.get("capacities", {})
    if not isinstance(provided, dict) or set(provided) - _LIMITS.keys():
        raise ValueError(f"capacities must use keys from {tuple(_LIMITS)}")
    capacities = {key: _nonnegative(value, key) for key, value in provided.items()}
    gravity = np.asarray(spec.get("gravity_m_s2", [0, 0, -9.80665]), dtype=float)
    if gravity.shape != (3,) or not np.isfinite(gravity).all():
        raise ValueError("gravity_m_s2 must contain three finite coordinates")
    samples = _normalize_samples(spec.get("samples", [{"t": 0, "drivers": {}}]))
    if any(a["t"] >= b["t"] for a, b in zip(samples, samples[1:])):
        raise ValueError("static load sample times must be strictly increasing")

    assumptions = _reaction_assumptions(index, manifest, parts, spec.get("mode_id"), cut)
    mode_id = spec.get("mode_id")
    if mode_id is not None:
        from .modes import check_mates, validate_modes

        mode_drivers = validate_modes(manifest)["modes"][mode_id]["drivers"]
        for sample in samples:
            sample["drivers"] = {**mode_drivers, **sample["drivers"]}
        def _inconsistent(result):
            # A mode without mates returns not_checked: nothing to be inconsistent with.
            # Any other non-pass (failed or unchecked mates) invalidates the load path.
            return result["status"] == "fail" or (result["status"] != "pass" and bool(result.get("mates")))
        if any(_inconsistent(check_mates(manifest, mode_id, {**(manifest.get("drivers") or {}), **sample["drivers"]}))
               for sample in samples):
            assumptions["mode_mates_inconsistent_at_sample"] = True
    table = _subassembly_properties(index, manifest, parts, densities)
    poses = [_pose(manifest, sample, cut, table, gravity, capacities) for sample in samples]
    unmet = [{"t": pose["t"], "check": name, **item} for pose in poses
             for name, item in pose["checks"].items() if item["status"] == "fail"]
    kinematic_issues = [{"t": pose["t"], "issue": issue} for pose in poses for issue in pose["kinematic_issues"]]
    cross_path = any(assumptions.values())
    if cross_path:
        for pose in poses:
            for item in pose["checks"].values():
                item["status"] = "not_checked"
        unmet = []
    verdict = ("fail" if kinematic_issues or unmet else "not_checked" if cross_path else
               "pass" if capacities else "diagnostic")
    worst = {}
    for name, key in _LIMITS.items():
        worst_pose = max(poses, key=lambda pose: pose[key])
        worst[name] = {"value": worst_pose[key], "t": worst_pose["t"]}
    output = Path(output_dir).resolve()
    output.mkdir(parents=True, exist_ok=True)
    path = output / "static-load.json"
    report = {
        "schema": "mechharness.static-load/v1", "status": verdict, "report_path": str(path),
        "summary": {"joint": cut["id"], "part_count": len(parts), "sample_count": len(poses),
                    "mass_kg": poses[0]["mass_kg"], "worst": worst, "unmet_capacity_checks": unmet,
                    "kinematic_issues": kinematic_issues, "alternate_load_paths": assumptions},
        "coverage": {"mass": "native closed STEP volume, uniform density per instance",
                     "inertia": "native central inertia, rigid transforms and parallel-axis shift",
                     "wrench": "gravity only, resultant at the selected revolute cut for the moving subtree",
                     "capacity": "caller-supplied static limits" if capacities and not cross_path else "not_checked",
                     "poses": "supplied discrete poses", "mode": mode_id,
                     "local_stress_contact_distribution_dynamic_fea": "not_checked"},
        "joint_parent": cut["parent"], "joint_child": cut["child"],
        "load_path": {part: parents[part] for part in parts},
        "gravity_m_s2": gravity.tolist(), "capacities": capacities, "parts": table, "poses": poses,
    }
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    return report
