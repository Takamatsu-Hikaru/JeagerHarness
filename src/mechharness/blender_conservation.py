"""Verify scoped rigid parts against independently evaluated Blender meshes.

Root pose continuity (always on): between consecutive frames, every part root may rotate at most
``max_root_step_deg`` (default 30) and translate at most ``max_root_step`` scene units. When
``max_root_step`` is not given, the translation limit is ``max_root_step_size_fraction``
(default 1.0) times the part's world bounding-box diagonal at the reference frame, measured from
the evaluated mesh bounds the worker exports, i.e. a part may not jump farther than its own size
in one frame (the fastest real motion seen, the G1 fist removal, moves 0.48 of its size).
Without those bounds the translation step is listed under
``coverage.root_step_translation_not_checked``. Both limits may be overridden per part
(``parts[].max_root_step``, ``parts[].max_root_step_deg``).

A part whose pose is tied to nothing checkable (neither its root nor its ``anchor`` is a
joint-check moving node or an ``expected_poses`` node, and it is not the ``coupled`` follower
of such a part) is guarded only by the step limit. It is listed in
``coverage.pose_unconstrained_parts`` and the overall status is ``not_checked`` instead of
``pass`` when nothing failed.
"""

import json
import math
import os
import subprocess
from pathlib import Path
from typing import Any

import numpy as np

from .refine import find_blender_executable


