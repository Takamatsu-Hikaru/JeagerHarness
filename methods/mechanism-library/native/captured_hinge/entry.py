"""A two-ear pinned hinge with actual bores, C-keeper, and named assembly datums."""

from __future__ import annotations

from math import pi

from build123d import Box, Cylinder, Pos


PARAMS = {
    "pin_radius_mm": {
        "default": 2.0,
        "unit": "mm",
        "range": [1.0, 4.0],
        "doc": "Nominal hinge pin shank radius.",
    },
    "radial_clearance_mm": {
        "default": 0.15,
        "unit": "mm",
        "range": [0.05, 0.4],
        "doc": "Radial clearance between pin shank and ear/leaf bores.",
    },
    "ear_thickness_mm": {
        "default": 3.0,
        "unit": "mm",
        "range": [1.5, 5.0],
        "doc": "Axial thickness of each fixed fork ear.",
    },
    "leaf_eye_thickness_mm": {
        "default": 6.4,
        "unit": "mm",
        "range": [4.0, 8.0],
        "doc": "Axial thickness of the moving leaf eye.",
    },
    "pin_axial_shift_mm": {
        "default": 0.0,
        "unit": "mm",
        "range": [-4.0, 6.0],
        "doc": "Axial shift of the pin along +Z (used for the withdrawn-pin counterexample).",
    },
    "pin_head": {
        "default": True,
        "unit": "bool",
        "range": [0, 1],
        "doc": "Include the lower retention head on the pin (False isolates support loss).",
    },
}

PORTS = {
    "axis": {
        "instance": "fork",
        "position": [0.0, 0.0, 0.0],
        "axis": [0.0, 0.0, 1.0],
        "ref": [1.0, 0.0, 0.0],
    },
    "mount": {
        "instance": "fork",
        "position": [-8.5, 0.0, 0.0],
        "axis": [-1.0, 0.0, 0.0],
        "ref": [0.0, 0.0, 1.0],
    },
    "leaf_tip": {
        "instance": "leaf",
        "position": [14.5, 0.0, 0.0],
        "axis": [1.0, 0.0, 0.0],
        "ref": [0.0, 0.0, 1.0],
    },
}

INTERFACE = "revolute about port axis, 0–90° (captured pin with C-keeper)"


def _resolve_params(overrides: dict) -> dict:
    unknown = set(overrides) - set(PARAMS)
    if unknown:
        raise ValueError(f"Unknown captured_hinge parameters: {sorted(unknown)}")
    return {name: overrides.get(name, spec["default"]) for name, spec in PARAMS.items()}


