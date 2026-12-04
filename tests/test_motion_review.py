"""Tests for sampled-pose motion review against native geometry.

The kinematic/validation cases use the real build123d backend: two boxes are
posed by a prismatic joint so the supplied endpoints stay clear while an
intermediate sample collides.  Review must never report a kinematic issue,
unknown joint or unknown instance as a pass, and the runtime must persist the
revision-bound check/state without promoting stale evidence.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pytest

from mechharness.backend import build_scene
from mechharness.motion_review import review_motion
from mechharness.runtime import Runtime

TWO_BOX_SOURCE = """
from build123d import Box

def build():
    box = Box(10, 10, 10)
    return {
        "definitions": [{"id": "box", "shape": box}],
        "instances": [
            {"id": "a", "definition_id": "box",
             "pose": {"position": [0, 0, 0], "rotation": [0, 0, 0]}},
            {"id": "b", "definition_id": "box",
             "pose": {"position": [20, 0, 0], "rotation": [0, 0, 0]}},
        ],
        "relations": [
            {"id": "j1", "type": "prismatic", "parent": "a", "child": "b",
             "origin": [0, 0, 0], "axis": [1, 0, 0]}
        ],
        "drivers": {}, "states": {},
    }
"""

DEFAULT_DRIVER_SOURCE = """
from build123d import Box

def build():
    box = Box(10, 10, 10)
    return {
        "definitions": [{"id": "box", "shape": box}],
        "instances": [
            {"id": "a", "definition_id": "box",
             "pose": {"position": [0, 0, 0], "rotation": [0, 0, 0]}},
            {"id": "b", "definition_id": "box",
             "pose": {"position": [20, 0, 0], "rotation": [0, 0, 0]}},
        ],
        "relations": [
            {"id": "j1", "type": "prismatic", "parent": "a", "child": "b",
             "origin": [0, 0, 0], "axis": [1, 0, 0]}
        ],
        "drivers": {"j1": 0.0}, "states": {},
    }
"""

NO_RELATION_SOURCE = """
from build123d import Box

def build():
    box = Box(10, 10, 10)
    return {
        "definitions": [{"id": "box", "shape": box}],
        "instances": [
            {"id": "a", "definition_id": "box",
             "pose": {"position": [0, 0, 0], "rotation": [0, 0, 0]}},
            {"id": "b", "definition_id": "box",
             "pose": {"position": [20, 0, 0], "rotation": [0, 0, 0]}},
        ],
        "relations": [],
        "drivers": {}, "states": {},
    }
