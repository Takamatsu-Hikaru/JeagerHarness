"""Rigid parts of the Yellow Ressha and where each one is for a set of joint values.

A part is {piece_name: shape}.  A shape is a build123d solid, or a trimesh.Trimesh for the pebbled surfaces.
All parts are modelled in one frame in the train pose (every joint at 0): X from the nose tip to the tail,
Y = 0 on the centreline with the left side at -Y, Z up from the rail, millimetres.

    rear_car  root: rear body, its running gear, the black end frame, the pantograph
    mid_car   mid body, its running gear, the grey bellows with its tongue, the swivel disc
    nose_car  nose body and its running gear
    shoulder  the grey shoulder block with its peg
"""
import importlib
import math

import numpy as np

from cad import params

PARTS = ("rear_car", "mid_car", "nose_car", "shoulder")
SOURCES = {     # part -> [(module, function, arguments)]; a module that does not exist yet is skipped with a note
    "rear_car": [("cad.body", "build_car", ("rear",)), ("cad.gear", "build_running_gear", ("rear",)),
                 ("cad.link", "build_end_frame", ()), ("cad.pantograph", "build_pantograph", ()),
                 ("cad.trim", "build_trim", ("rear",))],
    "mid_car": [("cad.body", "build_car", ("mid",)), ("cad.gear", "build_running_gear", ("mid",)),
                ("cad.link", "build_link", ()), ("cad.link", "build_swivel", ()), ("cad.trim", "build_trim", ("mid",))],
    "nose_car": [("cad.body", "build_car", ("nose",)), ("cad.gear", "build_running_gear", ("nose",))],
    "shoulder": [("cad.shoulder", "build_shoulder", ())],
}
MISSING = []


def build_part(part, pebble=True):
    pieces = {}
    for module, function, arguments in SOURCES[part]:
        try:
            builder = getattr(importlib.import_module(module), function)
        except (ImportError, AttributeError) as error:
            MISSING.append(f"{module}:{function} ({error})")
            continue
        made = builder(*arguments, pebble=pebble) if function == "build_car" else builder(*arguments)
        clash = set(made) & set(pieces)
        if clash:
            raise ValueError(f"{part}: piece names used twice: {sorted(clash)}")
        pieces.update(made)
    return pieces


def build_parts(pebble=True, only=None):
    return {part: build_part(part, pebble) for part in PARTS if not only or part in only}


def _translate(x, y, z):
    m = np.eye(4)
    m[:3, 3] = (x, y, z)
    return m


def _rotate(axis, degrees, origin):
    a = np.asarray(axis, dtype=float)
    a /= np.linalg.norm(a)
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    k = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    m = np.eye(4)
    m[:3, :3] = np.eye(3) * c + s * k + (1 - c) * np.outer(a, a)
    m[:3, 3] = np.asarray(origin, dtype=float) - m[:3, :3] @ np.asarray(origin, dtype=float)
    return m


TRAIN = {"coupler_slide": 0.0, "fist_roll": 0.0, "shoulder_swing": 0.0}
ARM = {"coupler_slide": 2.0, "fist_roll": 90.0, "shoulder_swing": -90.0}


def pose(q=None):
    """World matrix (4x4, mm) of every part for joint values q (missing joints are 0)."""
    q = {**TRAIN, **(q or {})}
    for name, value in q.items():
        joint = params.JOINTS[name]
        low, high = joint.get("limits") or joint["limits_deg"]
        if not low - 1e-9 <= value <= high + 1e-9:
            raise ValueError(f"{name} = {value} is outside [{low}, {high}]")
    slide, roll, swing = params.JOINTS["coupler_slide"], params.JOINTS["fist_roll"], params.JOINTS["shoulder_swing"]
    mid = _translate(q["coupler_slide"], 0, 0)
    return {
        "rear_car": np.eye(4),
        "mid_car": mid,
        "nose_car": mid @ _rotate(roll["axis"], q["fist_roll"], roll["origin"]),
        "shoulder": _rotate(swing["axis"], q["shoulder_swing"], swing["origin"]),
    }


def placed(q=None, pebble=True, only=None):
    """All pieces of all parts moved to the pose, as one flat {piece: shape} (for previews)."""
    from build123d import Location
    import trimesh
    out = {}
    matrices = pose(q)
    for part, pieces in build_parts(pebble, only).items():
        m = matrices[part]
        for name, shape in pieces.items():
            if isinstance(shape, trimesh.Trimesh):
                moved = shape.copy()
                moved.apply_transform(m)
            else:
                from OCP.gp import gp_Trsf
                t = gp_Trsf()
                t.SetValues(*[float(v) for v in m[:3].reshape(-1)])
                moved = shape.moved(Location(t))
            out[name] = moved
    return out


def train(pebble=True):
    return placed(TRAIN, pebble)


def arm(pebble=True):
    return placed(ARM, pebble)
