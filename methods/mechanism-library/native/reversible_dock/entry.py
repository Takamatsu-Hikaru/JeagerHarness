"""An explicitly guided removable tongue with a separate captive-direction gate."""

from __future__ import annotations

from build123d import Box, Pos


PARAMS = {
    "slide_stroke_mm": {
        "default": 20.0,
        "unit": "mm",
        "range": [14.0, 30.0],
        "doc": "Prismatic extraction stroke of the tongue along -X.",
    },
    "gate_lift_mm": {
        "default": 6.0,
        "unit": "mm",
        "range": [4.0, 10.0],
        "doc": "Prismatic lift stroke of the locking gate along +Z.",
    },
    "gate_width_mm": {
        "default": 6.0,
        "unit": "mm",
        "range": [4.0, 6.4],
        "doc": "Y-width of the locking gate inside the 6.6 mm housing slot.",
    },
}

PORTS = {
    "mount": {
        "instance": "housing",
        "position": [0.0, 0.0, -5.0],
        "axis": [0.0, 0.0, -1.0],
        "ref": [1.0, 0.0, 0.0],
    },
    "dock_axis": {
        "instance": "housing",
        "position": [0.0, 0.0, 0.0],
        "axis": [1.0, 0.0, 0.0],
        "ref": [0.0, 0.0, 1.0],
    },
    "tongue_end": {
        "instance": "tongue",
        "position": [-6.0, 0.0, 0.0],
        "axis": [-1.0, 0.0, 0.0],
        "ref": [0.0, 0.0, 1.0],
    },
}

INTERFACE = "prismatic guided dock (-20–0 mm along X) with captive vertical gate (0–6 mm along Z)"

PARTS = ("housing", "tongue", "gate")
SEATED_DATUMS = {
    "seat_origin": {"position": [0, 0, 0], "axis": [1, 0, 0]},
    "seat_side": {"position": [0, 3, 0], "axis": [0, 1, 0]},
    "seat_top": {"position": [0, 0, 1.5], "axis": [0, 0, 1]},
}


def _resolve_params(overrides: dict) -> dict:
    unknown = set(overrides) - set(PARAMS)
    if unknown:
        raise ValueError(f"Unknown reversible_dock parameters: {sorted(unknown)}")
    return {name: overrides.get(name, spec["default"]) for name, spec in PARAMS.items()}


def build_parts(prefix: str = "", **params) -> dict:
    """Build the reversible dock scene fragment with all ids prefixed."""
    cfg = _resolve_params(params)
    slide_stroke = float(cfg["slide_stroke_mm"])
    gate_lift = float(cfg["gate_lift_mm"])
    gate_width = float(cfg["gate_width_mm"])

    guide = Box(24, 15, 10) - Box(25, 8.6, 5.0) - Box(2.6, 6.6, 16)
    tongue = Box(12, 8, 4) - Box(2.4, 6.5, 6)
    gate = Pos(0, 0, 1) * Box(2, gate_width, 3)

    def pid(name: str) -> str:
        return f"{prefix}{name}"

    seats = [pid(f"seat_{i}") for i in range(len(SEATED_DATUMS))]
    return {
        "definitions": [
            {"id": pid("housing"), "shape": guide, "ports": SEATED_DATUMS},
            {"id": pid("tongue"), "shape": tongue, "ports": SEATED_DATUMS},
            {"id": pid("gate"), "shape": gate},
        ],
        "instances": [
            {"id": pid("housing"), "definition_id": pid("housing"), "parent_id": None},
            {"id": pid("tongue"), "definition_id": pid("tongue"), "parent_id": pid("housing")},
            {"id": pid("gate"), "definition_id": pid("gate"), "parent_id": pid("housing")},
        ],
        "relations": [
            {
                "id": pid("slide"),
                "type": "prismatic",
                "parent": pid("housing"),
                "child": pid("tongue"),
                "origin": [0, 0, 0],
                "axis": [1, 0, 0],
                "limits": [-slide_stroke, 0],
            },
            {
                "id": pid("lift"),
                "type": "prismatic",
                "parent": pid("housing"),
                "child": pid("gate"),
                "origin": [0, 0, 0],
                "axis": [0, 0, 1],
                "limits": [0, gate_lift],
            },
        ],
        "drivers": {pid("slide"): -slide_stroke, pid("lift"): 0},
        "states": {},
        "mates": [
            {
                "id": seat,
                "type": "rigid",
                "a": f"{pid('housing')}.{datum}",
                "b": f"{pid('tongue')}.{datum}",
                "axis_sense": "aligned",
                "tolerance": {"position": 0.02, "axis_deg": 0.05},
            }
            for seat, datum in zip(seats, SEATED_DATUMS)
        ],
        "modes": [
            {"id": pid("removed"), "mates": [], "drivers": {pid("slide"): -slide_stroke, pid("lift"): 0}},
            {"id": pid("locked"), "mates": seats, "drivers": {pid("slide"): 0, pid("lift"): 0}},
        ],
        "transitions": [
            {"id": pid("assemble"), "from": pid("removed"), "to": pid("locked"), "steps": [{"engage": seats}]},
            {"id": pid("disassemble"), "from": pid("locked"), "to": pid("removed"), "steps": [{"release": seats}]},
        ],
    }


def build():
    return build_parts()
