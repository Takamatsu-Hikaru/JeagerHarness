"""Parametric G1-inspired recessed shoulder. Dimensions are in millimetres."""

from __future__ import annotations

from math import isfinite, pi

from build123d import Box, Cylinder, Pos


PARAMS = {
    "ear_gap_mm": {
        "default": 8.5,
        "unit": "mm",
        "range": [7.5, 14.0],
        "doc": "Clear distance between upper and lower fixed ears.",
    },
    "ear_thickness_mm": {
        "default": 1.5,
        "unit": "mm",
        "range": [1.0, 4.0],
        "doc": "Axial thickness of each fixed vertical support ear.",
    },
    "arm_reach_mm": {
        "default": 14.0,
        "unit": "mm",
        "range": [8.0, 30.0],
        "doc": "Extension length of the moving arm shell.",
    },
    "axis_height_mm": {
        "default": 0.0,
        "unit": "mm",
        "range": [-0.5, 0.5],
        "doc": "Z offset of the horizontal fold axis inside the pivot block.",
    },
    "radial_clearance_mm": {
        "default": 0.15,
        "unit": "mm",
        "range": [0.05, 0.35],
        "doc": "Nominal radial clearance for both vertical and horizontal bores.",
    },
    "arm_axial_gap_mm": {
        "default": 0.35,
        "unit": "mm",
        "range": [0.15, 1.0],
        "doc": "Axial clearance between the pivot block end face and the arm socket.",
    },
    "horizontal_withdrawal_mm": {
        "default": 0.0,
        "unit": "mm",
        "range": [0.0, 6.0],
        "doc": "Outward withdrawal of the horizontal trunnion pin along +X (counterexample).",
    },
}

PORTS = {
    "mount": {
        "instance": "fixed_frame",
        "position": [-7.9, 0.0, 0.0],
        "axis": [-1.0, 0.0, 0.0],
        "ref": [0.0, 0.0, 1.0],
    },
    "sweep_axis": {
        "instance": "fixed_frame",
        "position": [0.0, 0.0, 0.0],
        "axis": [0.0, 0.0, 1.0],
        "ref": [1.0, 0.0, 0.0],
    },
    "arm_output": {
        "instance": "arm_socket",
        "position": [10.35, -14.0, 0.0],
        "axis": [0.0, -1.0, 0.0],
        "ref": [1.0, 0.0, 0.0],
    },
}

INTERFACE = "orthogonal 2-axis revolute: vertical sweep 0–60° then horizontal fold 0–90°"


def _resolve_params(overrides: dict) -> dict:
    unknown = set(overrides) - set(PARAMS)
    if unknown:
        raise ValueError(f"Unknown recessed_double_axis parameters: {sorted(unknown)}")
    return {name: overrides.get(name, spec["default"]) for name, spec in PARAMS.items()}


