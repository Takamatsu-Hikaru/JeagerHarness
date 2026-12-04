"""The numbers every builder shares, read from the variant's table in the builders' frame.

Do not copy numbers out of the table into code; ask for them here, so that a corrected table rebuilds the model.
"""
import json
import os
from pathlib import Path

from cad.handed import mirror_table

VARIANT = os.environ.get("TOQ_VARIANT", "yellow")
if VARIANT not in ("yellow", "pink"):
    raise ValueError(f"Invalid TOQ_VARIANT {VARIANT!r}, expected yellow or pink")
TABLE = "features_pink.json" if VARIANT == "pink" else "features.json"
_DATA = json.loads(Path(__file__).with_name(TABLE).read_text(encoding="utf-8"))
MIRROR = _DATA.get("mirror", False)
if MIRROR:
    _DATA = mirror_table(_DATA)
SIDE = -1 if MIRROR else 1

CARS = _DATA["cars"]                    # {"nose": [x0, x1], "mid": ..., "link": ..., "rear": ...}
LEVELS = _DATA["levels"]                # heights above the rail
HALF_WIDTH = _DATA["half_width"]        # |Y| of each side surface
BOGIES = _DATA["bogies"]
UNDERFLOOR_BOXES = _DATA["underfloor_boxes"]
JOINTS = {joint["id"]: joint for joint in _DATA["joints"]}
SHOULDER = _DATA["shoulder"]
LINK = _DATA["link"]
FEATURES = _DATA["features"]

LENGTH = CARS["rear"][1]
SWIVEL = {"x": [CARS["nose"][1], CARS["mid"][0]], "axis_z": 22.0, "disc_r": 12.0, "pin_r": 3.0}


def features(car=None, plane=None, kind=None):
    """Features filtered by car, plane and kind.  plane='left' or 'right' also returns the 'sides' features."""
    out = []
    for item in FEATURES:
        if car and item["car"] not in (car, "all"):
            continue
        if plane and not (item["plane"] == plane or (plane in ("left", "right") and item["plane"] == "sides")):
            continue
        if kind and item["kind"] != kind:
            continue
        out.append(item)
    return out


def feature(feature_id):
    for item in FEATURES:
        if item["id"] == feature_id:
            return item
    raise KeyError(feature_id)


def body_edge(car):
    return LEVELS["body_edge"][car]


def roof_top(car):
    return LEVELS["roof_top"][car]


# Every builder reports the feature ids it has turned into geometry; checks/coverage.py compares the set
# with the table, so a feature cannot be dropped silently.
APPLIED = set()


def applied(feature_id):
    APPLIED.add(feature_id)
