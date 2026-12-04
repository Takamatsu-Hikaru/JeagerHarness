import math

import pytest

from mechharness import backend
from mechharness.static_load import review_static_load


def _native(tmp_path):
    source = tmp_path / "hinge.py"
    source.write_text("""
from build123d import Box

def build():
    return {
        "definitions": [
            {"id":"base", "shape":Box(10,10,10),
             "ports":{"bracket":{"position":[10,0,0],"axis":[0,1,0]}}},
            {"id":"arm", "shape":Box(100,20,10).translate((50,0,0)),
             "ports":{"lock":{"position":[0,0,0],"axis":[0,1,0]}}},
            {"id":"weight", "shape":Box(10,20,10)}
        ],
        "instances": [{"id":"base","definition_id":"base"},
                      {"id":"arm","definition_id":"arm"},
                      {"id":"weight","definition_id":"weight","parent_id":"arm",
                       "pose":{"position":[100,0,0]}}],
        "relations": [{"id":"hinge","type":"revolute","parent":"base","child":"arm",
                       "axis":[0,1,0],"origin":[10,0,0],"limits":[0,1.6]}]
    }
""", encoding="utf-8")
    return backend.build_scene(source, tmp_path / "cad")


def _spec():
    return {"joint": "hinge", "density_kg_m3": {"arm": 1000, "weight": 2000},
            "gravity_m_s2": [0, 0, -10], "capacities": {"max_joint_torque_nm": .016, "max_radial_reaction_n": .26},
            "samples": [{"t": 0}, {"t": 1, "drivers": {"hinge": math.pi / 2}}]}


def test_native_inertia_reaction_and_capacity_follow_actual_pose(tmp_path):
    scene = _native(tmp_path)
    spec = _spec()
    result = review_static_load(scene, spec, tmp_path / "good")
    assert result["status"] == "pass"
    horizontal, vertical = result["poses"]
    assert horizontal["mass_kg"] == pytest.approx(.024)
    assert horizontal["pivot_world_mm"] == pytest.approx([10, 0, 0])
    assert horizontal["centre_of_mass_world_mm"] == pytest.approx([10 + (.02 * 50 + .004 * 100) / .024, 0, 0])
    assert horizontal["reaction_world_n"] == pytest.approx([0, 0, .24])
    assert horizontal["holding_torque_signed_nm"] == pytest.approx(-.014)
    assert horizontal["inertia_at_com_world_kg_m2"][1][1] == pytest.approx(
        .02 * (.1**2 + .01**2) / 12 + .004 * (.01**2 + .01**2) / 12
        + .02 * (.05 - .0014 / .024)**2 + .004 * (.1 - .0014 / .024)**2
    )
    assert vertical["holding_torque_abs_nm"] == pytest.approx(0, abs=1e-10)
    assert result["load_path"] == {"arm": "base", "weight": "arm"}

    spec["density_kg_m3"]["weight"] = 6000
    overload = review_static_load(scene, spec, tmp_path / "overload")
    assert overload["status"] == "fail"
    assert overload["poses"][0]["holding_torque_abs_nm"] == pytest.approx(.022)
    assert overload["poses"][1]["checks"]["max_joint_torque_nm"]["status"] == "pass"
    assert overload["poses"][1]["checks"]["max_radial_reaction_n"]["status"] == "fail"


def test_missing_density_or_alternate_support_does_not_pass(tmp_path):
    scene = _native(tmp_path)
    spec = _spec()
    spec["density_kg_m3"].pop("weight")
    with pytest.raises(ValueError, match="missing.*weight"):
        review_static_load(scene, spec, tmp_path / "ambiguous_mass")

    spec["density_kg_m3"]["weight"] = 2000
    scene["mates"] = [{"id": "brace", "type": "rigid", "a": "base.bracket", "b": "arm.lock"}]
    scene["modes"] = [{"id": "free", "mates": []}, {"id": "braced", "drivers": {"hinge": .2}, "mates": ["brace"]}]
    spec["mode_id"] = "braced"
    result = review_static_load(scene, spec, tmp_path / "ambiguous_support")
    assert result["status"] == "not_checked"
    assert result["poses"][0]["drivers"]["hinge"] == .2
    assert result["summary"]["alternate_load_paths"]["cross_cut_mates"] == ["brace"]
    assert result["poses"][0]["checks"]["max_joint_torque_nm"]["status"] == "not_checked"
    spec["mode_id"] = "free"
    assert review_static_load(scene, spec, tmp_path / "unbraced")["status"] == "pass"
