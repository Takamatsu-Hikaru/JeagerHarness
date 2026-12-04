"""Generic simple plate example for the mechanical harness.

The agent-authored contract is a module-level ``build()`` returning a scene
dict.  This example intentionally stays minimal (a single parametric plate
definition with one instance) and is meant as a schema reference, not a task
solution.

Run it through the backend with::

    from mechharness.backend import build_scene
    manifest = build_scene("examples/plate.py", "outputs/plate-build")
"""

from build123d import Box


def build():
    return {
        "definitions": [
            {
                "id": "plate",
                "name": "base plate",
                "shape": Box(80, 50, 8),
                "parameters": {"width": 80, "depth": 50, "height": 8},
                "ports": {
                    "mount": {"position": [0, 0, 0], "axis": [0, 0, 1]},
                },
            }
        ],
        "instances": [
            {
                "id": "base",
                "definition_id": "plate",
                "parent_id": None,
                "pose": {"position": [0, 0, 0], "rotation": [0, 0, 0]},
            }
        ],
        "relations": [],
        "drivers": {},
        "states": {},
    }
