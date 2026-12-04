from __future__ import annotations

import copy
import json
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mechharness import backend
from mechharness.motion_review import review_motion
from mechharness.trajectory_review import review_trajectory


EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "transformation_motion" / "swing_arm.py"
PAIR = [{"a": "arm", "b": "blocker"}]


def route(end: float) -> list[dict]:
    return [{"t": 0, "drivers": {"swing": -.5 * math.pi}}, {"t": 1, "drivers": {"swing": end}}]


@pytest.fixture(scope="module")
def manifest(tmp_path_factory):
    pytest.importorskip("build123d")
    return backend.build_scene(EXAMPLE, tmp_path_factory.mktemp("native-trajectory"))


def test_midpoint_catches_known_wrong_rotation(manifest, tmp_path):
    wrong = route(.5 * math.pi)
    old = review_motion(manifest, wrong, PAIR, tmp_path / "endpoints")
    assert old["status"] == "pass"

    result = review_trajectory(manifest, wrong, PAIR, tmp_path / "adaptive", transition_id="dock_arm")
    assert result["status"] == "fail"
    assert result["coverage"]["terminal_mates"] == "pass"
    assert result["coverage"]["continuous_collision"] == "not_checked"
    witness = result["summary"]["witnesses"][0]["largest_overlap"]
    assert witness["t"] == pytest.approx(.5)
    assert witness["drivers"]["swing"] == pytest.approx(0.)
    assert witness["overlap_mm3"] == pytest.approx(12., rel=1e-5)
    assert witness["closest_points"]


def test_reverse_route_clears_and_docks(manifest, tmp_path):
    good = route(-1.5 * math.pi)
    pairs = PAIR + [{"a": "arm", "b": part} for part in ("pin", "base", "dock")]
    result = review_trajectory(manifest, good, pairs, tmp_path, transition_id="dock_arm", options={"near_clearance_mm": 0.})
    assert result["status"] == "pass"
    assert result["summary"]["sample_count"] > 3
    assert result["summary"]["witnesses"][0]["closest"]["distance_mm"] > 0
    assert result["summary"]["witnesses"][3]["closest"]["distance_mm"] < 1e-6
    artifact = json.loads(Path(result["evidence_path"]).read_text(encoding="utf-8"))
    assert set(artifact["canonical_parts"]) == {"base", "arm", "pin", "blocker", "dock"}
    assert artifact["end_modes"]["end_mates"]["mates"][0]["status"] == "pass"


def test_unobserved_interval_is_not_a_pass(manifest, tmp_path):
    good = route(-1.5 * math.pi)
    result = review_trajectory(manifest, good, PAIR, tmp_path, options={"max_samples": 2})
    assert result["status"] == "not_checked"
    assert result["summary"]["unresolved_interval_count"] == 1
    assert result["summary"]["pair_failure_count"] == 0


def test_clear_motion_with_wrong_terminal_mate_fails(manifest, tmp_path):
    result = review_trajectory(manifest, route(-math.pi), PAIR, tmp_path, transition_id="dock_arm")
    assert result["status"] == "fail"
    assert result["summary"]["pair_failure_count"] == 0
    assert result["coverage"]["terminal_mates"] == "fail"


def test_mode_coordinate_does_not_replace_supplied_terminal_angle(manifest, tmp_path):
    explicit_mode = copy.deepcopy(manifest)
    explicit_mode["modes"][1]["drivers"] = {"swing": -.5 * math.pi}
    result = review_trajectory(explicit_mode, route(-1.5 * math.pi), PAIR, tmp_path, transition_id="dock_arm")
    evidence = json.loads(Path(result["evidence_path"]).read_text(encoding="utf-8"))
    terminal = evidence["end_modes"]["end_mates"]
    assert result["status"] == "fail"
    assert terminal["mates"][0]["status"] == "pass"
    assert terminal["driver_mismatches"][0]["joint"] == "swing"


def test_native_observations_and_corrupted_export(manifest, tmp_path):
    good = route(-1.5 * math.pi)
    definition_hashes = {d["id"]: d["properties"]["geometry_hash"] for d in manifest["definitions"]}
    export = []
    for time, angle in [(0., -.5 * math.pi), (.5, -math.pi), (1., -1.5 * math.pi)]:
        transforms = backend.evaluate(manifest, {"swing": angle})["transforms"]
        export.append({"t": time, "parts": [{"id": i, "transform": m, "geometry_hash": definition_hashes[i]}
                                            for i, m in transforms.items()]})
    matched = review_trajectory(manifest, good, PAIR, tmp_path / "matched", observed_frames=export)
    assert matched["status"] == "pass" and matched["coverage"]["observed_parts"] == "pass"

    altered = copy.deepcopy(export)
    parts = {p["id"]: p for p in altered[1]["parts"]}
    altered[1]["parts"].remove(parts["pin"])
    parts["arm"]["transform"][0][0] *= 2
    parts["dock"]["transform"][2][3] += 3
    parts["base"]["geometry_hash"] = definition_hashes["blocker"]
    altered[1]["parts"].append(copy.deepcopy(parts["arm"]))
    wrong = review_trajectory(manifest, good, PAIR, tmp_path / "altered", observed_frames=altered)
    assert wrong["status"] == "fail" and wrong["coverage"]["observed_parts"] == "fail"
    evidence = json.loads(Path(wrong["evidence_path"]).read_text(encoding="utf-8"))
    errors = {(issue["part"], issue["code"]) for issue in evidence["observed_parts"]["issues"]}
    assert errors == {("pin", "missing_part"), ("arm", "non_rigid_transform"), ("arm", "duplicate_part"),
                      ("dock", "does_not_follow_fk"), ("base", "geometry_changed_or_unverified")}
    assert {issue["t"] for issue in evidence["observed_parts"]["issues"]} == {.5}
