"""Joint forward kinematics and motion propagation for mechanical scenes.

The scene schema is defined in ``docs/IMPLEMENTATION.md``.  This module is the
single source of truth for the transform tree, joint coordinates and the
gear/screw/slider-crank propagation rules.  It is deliberately dependency-free
(stdlib only) so the contract can be reasoned about and unit tested before the
heavy CAD packages are imported.

Coordinate conventions
----------------------
* Lengths are millimetres.  Joint coordinates for revolute joints are radians
  and for prismatic joints are millimetres.
* Static ``pose.rotation`` is XYZ degrees and is interpreted as extrinsic
  rotations about the fixed world axes: ``R = Rz(rz) @ Ry(ry) @ Rx(rx)``.
* World transforms are 4x4 homogeneous matrices mapping column vectors, i.e.
  ``p_world = M @ p_local`` with translation in the fourth column.
* Primitive/world axes are right-handed.  A joint's ``origin``/``axis`` are
  expressed in the parent instance frame; the joint motion is applied directly
  about/along that parent-frame axis (revolute rotates about ``axis``, prismatic
  translates along ``axis``).  At ``q = 0`` the motion is identity, so the child
  keeps its static ``pose`` orientation with no hidden axis-frame rotation.
"""

from __future__ import annotations

import json
import math
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

# ---------------------------------------------------------------------------
# Public constants
# ---------------------------------------------------------------------------

MANIFEST_SCHEMA = "mechharness.manifest/v1"

JOINT_TYPES = ("fixed", "revolute", "prismatic")
TRANSMISSION_TYPES = ("gear", "screw", "slider_crank")
RELATION_TYPES = JOINT_TYPES + TRANSMISSION_TYPES

# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------


class KinematicsError(Exception):
    """Base class for every explicit kinematics failure."""


class MissingReferenceError(KinematicsError):
    """A referenced definition/instance/joint does not exist or is ambiguous."""


class UnsupportedRelationError(KinematicsError):
    """A relation type or a transmission/joint combination is not supported."""


class CycleError(KinematicsError):
    """A cycle was found in the instance transform tree or transmission graph."""


class ConflictError(KinematicsError):
    """Two sources try to drive the same joint/output, or a fixed joint is driven."""


class UnresolvedDependencyError(KinematicsError):
    """A transmission depends on a joint that is not actuated or resolved."""


# ---------------------------------------------------------------------------
# Small 4x4 matrix helpers (pure Python, column-vector convention)
# ---------------------------------------------------------------------------


