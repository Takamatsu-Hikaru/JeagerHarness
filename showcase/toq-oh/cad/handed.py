"""Mirror a feature table across the plane Y = 0 (left <-> right).  Pure data, no imports.

Pink Ressha is the mirror twin of Yellow Ressha: the shoulder bay is on the right, the roof is the same.
Two places use this:
  design/features.py   yellow table -> pink table in the pink model frame (walls and shoulder only; roof and front
                       are written for pink directly)
  cad/params.py        pink table -> the frame the builders work in (everything, so that the builders, which put the
                       bay on the left, need no second handedness; tools reflect the finished meshes back)
The function is its own inverse.
"""
import copy

SWAP = {"left": "right", "right": "left"}


def _negate(item, index):
    """Negate coordinate `index` (0 = u, 1 = v) of the item's shape."""
    if "rect" in item:
        r = item["rect"]
        item["rect"] = ([-r[1], -r[0], r[2], r[3]] if index == 0 else [r[0], r[1], -r[3], -r[2]])
    if "circle" in item:
        c = list(item["circle"])
        c[index] = -c[index]
        item["circle"] = c
    for key in ("poly", "path"):
        if key in item:
            item[key] = [[-p[0], p[1]] if index == 0 else [p[0], -p[1]] for p in item[key]]


def _range(pair):
    return [-pair[1], -pair[0]]


def mirror_table(table, walls=True, top=True, front=True, mechanism=True):
    out = copy.deepcopy(table)
    for item in out["features"]:
        if walls and item["plane"] in SWAP:
            item["plane"] = SWAP[item["plane"]]
        if top and item["plane"] == "top":           # (u, v) = (X, Y)
            _negate(item, 1)
        if front and item["plane"] == "front":       # (u, v) = (Y, Z)
            _negate(item, 0)
    if mechanism:
        shoulder = out["shoulder"]
        shoulder["pivot"] = [shoulder["pivot"][0], -shoulder["pivot"][1]]
        for part in ("knuckle", "neck"):
            shoulder[part]["y"] = _range(shoulder[part]["y"])
        for joint in out["joints"]:
            joint["origin"] = [joint["origin"][0], -joint["origin"][1], joint["origin"][2]]
            if joint["type"] == "revolute":          # both revolute axes lie in the mirror plane: the sense flips
                joint["limits_deg"] = _range(joint["limits_deg"])
    return out
