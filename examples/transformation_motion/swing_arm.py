"""Small native CAD motion-review fixture, dimensions in mm."""

import math

from build123d import Box, Cylinder


def build():
    base = (Box(5, 5, 2) - Cylinder(.725, 3)).translate((0, 0, -2))
    blank = Box(16, 2, 2).translate((6, 0, 0)).intersect(Cylinder(14, 4))[0]
    return {
        "definitions": [
            {"id": "base", "shape": base},
            {"id": "pin", "shape": Cylinder(.72, 4).translate((0, 0, -.65))},
            {"id": "arm", "shape": blank - Cylinder(.80, 3),
             "ports": {"tip": {"position": [14, 0, 0], "axis": [1, 0, 0]}}},
            {"id": "blocker", "shape": Box(3, 3, 3).translate((10, 0, 0))},
            {"id": "dock", "shape": Box(3, 2, 3).translate((0, 15, 0)),
             "ports": {"seat": {"position": [0, 14, 0], "axis": [0, -1, 0]}}},
        ],
        "instances": [{"id": name, "definition_id": name} for name in ("base", "pin", "arm", "blocker", "dock")],
        "relations": [
            {"id": "fix_pin", "type": "fixed", "parent": "base", "child": "pin"},
            {"id": "swing", "type": "revolute", "parent": "pin", "child": "arm",
             "origin": [0, 0, 0], "axis": [0, 0, 1], "limits": [-1.5 * math.pi, 0.5 * math.pi]},
        ],
        "drivers": {"swing": -.5 * math.pi},
        "mates": [{"id": "seat", "type": "rigid", "a": "arm.tip", "b": "dock.seat", "axis_sense": "opposed",
                   "tolerance": {"position": .05, "axis_deg": .05}}],
        "modes": [{"id": "free", "mates": []}, {"id": "docked", "mates": ["seat"]}],
        "transitions": [{"id": "dock_arm", "from": "free", "to": "docked", "steps": [{"engage": ["seat"]}]}],
    }