def build_parts(prefix: str = "", **params) -> dict:
    """Build the fixed pocket, pin, pivot block, orthogonal pin and arm socket."""
    cfg = _resolve_params(params)
    ear_gap_mm = float(cfg["ear_gap_mm"])
    ear_thickness_mm = float(cfg["ear_thickness_mm"])
    arm_reach_mm = float(cfg["arm_reach_mm"])
    axis_height_mm = float(cfg["axis_height_mm"])
    radial_clearance_mm = float(cfg["radial_clearance_mm"])
    arm_axial_gap_mm = float(cfg["arm_axial_gap_mm"])
    horizontal_withdrawal_mm = float(cfg["horizontal_withdrawal_mm"])

    values = (
        ear_gap_mm,
        ear_thickness_mm,
        arm_reach_mm,
        axis_height_mm,
        radial_clearance_mm,
        arm_axial_gap_mm,
        horizontal_withdrawal_mm,
    )
    if not all(isfinite(value) for value in values):
        raise ValueError("shoulder dimensions must be finite")
    if ear_gap_mm < 7.5 or ear_thickness_mm < 1.0 or arm_reach_mm < 8.0 or abs(axis_height_mm) > 0.5:
        raise ValueError("ear gap, ear thickness, arm reach or cross-axis height is outside the recipe envelope")
    if not 0.05 <= radial_clearance_mm <= 0.35 or not 0.15 <= arm_axial_gap_mm <= 1.0 or horizontal_withdrawal_mm < 0:
        raise ValueError("clearance or withdrawal is outside the recipe envelope")

    vertical_radius, horizontal_radius = 1.8, 1.4
    vertical_bore = vertical_radius + radial_clearance_mm
    horizontal_bore = horizontal_radius + radial_clearance_mm
    pin_span_z = ear_gap_mm + 2 * ear_thickness_mm
    ear_center = (ear_gap_mm + ear_thickness_mm) / 2
    socket_span = 4.0
    pivot_end = 8.0
    socket_start = pivot_end + arm_axial_gap_mm
    socket_center = socket_start + socket_span / 2
    horizontal_start, horizontal_end = 3.65, socket_start + socket_span + 0.5
    sweep_limit, fold_limit = pi / 3, pi / 2

    def along_x(radius, lo, hi, z=0.0):
        return Pos((lo + hi) / 2, 0.0, z) * Cylinder(radius, hi - lo, rotation=(0, 90, 0))

    def ear(z):
        leading_ring = Cylinder(4.5, ear_thickness_mm)
        tab = Pos(-4.0, 0.0, 0.0) * Box(5.0, 6.0, ear_thickness_mm)
        cut = Cylinder(vertical_bore, ear_thickness_mm + 0.5)
        return Pos(0.0, 0.0, z) * ((leading_ring + tab) - cut)

    # Pocket is open toward the arm. The back web physically joins both ears.
    web = Pos(-6.8, 0.0, 0.0) * Box(2.2, 6.0, pin_span_z)
    frame = web + ear(-ear_center) + ear(ear_center)
    block = Cylinder(3.4, 6.4) + along_x(2.8, 2.5, pivot_end, axis_height_mm)
    block -= Cylinder(vertical_bore, 7.2)
    block -= along_x(horizontal_bore, 3.6, pivot_end + 0.2, axis_height_mm)
    vertical_pin = Cylinder(vertical_radius, pin_span_z + 1.0)
    horizontal_pin = along_x(horizontal_radius, horizontal_start, horizontal_end, axis_height_mm)
    eye = along_x(3.25, socket_start, socket_start + socket_span)
    limb = Pos(socket_center, -arm_reach_mm / 2, 0.0) * Box(3.8, arm_reach_mm, 3.2)
    socket = (eye + limb) - along_x(horizontal_bore, socket_start - 0.2, socket_start + socket_span + 0.2)

    def pid(name: str) -> str:
        return f"{prefix}{name}"

    definitions = [
        {
            "id": pid("fixed_frame"),
            "name": "Fixed recessed two-ear shoulder seat",
            "shape": frame,
            "ports": {"sweep_axis": {"position": [0, 0, 0], "axis": [0, 0, 1]}},
        },
        {"id": pid("vertical_pin"), "name": "Fixed vertical pivot pin", "shape": vertical_pin},
        {
            "id": pid("pivot"),
            "name": "Captured orthogonal pivot block",
            "shape": block,
            "ports": {
                "sweep_axis": {"position": [0, 0, 0], "axis": [0, 0, 1]},
                "fold_axis": {"position": [0, 0, axis_height_mm], "axis": [1, 0, 0]},
            },
        },
        {"id": pid("horizontal_pin"), "name": "Horizontal trunnion pin", "shape": horizontal_pin},
        {
            "id": pid("arm_socket"),
            "name": "Rolling arm shell with bored socket",
            "shape": socket,
            "ports": {"fold_axis": {"position": [0, 0, 0], "axis": [1, 0, 0]}},
        },
    ]
    return {
        "definitions": definitions,
        "instances": [
            {"id": pid("fixed_frame"), "definition_id": pid("fixed_frame"), "parent_id": None},
            {"id": pid("vertical_pin"), "definition_id": pid("vertical_pin"), "parent_id": pid("fixed_frame")},
            {"id": pid("pivot"), "definition_id": pid("pivot"), "parent_id": pid("fixed_frame")},
            {
                "id": pid("horizontal_pin"),
                "definition_id": pid("horizontal_pin"),
                "parent_id": pid("pivot"),
                "pose": {"position": [horizontal_withdrawal_mm, 0, 0]},
            },
            {"id": pid("arm_socket"), "definition_id": pid("arm_socket"), "parent_id": pid("pivot")},
        ],
        "relations": [
            {"id": pid("capture_vertical"), "type": "fixed", "parent": pid("fixed_frame"), "child": pid("vertical_pin")},
            {
                "id": pid("sweep"),
                "type": "revolute",
                "parent": pid("fixed_frame"),
                "child": pid("pivot"),
                "origin": [0, 0, 0],
                "axis": [0, 0, 1],
                "limits": [0, sweep_limit],
            },
            {"id": pid("capture_horizontal"), "type": "fixed", "parent": pid("pivot"), "child": pid("horizontal_pin")},
            {
                "id": pid("fold"),
                "type": "revolute",
                "parent": pid("pivot"),
                "child": pid("arm_socket"),
                "origin": [0, 0, axis_height_mm],
                "axis": [1, 0, 0],
                "limits": [0, fold_limit],
            },
        ],
        "drivers": {pid("sweep"): 0.0, pid("fold"): 0.0},
        "states": {},
        "modes": [
            {
                "id": pid("recessed"),
                "drivers": {pid("sweep"): 0.0, pid("fold"): 0.0},
                "mates": [pid("vertical_axis"), pid("horizontal_axis")],
            },
            {
                "id": pid("deployed"),
                "drivers": {pid("sweep"): sweep_limit, pid("fold"): fold_limit},
                "mates": [pid("vertical_axis"), pid("horizontal_axis")],
            },
        ],
        "mates": [
            {
                "id": pid("vertical_axis"),
                "type": "revolute",
                "a": f"{pid('fixed_frame')}.sweep_axis",
                "b": f"{pid('pivot')}.sweep_axis",
                "tolerance": {"position": 0.01, "axis_deg": 0.1},
            },
            {
                "id": pid("horizontal_axis"),
                "type": "revolute",
                "a": f"{pid('pivot')}.fold_axis",
                "b": f"{pid('arm_socket')}.fold_axis",
                "tolerance": {"position": 0.01, "axis_deg": 0.1},
            },
        ],
        "transitions": [
            {"id": pid("deploy"), "from": pid("recessed"), "to": pid("deployed"), "steps": []},
        ],
    }


def build_shoulder(**params) -> dict:
    return build_parts(**params)


def build():
    return build_parts()