"""


def _write_source(tmp_path: Path, body: str, name: str = "scene.py") -> Path:
    source = tmp_path / name
    source.write_text(body, encoding="utf-8")
    return source


def _build_two_box(tmp_path: Path) -> dict:
    pytest.importorskip("build123d")
    source = _write_source(tmp_path, TWO_BOX_SOURCE)
    return build_scene(source, tmp_path / "build")


def _checks_by_id(store, project_id):
    return {check["check_id"]: check for check in store.checks(project_id)}


def test_review_motion_two_box_endpoints_pass_intermediate_fails(tmp_path):
    manifest = _build_two_box(tmp_path)
    samples = [
        {"t": 0.0, "drivers": {"j1": 0.0}},
        {"t": 0.5, "drivers": {"j1": -20.0}},
        {"t": 1.0, "drivers": {"j1": -40.0}},
    ]
    result = review_motion(manifest, samples, [{"a": "a", "b": "b"}], tmp_path / "review")

    assert result["ok"] is True
    assert result["status"] == "fail"
    assert result["summary"]["checked_count"] == 3
    assert result["summary"]["measured_count"] == 3
    assert result["summary"]["first_failures"][0]["t"] == pytest.approx(0.5)
    assert result["summary"]["first_failures"][0]["drivers"] == {"j1": -20.0}
    assert result["summary"]["failing_pairs"] == [["a", "b"]]
    assert result["summary"]["minimum_distances"]["a|b"] == pytest.approx(0.0, abs=1e-4)
    assert result["summary"]["maximum_intersection_volumes"]["a|b"] == pytest.approx(1000.0, rel=1e-3)

    # The colliding intermediate sample is the only failing frame.
    assert [frame["pairs"][0]["status"] for frame in result["frames"]] == ["pass", "fail", "pass"]
    assert [frame["status"] for frame in result["frames"]] == ["pass", "fail", "pass"]
    assert result["frames"][0]["pairs"][0]["distance"] == pytest.approx(10.0, abs=1e-4)
    assert result["frames"][1]["pairs"][0]["intersection_volume"] == pytest.approx(1000.0, rel=1e-3)

    evidence = json.loads(Path(result["evidence_path"]).read_text(encoding="utf-8"))
    assert evidence["coverage"] == "sampled_poses_only"
    assert len(evidence["frames"]) == 3


def test_review_motion_rejects_invalid_specs(tmp_path):
    manifest = _build_two_box(tmp_path)
    samples = [{"t": 0.0, "drivers": {"j1": 0.0}}]
    with pytest.raises(ValueError):
        review_motion(manifest, [], [{"a": "a", "b": "b"}], tmp_path / "review")
    with pytest.raises(ValueError):
        review_motion(manifest, samples, [], tmp_path / "review")
    with pytest.raises(ValueError):
        review_motion(manifest, [{"t": float("nan"), "drivers": {}}], [{"a": "a", "b": "b"}], tmp_path / "review")
    with pytest.raises(ValueError):
        review_motion(manifest, samples, [{"a": "a", "b": "b", "min_distance": -1}], tmp_path / "review")
    with pytest.raises(ValueError):
        review_motion(manifest, samples, [{"a": "a", "b": "b", "max_intersection_volume": "big"}], tmp_path / "review")


def test_runtime_review_motion_range_normalization_and_state(tmp_path):
    pytest.importorskip("build123d")
    runtime = Runtime(tmp_path)
    runtime.project("create", name="pair", project_id="p1")
    source = _write_source(tmp_path, TWO_BOX_SOURCE)
    built = runtime.build("p1", source)

    result = runtime.review_motion(
        "p1",
        {"range": {"t": [0, 1], "count": 3, "drivers": {"j1": [0, -40]}}},
        [{"a": "a", "b": "b"}],
    )
    assert result["ok"] is True
    assert result["status"] == "fail"
    assert result["summary"]["sample_count"] == 3
    assert result["summary"]["first_failures"][0]["t"] == pytest.approx(0.5)
    assert Path(result["evidence_path"]).is_file()

    # Review is revision-bound and does not advance the project revision.
    assert runtime.store.get_project("p1")["current_revision"] == built["revision"]
    checks = _checks_by_id(runtime.store, "p1")
    review_checks = {key: value for key, value in checks.items() if key.startswith("review_motion:")}
    assert review_checks
    assert any(check["status"] == "fail" for check in review_checks.values())
    states = {state["name"]: state for state in runtime.store.states("p1")}
    assert any(name.startswith("review_motion:") and state["payload"]["status"] == "fail" for name, state in states.items())


def test_runtime_review_motion_empty_inputs_fail_explicitly(tmp_path):
    pytest.importorskip("build123d")
    runtime = Runtime(tmp_path)
    runtime.project("create", name="pair", project_id="p1")
    runtime.build("p1", _write_source(tmp_path, TWO_BOX_SOURCE))

    with pytest.raises(ValueError):
        runtime.review_motion("p1", [], [{"a": "a", "b": "b"}])
    with pytest.raises(ValueError):
        runtime.review_motion("p1", [{"t": 0.0, "drivers": {"j1": 0.0}}], [])


def test_runtime_review_motion_unknown_measurement_never_pass_and_persists(tmp_path):
    pytest.importorskip("build123d")
    runtime = Runtime(tmp_path)
    runtime.project("create", name="pair", project_id="p1")
    runtime.build("p1", _write_source(tmp_path, TWO_BOX_SOURCE))

    unknown = runtime.review_motion(
        "p1", [{"t": 0.0, "drivers": {"j1": 0.0}}], [{"a": "a", "b": "missing"}]
    )
    assert unknown["status"] == "error"

    checks = _checks_by_id(runtime.store, "p1")
    error_checks = [check for check in checks.values() if check["status"] == "error"]
    assert error_checks
    states = {state["name"]: state for state in runtime.store.states("p1")}
    assert any(
        name.startswith("review_motion:") and state["payload"].get("status") == "error"
        for name, state in states.items()
    )

    # A later valid review on the same revision must not promote stale evidence.
    good = runtime.review_motion(
        "p1", [{"t": 0.0, "drivers": {"j1": 0.0}}], [{"a": "a", "b": "b"}]
    )
    assert good["status"] == "pass"
    checks_after = _checks_by_id(runtime.store, "p1")
    assert any(check["status"] == "error" for check in checks_after.values())


def test_runtime_review_motion_unknown_joint_never_pass(tmp_path):
    pytest.importorskip("build123d")
    runtime = Runtime(tmp_path)
    runtime.project("create", name="pair", project_id="p1")
    runtime.build("p1", _write_source(tmp_path, TWO_BOX_SOURCE))

    result = runtime.review_motion(
        "p1", [{"t": 0.0, "drivers": {"nope": 0.0}}], [{"a": "a", "b": "b"}]
    )
    assert result["status"] == "error"
    assert any(check["status"] == "error" for check in _checks_by_id(runtime.store, "p1").values())


def test_default_driver_change_invalidates_review_and_runs_preserve_evidence(tmp_path):
    runtime = Runtime(tmp_path)
    runtime.project("create", name="default-driver", project_id="p1")
    source = _write_source(tmp_path, DEFAULT_DRIVER_SOURCE)
    runtime.build("p1", source)
    samples = [{"t": 0.0, "drivers": {}}]
    checks = [{"a": "a", "b": "b"}]
    first = runtime.review_motion("p1", samples, checks)
    old_bytes = Path(first["evidence_path"]).read_bytes()
    second = runtime.review_motion("p1", samples, checks)
    assert first["evidence_path"] != second["evidence_path"]
    assert Path(first["evidence_path"]).read_bytes() == old_bytes
    assert first["status"] == second["status"] == "pass"
    source.write_text(DEFAULT_DRIVER_SOURCE.replace('"j1": 0.0', '"j1": -20.0'), encoding="utf-8")
    built = runtime.build("p1", source)
    assert any(c["check_id"] == first["check_id"] for c in built["invalidated"])
    changed = runtime.review_motion("p1", samples, checks)
    assert changed["status"] == "fail"