def _nonnegative(value, label, *, nonzero=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{label} must be a finite number")
    if value < 0 or (nonzero and value == 0):
        raise ValueError(f"{label} must be {'positive' if nonzero else 'nonnegative'}")
    return float(value)


def _sample_angle(value, *, signed):
    if signed and isinstance(value, (int, float)) and not isinstance(value, bool) and value < 0:
        return -_nonnegative(-value, "joint angle")
    return _nonnegative(value, "joint angle")


def _object_name(value):
    if not isinstance(value, str) or not value:
        raise ValueError("Blender object names must be non-empty strings")
    return value


def _normalize(spec):
    first, last = spec["start_frame"], spec["end_frame"]
    if type(first) is not int or type(last) is not int or last <= first:
        raise ValueError("start_frame and end_frame must describe at least two consecutive integer frames")
    parts = spec["parts"]
    if not isinstance(parts, list) or not parts:
        raise ValueError("parts must list at least one root and its optional rigid anchor")
    part_roots = [_object_name(part["root"]) for part in parts]
    if len(part_roots) != len(set(part_roots)):
        raise ValueError("part roots must be unique")
    audit_scene_meshes = spec.get("audit_scene_meshes", False)
    if type(audit_scene_meshes) is not bool:
        raise ValueError("audit_scene_meshes must be a boolean")
    for part in parts:
        if part.get("anchor") == part["root"]:
            raise ValueError("a part cannot be its own rigid anchor")
        names = part.get("expected_meshes")
        if names is not None:
            if not isinstance(names, list) or not names or len(set(map(_object_name, names))) != len(names):
                raise ValueError("expected_meshes must be a non-empty list of unique names")
    couples = spec.get("coupled", [])
    if any(check["leader"] not in part_roots or check["follower"] not in part_roots
           or check["leader"] == check["follower"] for check in couples):
        raise ValueError("each coupling must name two distinct audited part roots")
    joint_checks = []
    for check in spec.get("joint_checks", []):
        if not check.get("samples"):
            raise ValueError("joint checks require independent frame-angle targets")
        axis = None
        if "axis" in check:
            axis = np.asarray(check["axis"], dtype=float)
            if axis.shape != (3,) or not np.isfinite(axis).all() or not np.linalg.norm(axis) > 0:
                raise ValueError("axis must be a finite nonzero parent-local direction")
            axis /= np.linalg.norm(axis)
        samples = {int(frame): _sample_angle(angle, signed=axis is not None) for frame, angle in check["samples"].items()}
        if any(frame < first or frame > last or abs(angle) > 180 for frame, angle in samples.items()):
            raise ValueError("joint snapshots must have frame numbers within the interval and angle magnitude at most 180 degrees")
        joint_checks.append({
            "moving": _object_name(check["moving"]),
            "relative_to": _object_name(check["relative_to"]),
            "samples": samples,
            "angle_tolerance_deg": _nonnegative(check.get("angle_tolerance_deg", 0.5), "angle_tolerance_deg"),
            "axis": axis,
            "axis_tolerance_deg": _nonnegative(check.get("axis_tolerance_deg", 0.25), "axis_tolerance_deg"),
            "max_step_deg": _nonnegative(check.get("max_step_deg", 30.0), "max_step_deg", nonzero=True),
            "max_pivot_drift": _nonnegative(check.get("max_pivot_drift", 1e-5), "max_pivot_drift"),
        })
    if len({check["moving"] for check in joint_checks}) != len(joint_checks):
        raise ValueError("joint checks must name distinct moving nodes")
    root_step = {
        "max_root_step_deg": _nonnegative(spec.get("max_root_step_deg", 30.0), "max_root_step_deg", nonzero=True),
        "max_root_step": None if spec.get("max_root_step") is None
        else _nonnegative(spec["max_root_step"], "max_root_step", nonzero=True),
        "max_root_step_size_fraction": _nonnegative(
            spec.get("max_root_step_size_fraction", 1.0), "max_root_step_size_fraction", nonzero=True),
    }
    for part in parts:
        for key in ("max_root_step", "max_root_step_deg"):
            if part.get(key) is not None:
                _nonnegative(part[key], f"parts[].{key}", nonzero=True)
    anchors = {_object_name(part["anchor"]) for part in parts if part.get("anchor") is not None}
    anchors.update(check[field] for check in joint_checks for field in ("moving", "relative_to"))
    expected_poses = {}
    if "expected_poses" in spec:
        path = Path(spec["expected_poses"]["path"]).resolve(strict=True)
        track = json.loads(path.read_text(encoding="utf-8-sig"))
        if track.get("units") != "mm":
            raise ValueError("expected_poses supports the native CAD track in mm")
        nodes = spec["expected_poses"].get("nodes", {})
        if not isinstance(nodes, dict) or not nodes:
            raise ValueError("expected_poses.nodes must map Blender nodes to CAD transform IDs")
        canonical_frames = {item["frame"]: item["transforms"] for item in track["frames"]}
        if len(canonical_frames) != len(track["frames"]):
            raise ValueError("expected CAD track has duplicate frame numbers")
        for frame in range(first, last + 1):
            if frame not in canonical_frames:
                raise ValueError(f"expected CAD track lacks frame {frame}")
            expected_poses[frame] = {}
            for blender_name, cad_id in nodes.items():
                if cad_id not in canonical_frames[frame]:
                    raise ValueError(f"expected CAD track lacks {cad_id} at frame {frame}")
                expected_poses[frame][_object_name(blender_name)] = _matrix(canonical_frames[frame][cad_id])
        anchors.update(nodes)
    return {
        "frames": list(range(first, last + 1)),
        "parts": parts,
        "roots": part_roots,
        "anchors": sorted(anchors),
        "coupled": couples,
        "joint_checks": joint_checks,
        "expected_poses": expected_poses,
        "exclude_if_property": _object_name(spec["exclude_if_property"]) if "exclude_if_property" in spec else None,
        "audit_scene_meshes": audit_scene_meshes,
        "root_step": root_step,
        "linear_tolerance": _nonnegative(spec.get("linear_tolerance", 1e-5), "linear_tolerance"),
        "matrix_tolerance": _nonnegative(spec.get("matrix_tolerance", 1e-5), "matrix_tolerance", nonzero=True),
        "coordinate_resolution": _nonnegative(
            spec.get("coordinate_resolution", 1e-8), "coordinate_resolution", nonzero=True
        ),
    }


def _rotation(linear):
    u, _, vh = np.linalg.svd(linear)
    return u @ vh


def _angle(rotation):
    return math.degrees(math.acos(float(np.clip((np.trace(rotation) - 1) / 2, -1, 1))))


def _signed_angle(rotation, axis):
    skew = rotation - rotation.T
    sine = axis @ np.array([skew[2, 1], skew[0, 2], skew[1, 0]]) / 2
    return math.degrees(math.atan2(sine, (np.trace(rotation) - 1) / 2))


def _matrix(record):
    matrix = np.asarray(record, dtype=float)
    if matrix.shape != (4, 4) or not np.isfinite(matrix).all() or not np.allclose(matrix[3], [0, 0, 0, 1]):
        raise ValueError("Blender did not produce a finite affine 4x4 matrix")
    return matrix


def _relative(pole, member):
    return np.linalg.solve(pole, member)


def _invertible(matrix):
    return np.linalg.slogdet(matrix[:3, :3])[0] != 0


def _mesh_table(groups, root):
    return {mesh["name"]: mesh for mesh in groups[root]["meshes"]}


def _part_size(group):
    """World bounding-box diagonal of a part from per-mesh local bounds; None if any mesh lacks bounds."""
    corners = []
    for mesh in group["meshes"]:
        bounds = mesh.get("bounds")
        if bounds is None:
            return None
        low, high = np.asarray(bounds[0], dtype=float), np.asarray(bounds[1], dtype=float)
        if low.shape != (3,) or high.shape != (3,) or not (np.isfinite(low).all() and np.isfinite(high).all()):
            raise ValueError("mesh bounds must be two finite 3-vectors")
        world = _matrix(mesh["matrix"])
        for x in (low[0], high[0]):
            for y in (low[1], high[1]):
                for z in (low[2], high[2]):
                    corners.append(world[:3, :3] @ np.array([x, y, z]) + world[:3, 3])
    if not corners:
        return None
    corners = np.asarray(corners)
    return float(np.linalg.norm(corners.max(axis=0) - corners.min(axis=0)))


def _pose_constraints(setup):
    """Map each part root to how its pose is tied to something the audit checks (empty: unconstrained)."""
    absolute = {name for poses in setup["expected_poses"].values() for name in poses}
    jointed = {check["moving"]: check["relative_to"] for check in setup["joint_checks"]}

    def node_reasons(name):
        reasons = []
        if name in absolute:
            reasons.append(f"expected_pose:{name}")
        if name in jointed:
            reasons.append(f"joint_check:{name}->{jointed[name]}")
        return reasons

    reasons = {}
    for part in setup["parts"]:
        root, anchor = part["root"], part.get("anchor")
        own = node_reasons(root)
        if anchor is not None:
            own += [f"anchor:{anchor}/{reason}" for reason in node_reasons(anchor)]
        reasons[root] = own
    changed = True
    while changed:
        changed = False
        for check in setup["coupled"]:
            leader, follower = check["leader"], check["follower"]
            if reasons[leader] and not reasons[follower]:
                reasons[follower] = [f"coupled_to:{leader}"]
                changed = True
    return reasons


def audit_blender_conservation(export: dict[str, Any], spec: dict[str, Any]) -> dict[str, Any]:
    """Audit an independent Blender worker export against the declared scope."""
    setup = _normalize(spec)
    expected_frames = setup["frames"]
    frames = export["candidate"]["frames"]
    frame_ids = [frame["frame"] for frame in frames]
    bind = export["reference"]
    issues = []
    poses = {check["moving"]: [] for check in setup["joint_checks"]}
    previous_joint_relative = {}
    counts = {}
    max_local_error = {}
    max_anchor_error = {}
    max_expected_pose_error = {}

    def fail(code, frame, subject, **detail):
        issues.append({"code": code, "frame": frame, "subject": subject, **detail})

    def matrix_delta(expected, actual, frame, name, code):
        offset = float(np.linalg.norm(expected[:3, 3] - actual[:3, 3]))
        linear = float(np.abs(expected[:3, :3] - actual[:3, :3]).max())
        if offset > setup["linear_tolerance"] or linear > setup["matrix_tolerance"]:
            fail(code, frame, name, offset=offset, max_linear_entry_difference=linear)
        return max(offset, linear)

    if frame_ids != expected_frames:
        fail("frame_coverage", None, "animation", expected=expected_frames, actual=frame_ids)
    if bind["frame"] != expected_frames[0]:
        fail("reference_frame_mismatch", bind["frame"], "reference", expected=expected_frames[0])
    all_bound_meshes = set()
    for part in setup["parts"]:
        root = part["root"]
        if root not in bind["groups"]:
            fail("missing_reference_part", bind["frame"], root)
            continue
        meshes = set(_mesh_table(bind["groups"], root))
        if not meshes:
            fail("empty_reference_part", bind["frame"], root)
        if part.get("expected_meshes") is not None and meshes != set(part["expected_meshes"]):
            fail("reference_mesh_membership", bind["frame"], root, actual=sorted(meshes))
        if duplicates := meshes & all_bound_meshes:
            fail("overlapping_part_roots", bind["frame"], root, meshes=sorted(duplicates))
        all_bound_meshes.update(meshes)
        counts[root] = len(meshes)
    coupling_error = {}
    root_step = setup["root_step"]
    step_limits = {}
    translation_unchecked = []
    for part in setup["parts"]:
        root = part["root"]
        size = _part_size(bind["groups"][root]) if root in bind["groups"] else None
        translation = part.get("max_root_step", root_step["max_root_step"])
        source = "explicit" if translation is not None else None
        if translation is None and size is not None and size > 0:
            translation, source = root_step["max_root_step_size_fraction"] * size, "size_fraction"
        if translation is None:
            translation_unchecked.append(root)
        step_limits[root] = {"translation": translation, "translation_source": source,
                             "rotation_deg": float(part.get("max_root_step_deg", root_step["max_root_step_deg"])),
                             "part_size": size}
    previous_root = {}
    max_root_step = {}
    pose_constraints = _pose_constraints(setup)
    unconstrained = sorted(root for root, reasons in pose_constraints.items() if not reasons)
    for frame in frames:
        ident, groups = frame["frame"], frame["groups"]
        anchors = {name: _matrix(mat) for name, mat in frame["anchors"].items()}
        matrices = {name: _matrix(row["matrix"]) for name, row in groups.items()}
        if setup["audit_scene_meshes"]:
            observed = set(frame["scene_mesh_inventory"])
            grouped = {mesh["name"] for group in groups.values() for mesh in group["meshes"]}
            if observed != grouped:
                fail("ungrouped_scene_meshes", ident, "scene", ungrouped=sorted(observed - grouped),
                     not_in_inventory=sorted(grouped - observed))
            excluded = set(frame["excluded_scene_meshes"])
            excluded_at_bind = set(bind["excluded_scene_meshes"])
            if excluded != excluded_at_bind:
                fail("excluded_mesh_inventory_changed", ident, "scene", removed=sorted(excluded_at_bind - excluded),
                     added=sorted(excluded - excluded_at_bind))
        for name in setup["anchors"]:
            if name not in anchors or name not in bind["anchors"]:
                fail("missing_anchor", ident, name)
            elif not all(_invertible(mat) for mat in (anchors[name], _matrix(bind["anchors"][name]))):
                fail("singular_anchor_transform", ident, name)
                anchors.pop(name)
        for name, target in setup["expected_poses"].get(ident, {}).items():
            if name in anchors:
                error = matrix_delta(target, anchors[name], ident, name, "does_not_follow_native_cad_pose")
                max_expected_pose_error[name] = max(max_expected_pose_error.get(name, 0.0), error)
        for part in setup["parts"]:
            root, anchor = part["root"], part.get("anchor")
            if root not in groups:
                fail("missing_part", ident, root)
                continue
            if root not in bind["groups"]:
                continue
            actual = _mesh_table(groups, root)
            reference = _mesh_table(bind["groups"], root)
            if actual.keys() != reference.keys():
                fail("mesh_membership", ident, root, missing=sorted(reference.keys() - actual.keys()),
                     extra=sorted(actual.keys() - reference.keys()))
            reference_root = _matrix(bind["groups"][root]["matrix"])
            current_root = matrices[root]
            if not all(_invertible(mat) for mat in (reference_root, current_root)):
                fail("singular_part_transform", ident, root)
                matrices.pop(root)
                previous_root.pop(root, None)
                continue
            if root in previous_root:
                before = previous_root[root]
                moved = float(np.linalg.norm(current_root[:3, 3] - before[:3, 3]))
                turned = _angle(_rotation(current_root[:3, :3]) @ _rotation(before[:3, :3]).T)
                limit = step_limits[root]
                record = max_root_step.setdefault(root, {"translation": 0.0, "rotation_deg": 0.0})
                record["translation"] = max(record["translation"], moved)
                record["rotation_deg"] = max(record["rotation_deg"], turned)
                if (limit["translation"] is not None and moved > limit["translation"]) or turned > limit["rotation_deg"]:
                    fail("root_pose_jump", ident, root, translation=moved, rotation_deg=turned,
                         translation_limit=limit["translation"], rotation_limit_deg=limit["rotation_deg"])
            previous_root[root] = current_root
            if anchor is not None and anchor in anchors and anchor in bind["anchors"]:
                error = matrix_delta(
                    _relative(_matrix(bind["anchors"][anchor]), reference_root),
                    _relative(anchors[anchor], current_root), ident, root, "part_left_rigid_anchor",
                )
                max_anchor_error[root] = max(max_anchor_error.get(root, 0.0), error)
            for name in sorted(actual.keys() & reference.keys()):
                mesh, previous = actual[name], reference[name]
                if mesh["geometry_hash"] != previous["geometry_hash"]:
                    fail("evaluated_geometry_changed", ident, name)
                if not mesh["vertices"] or not mesh["faces"]:
                    fail("empty_evaluated_mesh", ident, name)
                for flag in ("viewport_visible", "render_enabled"):
                    if mesh[flag] != previous[flag] or (part.get("require_visible", True) and not mesh[flag]):
                        fail("visibility_changed_or_disabled", ident, name, flag=flag, observed=mesh[flag])
                old_world, new_world = _matrix(previous["matrix"]), _matrix(mesh["matrix"])
                if _invertible(old_world):
                    linear = new_world[:3, :3] @ np.linalg.inv(old_world[:3, :3])
                    is_rigid = np.allclose(linear.T @ linear, np.eye(3), rtol=0, atol=setup["matrix_tolerance"])
                    if not is_rigid or np.linalg.det(linear) < 0:
                        fail("world_scale_shear_or_reflection", ident, name)
                else:
                    fail("singular_reference_mesh_transform", ident, name)
                error = matrix_delta(
                    _relative(reference_root, old_world), _relative(current_root, new_world),
                    ident, name, "mesh_left_rigid_part",
                )
                max_local_error[root] = max(max_local_error.get(root, 0.0), error)

        for check in setup["coupled"]:
            leader, follower = check["leader"], check["follower"]
            if not all(name in matrices and name in bind["groups"] for name in (leader, follower)):
                continue
            original = _relative(_matrix(bind["groups"][leader]["matrix"]), _matrix(bind["groups"][follower]["matrix"]))
            error = matrix_delta(
                original, _relative(matrices[leader], matrices[follower]), ident, follower, "coupling_relative_pose_changed"
            )
            key = f"{leader} -> {follower}"
            coupling_error[key] = max(coupling_error.get(key, 0.0), error)

        for check in setup["joint_checks"]:
            moving, pole = check["moving"], check["relative_to"]
            if not all(name in anchors and name in bind["anchors"] for name in (moving, pole)):
                continue
            original = _relative(_matrix(bind["anchors"][pole]), _matrix(bind["anchors"][moving]))
            current = _relative(anchors[pole], anchors[moving])
            delta = current[:3, :3] @ np.linalg.inv(original[:3, :3])
            rotation = _rotation(delta)
            angle = _angle(rotation)
            drift = float(np.linalg.norm(original[:3, 3] - current[:3, 3]))
            pose = {"frame": ident, "angle_deg": angle, "pivot_drift": drift}
            axis = check["axis"]
            if axis is not None:
                angle = _signed_angle(rotation, axis)
                axis_error = math.degrees(math.acos(float(np.clip(axis @ rotation @ axis, -1, 1))))
                pose.update(signed_angle_deg=angle, axis_error_deg=axis_error)
                if axis_error > check["axis_tolerance_deg"]:
                    fail("joint_axis_direction", ident, moving, observed=axis_error, limit=check["axis_tolerance_deg"])
            poses[moving].append(pose)
            if drift > check["max_pivot_drift"]:
                fail("joint_pivot_drift", ident, moving, observed=drift, limit=check["max_pivot_drift"])
            if moving in previous_joint_relative:
                step = _angle(_rotation(current[:3, :3] @ np.linalg.inv(previous_joint_relative[moving])))
                if step > check["max_step_deg"]:
                    fail("joint_angle_jump", ident, moving, observed=step, limit=check["max_step_deg"])
            previous_joint_relative[moving] = current[:3, :3]
            if ident in check["samples"]:
                target = check["samples"][ident]
                error_deg = abs((angle - target + 180) % 360 - 180)
                if error_deg > check["angle_tolerance_deg"]:
                    fail("joint_angle_target", ident, moving, observed=angle, target=target)

    return {
        "status": "fail" if issues else "not_checked" if unconstrained else "pass",
        "coverage": {
            "root_pose_step": "every_part_root_between_consecutive_frames",
            "root_step_translation_not_checked": translation_unchecked,
            "pose_unconstrained_parts": unconstrained,
            "frames": "every_integer_frame_in_declared_interval",
            "geometry": "independent_Blender_evaluated_local_mesh",
            "visibility": "view_layer_and_render_enable_flags",
            "reference": "same_scene_bind_inventory" if export["candidate"]["source"] == export["reference_source"]
                         else "independent_reference_file",
            "cad_geometry_equivalence": "not_checked",
            "cad_pose_agreement": "explicit_Blender_nodes_against_native_world_matrices"
                                  if setup["expected_poses"] else "not_checked",
            "excluded_mesh_property": setup["exclude_if_property"],
            "scene_mesh_inventory": "all_scene_mesh_objects" if setup["audit_scene_meshes"] else "registered_parts_only",
            "continuous_between_frames": "not_checked",
            "physical_mate_switch_and_lock_force": "not_checked",
        },
        "summary": {
            "frame_count": len(frames),
            "expected_frame_count": len(expected_frames),
            "mesh_count_by_part": counts,
            "excluded_scene_mesh_count": len(bind.get("excluded_scene_meshes", [])),
            "issue_count": len(issues),
            "first_issues": issues[:8],
            "max_coupling_error": coupling_error,
            "max_mesh_relative_error_by_part": max_local_error,
            "max_anchor_relative_error_by_part": max_anchor_error,
            "max_expected_pose_error_by_node": max_expected_pose_error,
            "max_root_step_by_part": max_root_step,
            "root_step_limits": step_limits,
            "pose_constraints_by_part": pose_constraints,
        },
        "issues": issues,
        "joint_angles": poses,
    }


def review_blender_conservation(spec: dict[str, Any], output_dir: str | Path) -> dict[str, Any]:
    """Run Blender headless, then check evaluated identity, pose and visibility."""
    setup = _normalize(spec)
    source = Path(spec["blend_path"]).expanduser().resolve()
    reference = Path(spec.get("reference_blend_path", source)).expanduser().resolve()
    for path in (source, reference):
        if path.suffix.lower() != ".blend" or not path.is_file():
            raise ValueError(f"Blender conservation needs a readable .blend file: {path}")
    output_dir = Path(output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    request_path = output_dir / "blender-conservation-request.json"
    export_path = output_dir / "blender-conservation-evaluated.json"
    report_path = output_dir / "blender-conservation-report.json"
    log_path = output_dir / "blender-conservation.log"
    request = {
        **{key: setup[key] for key in (
            "frames", "roots", "anchors", "coordinate_resolution", "exclude_if_property", "audit_scene_meshes",
        )},
        "blend_path": str(source), "reference_blend_path": str(reference), "export_path": str(export_path),
    }
    request_path.write_text(json.dumps(request, ensure_ascii=False), encoding="utf-8")
    blender = find_blender_executable(spec)
    command = [
        str(blender), "--background", "--factory-startup", "--disable-autoexec", "--python-exit-code", "1",
        "--python", str(Path(__file__).with_name("blender_conservation_worker.py")), "--", str(request_path),
    ]
    timeout = _nonnegative(spec.get("timeout", 180), "timeout", nonzero=True)
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    with log_path.open("wb") as log:
        process = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                 timeout=timeout, creationflags=flags)
    if process.returncode != 0 or not export_path.is_file():
        raise RuntimeError(f"Blender conservation evaluation failed: {log_path}")
    export = json.loads(export_path.read_text(encoding="utf-8"))
    result = audit_blender_conservation(export, spec)
    result.update(
        evaluated_path=str(export_path), evidence_path=str(report_path),
        blend_path=str(source), reference_blend_path=str(reference), blender=export["blender"],
        spec=spec,
    )
    report_path.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    return result