def build_parts(prefix: str = "", **params) -> dict:
    """Build the double-ear captured hinge scene fragment with all ids prefixed."""
    cfg = _resolve_params(params)
    pin_radius = float(cfg["pin_radius_mm"])
    radial_clearance = float(cfg["radial_clearance_mm"])
    ear_thickness = float(cfg["ear_thickness_mm"])
    leaf_eye_thickness = float(cfg["leaf_eye_thickness_mm"])
    pin_axial_shift = float(cfg["pin_axial_shift_mm"])
    pin_head = bool(cfg["pin_head"])
    bore_radius = pin_radius + radial_clearance

    def ear(z):
        ring = Cylinder(5.0, ear_thickness)
        tab = Pos(-4.1, 0, 0) * Box(4.0, 5.5, ear_thickness)
        return Pos(0, 0, z) * ((ring + tab) - Cylinder(bore_radius, ear_thickness + 0.2))

    bridge = Pos(-7.0, 0, 0) * Box(3.0, 5.5, 13.0)
    frame = bridge + ear(-5.0) + ear(5.0)
    eye = Cylinder(4.3, leaf_eye_thickness) - Cylinder(bore_radius, leaf_eye_thickness + 0.6)
    finger = Pos(9.0, 0, 0) * Box(11.0, 4.0, 4.5)
    leaf = eye + finger

    shank = Pos(0, 0, -0.25) * Cylinder(pin_radius, 14.4)
    head = Pos(0, 0, -7.75) * Cylinder(3.1, 0.9)
    neck = Pos(0, 0, 7.25) * Cylinder(1.60, 0.70)
    tip = Pos(0, 0, 7.78) * Cylinder(pin_radius, 0.53)
    pin = shank + head + neck + tip if pin_head else shank + neck + tip
    keeper_profile = Cylinder(3.1, 0.54) - Cylinder(1.75, 0.8)
    keeper_profile -= Pos(2.4, 0, 0) * Box(4.8, 1.60, 0.8)
    keeper = Pos(0, 0, 7.23) * keeper_profile

    def pid(name: str) -> str:
        return f"{prefix}{name}"

    return {
        "definitions": [
            {
                "id": pid("fork"),
                "name": "Fixed double-ear fork",
                "shape": frame,
                "ports": {"axis": {"position": [0, 0, 0], "axis": [0, 0, 1]}},
            },
            {
                "id": pid("leaf"),
                "name": "Eye and moving leaf",
                "shape": leaf,
                "ports": {"eye": {"position": [0, 0, 0], "axis": [0, 0, 1]}},
            },
            {
                "id": pid("pin"),
                "name": "Headed hinge pin",
                "shape": pin,
                "ports": {"groove": {"position": [0, 0, 7.23], "axis": [0, 0, 1]}},
            },
            {
                "id": pid("keeper"),
                "name": "C-keeper in the modeled groove",
                "shape": keeper,
                "ports": {"seat": {"position": [0, 0, 7.23], "axis": [0, 0, 1]}},
            },
        ],
        "instances": [
            {"id": pid("fork"), "definition_id": pid("fork"), "parent_id": None},
            {"id": pid("leaf"), "definition_id": pid("leaf"), "parent_id": pid("fork")},
            {
                "id": pid("pin"),
                "definition_id": pid("pin"),
                "parent_id": pid("fork"),
                "pose": {"position": [0, 0, pin_axial_shift]},
            },
            {"id": pid("keeper"), "definition_id": pid("keeper"), "parent_id": pid("pin")},
        ],
        "relations": [
            {
                "id": pid("fold"),
                "type": "revolute",
                "parent": pid("fork"),
                "child": pid("leaf"),
                "origin": [0, 0, 0],
                "axis": [0, 0, 1],
                "limits": [0, pi / 2],
            },
            {"id": pid("pin_in_fork"), "type": "fixed", "parent": pid("fork"), "child": pid("pin")},
            {"id": pid("keeper_in_groove"), "type": "fixed", "parent": pid("pin"), "child": pid("keeper")},
        ],
        "drivers": {pid("fold"): 0},
        "states": {},
        "mates": [
            {
                "id": pid("axis_of_rotation"),
                "type": "revolute",
                "a": f"{pid('fork')}.axis",
                "b": f"{pid('leaf')}.eye",
                "tolerance": {"position": 0.01, "axis_deg": 0.1},
            },
            {
                "id": pid("keeper_seat"),
                "type": "rigid",
                "a": f"{pid('pin')}.groove",
                "b": f"{pid('keeper')}.seat",
                "axis_sense": "aligned",
                "tolerance": {"position": 0.01, "axis_deg": 0.1},
            },
        ],
        "modes": [
            {
                "id": pid("closed"),
                "drivers": {pid("fold"): 0},
                "mates": [pid("axis_of_rotation"), pid("keeper_seat")],
            },
            {
                "id": pid("open"),
                "drivers": {pid("fold"): pi / 2},
                "mates": [pid("axis_of_rotation"), pid("keeper_seat")],
            },
        ],
        "transitions": [
            {"id": pid("unfold"), "from": pid("closed"), "to": pid("open"), "steps": []},
        ],
    }


def build():
    return build_parts()