def _identity() -> List[List[float]]:
    return [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def _mul(a: Sequence[Sequence[float]], b: Sequence[Sequence[float]]) -> List[List[float]]:
    return [
        [
            sum(a[i][k] * b[k][j] for k in range(4))
            for j in range(4)
        ]
        for i in range(4)
    ]


def _translation(x: float, y: float, z: float) -> List[List[float]]:
    return [
        [1.0, 0.0, 0.0, x],
        [0.0, 1.0, 0.0, y],
        [0.0, 0.0, 1.0, z],
        [0.0, 0.0, 0.0, 1.0],
    ]


def _rot_x(rad: float) -> List[List[float]]:
    c, s = math.cos(rad), math.sin(rad)
    return [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, c, -s, 0.0],
        [0.0, s, c, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def _rot_y(rad: float) -> List[List[float]]:
    c, s = math.cos(rad), math.sin(rad)
    return [
        [c, 0.0, s, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [-s, 0.0, c, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def _rot_z(rad: float) -> List[List[float]]:
    c, s = math.cos(rad), math.sin(rad)
    return [
        [c, -s, 0.0, 0.0],
        [s, c, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def _vec3(value: Any, what: str) -> List[float]:
    if isinstance(value, (list, tuple)) and len(value) == 3:
        try:
            return [float(x) for x in value]
        except (TypeError, ValueError):
            pass
    raise KinematicsError(f"{what} must be a 3-element numeric list, got {value!r}")


def _normalize(v: List[float], what: str = "vector") -> List[float]:
    n = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if n <= 0.0:
        raise KinematicsError(f"{what} must be non-zero length")
    return [v[0] / n, v[1] / n, v[2] / n]


def _cross(a: List[float], b: List[float]) -> List[float]:
    return [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]


def _orthonormal(z: List[float]) -> Tuple[List[float], List[float], List[float]]:
    """Return a right-handed orthonormal basis whose z axis is ``z``.

    The x/y axes are deterministic and degenerate to the world axes when ``z``
    is parallel to world z, so a joint on the default ``[0, 0, 1]`` axis gets an
    identity frame (no hidden rotation of the child's offset).
    """
    z = _normalize(z, "axis")
    if z[2] > 0.9999:
        return [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], z
    if z[2] < -0.9999:
        return [-1.0, 0.0, 0.0], [0.0, 1.0, 0.0], z
    x = _normalize(_cross([0.0, 0.0, 1.0], z), "axis")
    y = _cross(z, x)
    return x, y, z


def _rot_axis(axis: Sequence[float], rad: float) -> List[List[float]]:
    """Rotation by ``rad`` about a parent-frame axis (Rodrigues, column vectors)."""
    x, y, z = _normalize(_vec3(axis, "axis"), "axis")
    c = math.cos(rad)
    s = math.sin(rad)
    t = 1.0 - c
    return [
        [t * x * x + c, t * x * y - s * z, t * x * z + s * y, 0.0],
        [t * x * y + s * z, t * y * y + c, t * y * z - s * x, 0.0],
        [t * x * z - s * y, t * y * z + s * x, t * z * z + c, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def _translation_axis(axis: Sequence[float], distance: float) -> List[List[float]]:
    """Translation by ``distance`` along a parent-frame axis."""
    x, y, z = _normalize(_vec3(axis, "axis"), "axis")
    return _translation(x * distance, y * distance, z * distance)


def frame_from_origin_axis(
    origin: Sequence[float], axis: Sequence[float]
) -> List[List[float]]:
    """Build a 4x4 matrix from a local origin and a z-axis direction.

    This helper is not used by the joint solver: joint motion is applied about
    ``axis`` directly in the parent frame so its zero orientation cancels.
    """
    o = _vec3(origin, "origin")
    a = _vec3(axis, "axis")
    x, y, z = _orthonormal(a)
    return [
        [x[0], y[0], z[0], o[0]],
        [x[1], y[1], z[1], o[1]],
        [x[2], y[2], z[2], o[2]],
        [0.0, 0.0, 0.0, 1.0],
    ]


def euler_xyz_deg(rx: float, ry: float, rz: float) -> List[List[float]]:
    """Return R = Rz(rz) @ Ry(ry) @ Rx(rx) from XYZ degrees."""
    return _mul(_rot_z(math.radians(rz)), _mul(_rot_y(math.radians(ry)), _rot_x(math.radians(rx))))


def pose_matrix(pose: Optional[Dict[str, Any]]) -> List[List[float]]:
    """Build a 4x4 matrix from ``{"position": [x,y,z], "rotation": [rx,ry,rz]}``.

    ``rotation`` is XYZ degrees and may be omitted (identity).  The position is
    applied before the rotation: ``M = Translation(position) @ Rotation``.
    """
    pose = pose or {}
    position = _vec3(pose.get("position", [0.0, 0.0, 0.0]), "pose.position")
    rotation = pose.get("rotation", [0.0, 0.0, 0.0])
    rotation = _vec3(rotation, "pose.rotation")
    return _mul(_translation(*position), euler_xyz_deg(*rotation))


def matrix_to_euler_xyz_deg(m: Sequence[Sequence[float]]) -> List[float]:
    """Inverse of :func:`euler_xyz_deg` (returns XYZ degrees), handling gimbal lock."""
    sy = math.hypot(m[0][0], m[1][0])
    if sy < 1e-9:
        rx = 0.0
        ry = math.degrees(math.atan2(-m[2][0], sy))
        rz = math.degrees(math.atan2(-m[0][1], m[1][1]))
        return [rx, ry, rz]
    rz = math.degrees(math.atan2(m[1][0], m[0][0]))
    ry = math.degrees(math.atan2(-m[2][0], sy))
    rx = math.degrees(math.atan2(m[2][1], m[2][2]))
    return [rx, ry, rz]


def apply_transform(m: Sequence[Sequence[float]], point: Sequence[float]) -> List[float]:
    """Transform a 3D point by a 4x4 matrix."""
    p = _vec3(point, "point")
    return [
        m[0][0] * p[0] + m[0][1] * p[1] + m[0][2] * p[2] + m[0][3],
        m[1][0] * p[0] + m[1][1] * p[1] + m[1][2] * p[2] + m[1][3],
        m[2][0] * p[0] + m[2][1] * p[1] + m[2][2] * p[2] + m[2][3],
    ]


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


def _unique(items: Iterable[Dict[str, Any]], kind: str) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for item in items:
        if not isinstance(item, dict):
            raise KinematicsError(f"every {kind} must be a dict, got {item!r}")
        key = item.get("id")
        if not isinstance(key, str) or not key:
            raise KinematicsError(f"every {kind} needs a non-empty string 'id', got {item!r}")
        if key in out:
            raise ConflictError(f"duplicate {kind} id {key!r}")
        out[key] = item
    return out


def validate_scene(scene: Dict[str, Any]) -> Dict[str, Any]:
    """Validate scene references/cycles/types and return index maps.

    Structural errors (missing/ambiguous references, duplicate ids, tree or
    transmission cycles, unsupported relation types, an instance driven by more
    than one joint, or a joint driven by more than one transmission) raise the
    corresponding :class:`KinematicsError`.  Motion-specific conflicts such as a
    driver colliding with a transmission output are checked in :func:`solve`.
    """
    if not isinstance(scene, dict):
        raise KinematicsError(f"scene must be a dict, got {type(scene).__name__}")

    definitions = _unique(scene.get("definitions") or [], "definition")
    instances = _unique(scene.get("instances") or [], "instance")
    relations = _unique(scene.get("relations") or [], "relation")

    for inst in instances.values():
        did = inst.get("definition_id")
        if did not in definitions:
            raise MissingReferenceError(
                f"instance {inst['id']!r} references missing definition {did!r}"
            )
        parent_id = inst.get("parent_id")
        if parent_id is not None and parent_id not in instances:
            raise MissingReferenceError(
                f"instance {inst['id']!r} references missing parent {parent_id!r}"
            )

    joints: Dict[str, Dict[str, Any]] = {}
    transmissions: List[Dict[str, Any]] = []
    incoming_joint: Dict[str, Dict[str, Any]] = {}
    incoming_transmission: Dict[str, Dict[str, Any]] = {}

    for rel in relations.values():
        rtype = rel.get("type")
        if rtype not in RELATION_TYPES:
            raise UnsupportedRelationError(
                f"relation {rel['id']!r} has unsupported type {rtype!r}; "
                f"expected one of {RELATION_TYPES}"
            )
        if rtype in JOINT_TYPES:
            parent = rel.get("parent")
            child = rel.get("child")
            if parent not in instances:
                raise MissingReferenceError(
                    f"joint {rel['id']!r} references missing parent instance {parent!r}"
                )
            if child not in instances:
                raise MissingReferenceError(
                    f"joint {rel['id']!r} references missing child instance {child!r}"
                )
            if child in incoming_joint:
                raise ConflictError(
                    f"instance {child!r} is driven by more than one joint "
                    f"({incoming_joint[child]['id']!r} and {rel['id']!r})"
                )
            joints[rel["id"]] = rel
            incoming_joint[child] = rel
        else:
            transmissions.append(rel)

    # Transmission endpoints must reference existing base joints.
    for rel in transmissions:
        for field in ("input", "output"):
            jid = rel.get(field)
            if jid not in joints:
                raise MissingReferenceError(
                    f"transmission {rel['id']!r} {field} references unknown joint {jid!r}"
                )

    # At most one transmission may write a joint (the same output cannot have
    # two competing sources), and every transmission chain must be acyclic.
    for rel in transmissions:
        out = rel["output"]
        if out in incoming_transmission:
            raise ConflictError(
                f"joint {out!r} is driven by more than one transmission "
                f"({incoming_transmission[out]['id']!r} and {rel['id']!r})"
            )
        incoming_transmission[out] = rel

    _check_transmission_types(joints, transmissions)
    _check_transmission_cycles(joints, transmissions)
    _check_instance_tree_cycles(instances, incoming_joint)

    return {
        "definitions": definitions,
        "instances": instances,
        "relations": relations,
        "joints": joints,
        "transmissions": transmissions,
        "incoming_joint": incoming_joint,
        "incoming_transmission": incoming_transmission,
    }


def _check_transmission_types(
    joints: Dict[str, Dict[str, Any]], transmissions: List[Dict[str, Any]]
) -> None:
    """Revolute/prismatic compatibility for gear/screw/slider_crank."""
    for rel in transmissions:
        rtype = rel["type"]
        inp = joints[rel["input"]]["type"]
        out = joints[rel["output"]]["type"]
        if rtype == "gear":
            if inp != "revolute" or out != "revolute":
                raise UnsupportedRelationError(
                    f"gear {rel['id']!r} requires revolute input and output, "
                    f"got {inp!r} -> {out!r}"
                )
        elif rtype in ("screw", "slider_crank"):
            if inp != "revolute" or out != "prismatic":
                raise UnsupportedRelationError(
                    f"{rtype} {rel['id']!r} requires revolute input and prismatic output, "
                    f"got {inp!r} -> {out!r}"
                )


def _check_transmission_cycles(
    joints: Dict[str, Dict[str, Any]], transmissions: List[Dict[str, Any]]
) -> None:
    """Kahn topological sort over the transmission input->output graph."""
    indegree = {jid: 0 for jid in joints}
    adjacency: Dict[str, List[str]] = {jid: [] for jid in joints}
    for rel in transmissions:
        adjacency[rel["input"]].append(rel["output"])
        indegree[rel["output"]] += 1

    queue = [jid for jid, d in indegree.items() if d == 0]
    seen = 0
    while queue:
        jid = queue.pop(0)
        seen += 1
        for out in adjacency[jid]:
            indegree[out] -= 1
            if indegree[out] == 0:
                queue.append(out)
    if seen != len(joints):
        raise CycleError("transmission graph contains a cycle")


def _check_instance_tree_cycles(
    instances: Dict[str, Dict[str, Any]], incoming_joint: Dict[str, Dict[str, Any]]
) -> None:
    """Detect cycles in the transform-parent graph (joint parent or tree parent)."""

    def transform_parent(iid: str) -> Optional[str]:
        joint = incoming_joint.get(iid)
        if joint is not None:
            return joint["parent"]
        return instances[iid].get("parent_id")

    state: Dict[str, int] = {}

    def visit(iid: str) -> None:
        marker = state.get(iid, 0)
        if marker == 1:
            raise CycleError(f"instance transform cycle at {iid!r}")
        if marker == 2:
            return
        state[iid] = 1
        parent = transform_parent(iid)
        if parent is not None:
            visit(parent)
        state[iid] = 2

    for iid in instances:
        visit(iid)


# ---------------------------------------------------------------------------
# Joint coordinate solving
# ---------------------------------------------------------------------------


def _joint_motion(rtype: str, q: float, axis: Sequence[float]) -> List[List[float]]:
    if rtype == "revolute":
        return _rot_axis(axis, q)
    if rtype == "prismatic":
        return _translation_axis(axis, q)
    return _identity()  # fixed


def _transmission_value(rel: Dict[str, Any], input_q: float) -> float:
    rtype = rel["type"]
    if rtype == "gear":
        return float(rel.get("ratio", 1.0)) * input_q + float(rel.get("phase", 0.0))
    if rtype == "screw":
        lead = float(rel.get("lead", 1.0))
        return lead * input_q / (2.0 * math.pi)
    if rtype == "slider_crank":
        radius = float(rel.get("radius", 0.0))
        rod_length = float(rel.get("rod_length", 0.0))
        s = radius * math.sin(input_q)
        disc = rod_length * rod_length - s * s
        if disc < 0.0:
            raise KinematicsError(
                f"slider_crank {rel['id']!r} is geometrically impossible for input {input_q!r}"
            )
        return radius * math.cos(input_q) + math.sqrt(disc)
    raise UnsupportedRelationError(f"unsupported transmission type {rtype!r}")


def _topological_transmissions(
    joints: Dict[str, Dict[str, Any]],
    transmissions: List[Dict[str, Any]],
    incoming_transmission: Dict[str, Dict[str, Any]],
) -> List[str]:
    """Return base-joint ids in propagation order (inputs before their outputs)."""
    indegree = {jid: 0 for jid in joints}
    adjacency: Dict[str, List[str]] = {jid: [] for jid in joints}
    for rel in transmissions:
        adjacency[rel["input"]].append(rel["output"])
        indegree[rel["output"]] += 1
    queue = [jid for jid, d in indegree.items() if d == 0]
    order: List[str] = []
    while queue:
        jid = queue.pop(0)
        order.append(jid)
        for out in adjacency[jid]:
            indegree[out] -= 1
            if indegree[out] == 0:
                queue.append(out)
    if len(order) != len(joints):
        raise CycleError("transmission graph contains a cycle")
    return order


def solve(
    scene: Dict[str, Any], drivers: Optional[Dict[str, float]] = None
) -> Tuple[Dict[str, float], Dict[str, List[List[float]]], List[Dict[str, Any]]]:
    """Resolve joint coordinates and instance world transforms.

    Returns ``(coordinates, transforms, issues)``.  Structural failures raise;
    limit violations are returned as ``issues`` and the value is clamped.
    """
    idx = validate_scene(scene)
    joints = idx["joints"]
    instances = idx["instances"]
    transmissions = idx["transmissions"]
    incoming_joint = idx["incoming_joint"]
    incoming_transmission = idx["incoming_transmission"]

    drivers = dict(drivers or {})

    # Driver keys must be base joints.
    for jid in drivers:
        if jid not in joints:
            raise MissingReferenceError(f"driver references unknown joint {jid!r}")
        if joints[jid]["type"] == "fixed":
            raise ConflictError(f"fixed joint {jid!r} cannot be driven")
    for out in incoming_transmission:
        if out in drivers:
            raise ConflictError(
                f"joint {out!r} is both driven directly and driven by transmission "
                f"{incoming_transmission[out]['id']!r}"
            )

    # Initial values: fixed -> 0, driven -> driver, others rest at 0 until resolved.
    coordinates: Dict[str, float] = {}
    resolved: Dict[str, bool] = {}
    for jid, rel in joints.items():
        if rel["type"] == "fixed":
            coordinates[jid] = 0.0
            resolved[jid] = True
        elif jid in drivers:
            coordinates[jid] = float(drivers[jid])
            resolved[jid] = True
        else:
            coordinates[jid] = 0.0
            resolved[jid] = False

    # Propagate transmissions in topological order.
    order = _topological_transmissions(joints, transmissions, incoming_transmission)
    for jid in order:
        rel = incoming_transmission.get(jid)
        if rel is None:
            continue
        inp = rel["input"]
        if not resolved[inp]:
            raise UnresolvedDependencyError(
                f"transmission {rel['id']!r} depends on joint {inp!r}, which is not "
                f"actuated (no driver and no upstream transmission)"
            )
        coordinates[jid] = _transmission_value(rel, coordinates[inp])
        resolved[jid] = True

    # Apply limits to the final joint coordinates and report violations.
    issues: List[Dict[str, Any]] = []
    for jid, rel in joints.items():
        limits = rel.get("limits")
        if not limits or rel["type"] == "fixed":
            continue
        lo, hi = float(limits[0]), float(limits[1])
        raw = coordinates[jid]
        applied = min(max(raw, lo), hi)
        if applied != raw:
            issues.append(
                {
                    "severity": "warning",
                    "code": "limit_violation",
                    "joint": jid,
                    "value": raw,
                    "limits": [lo, hi],
                    "applied": applied,
                }
            )
            coordinates[jid] = applied

    transforms = compute_instance_transforms(instances, joints, incoming_joint, coordinates)
    return coordinates, transforms, issues


def compute_instance_transforms(
    instances: Dict[str, Dict[str, Any]],
    joints: Dict[str, Dict[str, Any]],
    incoming_joint: Dict[str, Dict[str, Any]],
    coordinates: Dict[str, float],
) -> Dict[str, List[List[float]]]:
    """Compute world transforms for every instance from resolved coordinates."""
    cache: Dict[str, List[List[float]]] = {}
    visiting: set = set()

    def resolve(iid: str) -> List[List[float]]:
        if iid in cache:
            return cache[iid]
        if iid in visiting:
            raise CycleError(f"instance transform cycle at {iid!r}")
        visiting.add(iid)
        inst = instances[iid]
        pose = pose_matrix(inst.get("pose"))
        joint = incoming_joint.get(iid)
        if joint is not None:
            parent = resolve(joint["parent"])
            origin = _vec3(joint.get("origin", [0.0, 0.0, 0.0]), "origin")
            axis = joint.get("axis", [0.0, 0.0, 1.0])
            motion = _joint_motion(joint["type"], coordinates[joint["id"]], axis)
            world = _mul(
                _mul(_mul(parent, _translation(origin[0], origin[1], origin[2])), motion),
                pose,
            )
        else:
            parent_id = inst.get("parent_id")
            parent = _identity() if parent_id is None else resolve(parent_id)
            world = _mul(parent, pose)
        visiting.remove(iid)
        cache[iid] = world
        return world

    for iid in instances:
        resolve(iid)
    return cache


# ---------------------------------------------------------------------------
# Public evaluation API
# ---------------------------------------------------------------------------


def evaluate(
    scene: Dict[str, Any], drivers: Optional[Dict[str, float]] = None
) -> Dict[str, Any]:
    """Return ``{"coordinates", "transforms", "issues"}`` for a scene/manifest.

    ``drivers=None`` falls back to the scene's own ``drivers`` field.  Structural
    errors raise rather than silently returning a static-but-wrong scene.
    """
    if drivers is None:
        drivers = scene.get("drivers") or {}
    coordinates, transforms, issues = solve(scene, drivers)
    return {
        "coordinates": coordinates,
        "transforms": transforms,
        "issues": issues,
    }


def sample_motion(scene: Dict[str, Any], inputs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Evaluate a list of ``{"t": ..., "drivers": {...}}`` samples.

    Each returned item carries ``t``, ``drivers``, ``coordinates``, ``transforms``,
    ``poses`` (position + rotation matrix + XYZ degrees) and ``issues``.
    """
    default_drivers = scene.get("drivers") or {}
    samples: List[Dict[str, Any]] = []
    for item in inputs:
        if not isinstance(item, dict):
            raise KinematicsError(f"each sample must be a dict, got {item!r}")
        t = item.get("t", 0.0)
        drivers = item.get("drivers")
        if drivers is None:
            drivers = default_drivers
        coordinates, transforms, issues = solve(scene, drivers)
        poses: Dict[str, Any] = {}
        for iid, matrix in transforms.items():
            rotation = [row[:3] for row in matrix[:3]]
            poses[iid] = {
                "position": [matrix[0][3], matrix[1][3], matrix[2][3]],
                "rotation_matrix": rotation,
                "rotation_deg": matrix_to_euler_xyz_deg(rotation),
            }
        samples.append(
            {
                "t": t,
                "drivers": drivers,
                "coordinates": coordinates,
                "transforms": transforms,
                "poses": poses,
                "issues": issues,
                "limit_issues": [issue for issue in issues if issue.get("code") == "limit_violation"],
            }
        )
    return samples


__all__ = [
    "MANIFEST_SCHEMA",
    "JOINT_TYPES",
    "TRANSMISSION_TYPES",
    "RELATION_TYPES",
    "KinematicsError",
    "MissingReferenceError",
    "UnsupportedRelationError",
    "CycleError",
    "ConflictError",
    "UnresolvedDependencyError",
    "validate_scene",
    "solve",
    "evaluate",
    "sample_motion",
    "pose_matrix",
    "euler_xyz_deg",
    "matrix_to_euler_xyz_deg",
    "frame_from_origin_axis",
    "apply_transform",
    "compute_instance_transforms",
]
