from pathlib import Path
import runpy

import pytest

from mechharness.backend import evaluate
from mechharness.runtime import Runtime


SOURCE = Path(__file__).resolve().parents[1] / "methods/mechanism-library/native/recessed_double_axis"
CHECKS = runpy.run_path(str(SOURCE / "checks.py"))


def test_recessed_shoulder_moves_on_two_supported_axes(tmp_path):
    runtime = Runtime(tmp_path)
    runtime.project("create", name="recessed shoulder", project_id="shoulder")
    nominal = runtime.build("shoulder", str(SOURCE / "entry.py"))
    revision = nominal["revision"]
    for axis_spec in CHECKS["pin_specs"]().values():
        check = runtime.engineering("pin_fit", axis_spec, "shoulder", revision)
        assert check["status"] == "pass", check
    report = runtime.engineering("trajectory", CHECKS["trajectory_spec"](), "shoulder", revision)
    assert report["status"] == "pass", report
    assert report["coverage"]["terminal_mates"] == "pass"

    bad_src = tmp_path / "bad_clearance.py"
    bad_src.write_text(
        f"from runpy import run_path\n"
        f"def build():\n"
        f"    return run_path({str(SOURCE / 'entry.py')!r})['build_parts'](horizontal_withdrawal_mm=4.0)\n",
        encoding="utf-8",
    )
    bad = runtime.build("shoulder", str(bad_src), expected_revision=revision)
    bad_revision = bad["revision"]
    case = CHECKS["pin_specs"]()["horizontal"]
    support = runtime.engineering("pin_fit", case, "shoulder", bad_revision)
    assert support["status"] == "fail"
    error = support["summary"]["first_issue"]
    assert error["support"] == "pivot"
    assert error["matching_bands"] == 0
    assert error["engaged_intervals_mm"][0] == pytest.approx([7.65, 8.])
    nominal_scene = runtime.store.scene("shoulder", revision)["scene"]
    bad_scene = runtime.store.scene("shoulder", bad_revision)["scene"]
    result = evaluate(nominal_scene, {"sweep": .8, "fold": 1.2})
    broken = evaluate(bad_scene, {"sweep": .8, "fold": 1.2})
    assert broken["transforms"]["arm_socket"] == result["transforms"]["arm_socket"]


def test_recipe_changes_actual_ear_envelope_and_moving_axis_height(tmp_path):
    source = tmp_path / "custom.py"
    source.write_text(f"""from runpy import run_path
def build():
    return run_path({str(SOURCE / 'entry.py')!r})['build_shoulder'](
        ear_gap_mm=10.0, arm_reach_mm=16.0, axis_height_mm=.4,
        radial_clearance_mm=.2, arm_axial_gap_mm=.5)
""", encoding="utf-8")
    runtime = Runtime(tmp_path)
    runtime.project("create", name="custom shoulder", project_id="shoulder")
    build = runtime.build("shoulder", str(source))
    scene = runtime.store.scene("shoulder", build["revision"])["scene"]
    assert next(row for row in scene["relations"] if row["id"] == "fold")["origin"] == [0, 0, .4]
    for axis_spec in CHECKS["pin_specs"](clearance=.2).values():
        result = runtime.engineering("pin_fit", axis_spec, "shoulder", build["revision"])
        assert result["status"] == "pass", result
