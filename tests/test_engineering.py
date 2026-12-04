import copy
import json
import math
from pathlib import Path

import pytest

from mechharness.axis_fit import fit_revolute_axis
from mechharness.runtime import Runtime


HINGE = Path(__file__).resolve().parents[1] / "methods" / "mechanism-library" / "native" / "captured_hinge"
PIN_SPEC = {
    "joint": "fold",
    "pin": {"instance": "pin", "radius_mm": 2.0, "radius_tolerance_mm": .025},
    "supports": [
        {"instance": "fork", "radius_mm": 2.15, "min_bands": 2, "min_each_band_mm": 2.5, "radius_tolerance_mm": .025},
        {"instance": "leaf", "radius_mm": 2.15, "min_each_band_mm": 5.0},
    ],
    "tolerances": {"min_radial_clearance_mm": .08},
    "samples": [{"t": i / 2, "drivers": {"fold": i * math.pi / 4}} for i in range(3)],
}


def test_pin_support_is_revision_bound_and_rejects_the_moving_but_withdrawn_pin(tmp_path):
    runtime = Runtime(tmp_path)
    runtime.project("create", name="Supported hinge", project_id="hinge")
    nominal = runtime.build("hinge", str(HINGE / "entry.py"))
    ok = runtime.engineering("pin_fit", PIN_SPEC, "hinge", nominal["revision"])
    assert ok["status"] == "pass", ok
    report = json.loads(Path(ok["evidence_path"]).read_text(encoding="utf-8"))["review"]
    assert report["coverage"]["axial_retention"] == "not_checked"
    fork = next(row for row in report["results"] if row["support"] == "fork")
    low, high = fork["engaged_intervals_mm"]
    assert low == pytest.approx([-6.5, -3.5])
    assert high == pytest.approx([3.5, 6.5])
    assert fork["conservative_radial_clearance_mm"] == pytest.approx(.1, abs=1e-6)

    withdrawn_src = tmp_path / "withdrawn_pin.py"
    withdrawn_src.write_text(
        f"from runpy import run_path\n"
        f"def build():\n"
        f"    return run_path({str(HINGE / 'entry.py')!r})['build_parts'](pin_axial_shift_mm=4.0, pin_head=False)\n",
        encoding="utf-8",
    )
    bad = runtime.build("hinge", str(withdrawn_src), expected_revision=nominal["revision"])
    fail = runtime.engineering("pin_fit", PIN_SPEC, "hinge", bad["revision"])
    assert fail["status"] == "fail", fail
    issue = fail["summary"]["first_issue"]
    assert "insufficient_engaged_support_bands" in issue["reasons"]
    assert issue["matching_bands"] == 1
    assert runtime.trajectory("hinge", "query", kind="engineering")["count"] == 2
    with pytest.raises(ValueError, match="expected_revision"):
        runtime.engineering("pin_fit", PIN_SPEC, "hinge", nominal["revision"])


def test_pin_feature_stays_local_when_structure_has_parallel_same_size_bores(tmp_path):
    source = tmp_path / "fork_with_unrelated_bore.py"
    source.write_text(f"""
from runpy import run_path
from build123d import Cylinder, Pos

def build():
    scene = run_path({str(HINGE / "entry.py")!r})["build"]()
    fork = scene["definitions"][0]
    hole = Pos(30, 0, 5) * (Cylinder(5, 3) - Cylinder(2.15, 4))
    fork["shape"] = fork["shape"] + hole
    return scene
""", encoding="utf-8")
    runtime = Runtime(tmp_path)
    runtime.project("create", name="Parallel bores", project_id="hinge")
    built = runtime.build("hinge", str(source))
    spec = copy.deepcopy(PIN_SPEC)
    spec["supports"][0]["feature"] = {"anchor_mm": [0, 0, 0], "search_mm": 2}
    checked = runtime.engineering("pin_fit", spec, "hinge", built["revision"])
    assert checked["status"] == "pass"
    report = json.loads(Path(checked["evidence_path"]).read_text(encoding="utf-8"))["review"]
    assert report["feature_selection"]["fork"]["radius_matches"] == 3
    assert report["feature_selection"]["fork"]["selected"] == 2

    # An actually offset local bore is selected and fails its axis tolerance.
    source.write_text(source.read_text(encoding="utf-8").replace(
        'fork["shape"] + hole', 'Pos(.2, 0, 0) * fork["shape"] + hole'), encoding="utf-8")
    changed = runtime.build("hinge", str(source), expected_revision=built["revision"])
    fail = runtime.engineering("pin_fit", spec, "hinge", changed["revision"])
    assert fail["status"] == "fail"
    assert "cylinder_off_joint_axis" in fail["summary"]["first_issue"]["reasons"]


def test_fixed_axis_fit_recovers_pivot_and_detects_axial_drift():
    base = {"a": [10, -7, 2], "b": [14, -6, 6], "c": [18, -1, 4], "d": [12, -4, -3]}
    pivot = [8, -9]
    frames = []
    for i, angle in enumerate((0, .5, 1.4, 2.3)):
        c, s = math.cos(angle), math.sin(angle)
        frames.append({"id": str(i), "landmarks": {
            name: [pivot[0] + (x - pivot[0]) * c - (y - pivot[1]) * s,
                   pivot[1] + (x - pivot[0]) * s + (y - pivot[1]) * c, z]
            for name, (x, y, z) in base.items()
        }})
    result = fit_revolute_axis({"frames": frames, "max_rms_error_mm": .05})
    assert result["status"] == "pass"
    assert result["summary"]["axis_origin_mm"] == pytest.approx([8, -9, 0], abs=1e-10)
    assert result["summary"]["axis_direction"] == pytest.approx([0, 0, 1], abs=1e-10)
    for point in frames[2]["landmarks"].values():
        point[2] += .8
    fail = fit_revolute_axis({"frames": frames, "max_rms_error_mm": .05})
    assert fail["status"] == "fail"
    assert fail["summary"]["worst_pose"]["frame"] == "2"
    assert fail["summary"]["worst_pose"]["fixed_axis_rms_mm"] == pytest.approx(.8)
