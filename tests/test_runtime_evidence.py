"""Runtime evidence regressions: pose validity, pose-bound check ids, observe
metadata, distinct default motion labels and build state after restore."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pytest

from mechharness import backend
from mechharness.runtime import Runtime

# Door hinged at the origin; at q = pi/2 it swings onto the wall.
DOOR_SOURCE = """
from build123d import Box

def build():
    box = Box(10, 10, 10)
    return {
        "definitions": [{"id": "box", "shape": box}],
        "instances": [
            {"id": "base", "definition_id": "box"},
            {"id": "door", "definition_id": "box", "pose": {"position": [12, 0, 0]}},
            {"id": "wall", "definition_id": "box", "pose": {"position": [0, 12, 0]}},
        ],
        "relations": [{"id": "j1", "type": "revolute", "parent": "base", "child": "door",
                       "origin": [0, 0, 0], "axis": [0, 0, 1], "limits": [0.0, %(hi)s]}],
        "drivers": {}, "states": {},
    }
"""


def _runtime(tmp_path, hi="0.1"):
    pytest.importorskip("build123d")
    rt = Runtime(tmp_path / "ws")
    rt.project("create", name="door", project_id="p")
    source = tmp_path / "door.py"
    source.write_text(DOOR_SOURCE % {"hi": hi}, encoding="utf-8")
    built = rt.build("p", source)
    return rt, source, built


def test_measure_with_clamped_driver_is_not_pass(tmp_path):
    rt, _, _ = _runtime(tmp_path, hi="0.1")
    out = rt.measure("p", {"type": "interference", "a": "door", "b": "wall"}, drivers={"j1": 1.5708})
    assert out["check"]["status"] == "fail"
    assert out["measurement"]["issues"], "limit violation must be surfaced"
    assert out["measurement"]["issues"][0]["code"] == "limit_violation"
    assert out["check"]["result"]["pose"]["valid"] is False
    event = rt.store.events("p", kind="measure")[-1]
    assert event["status"] == "fail"


def test_measure_error_status_is_not_ok(tmp_path, monkeypatch):
    rt, _, _ = _runtime(tmp_path)
    monkeypatch.setattr(backend, "measure_scene",
                        lambda manifest, query, drivers=None: {"type": "distance", "status": "unknown", "issues": []})
    out = rt.measure("p", {"type": "distance", "a": "door", "b": "wall"})
    assert out["check"]["status"] == "error"
    assert out["ok"] is False


def test_measure_evidence_is_bound_to_pose(tmp_path):
    rt, _, _ = _runtime(tmp_path, hi="2.0")
    query = {"type": "interference", "a": "door", "b": "wall"}
    bad = rt.measure("p", query, drivers={"j1": 1.5708})
    good = rt.measure("p", query, drivers={"j1": 0.0})
    assert bad["check"]["status"] == "fail"
    assert good["check"]["status"] == "pass"
    assert bad["check"]["check_id"] != good["check"]["check_id"]
    checks = {c["check_id"]: c for c in rt.store.checks("p")}
    # The earlier fail is not overwritten by the later pass at another pose.
    assert checks[bad["check"]["check_id"]]["status"] == "fail"
    assert checks[good["check"]["check_id"]]["status"] == "pass"
    pose = checks[bad["check"]["check_id"]]["result"]["pose"]
    assert pose["drivers"] == {"j1": 1.5708}
    assert pose["coordinates"]["j1"] == pytest.approx(1.5708)
    # Same pose -> same id (idempotent re-measure updates in place).
    again = rt.measure("p", query, drivers={"j1": 1.5708})
    assert again["check"]["check_id"] == bad["check"]["check_id"]


def test_observe_records_drivers_and_flags_invalid_pose(tmp_path):
    rt, _, _ = _runtime(tmp_path, hi="0.1")
    out = rt.observe("p", drivers={"j1": 3.0})
    metadata = out["artifact"]["metadata"]
    assert metadata["drivers"] == {"j1": 3.0}
    assert metadata["coordinates"]["j1"] == pytest.approx(0.1)
    assert metadata["issues"] and metadata["issues"][0]["code"] == "limit_violation"
    assert out["status"] == "fail"
    assert rt.store.events("p", kind="observe")[-1]["status"] == "fail"

    clean = rt.observe("p", drivers={"j1": 0.05})
    assert clean["status"] == "pass"
    assert clean["artifact"]["metadata"]["drivers"] == {"j1": 0.05}


def test_default_motion_label_does_not_overwrite_other_inputs(tmp_path):
    rt, _, _ = _runtime(tmp_path, hi="0.1")
    first = rt.motion("p", [{"t": 0.0, "drivers": {"j1": 0.0}}])
    second = rt.motion("p", [{"t": 0.0, "drivers": {"j1": 0.5}}])
    assert first["status"] == "pass"
    assert second["status"] == "fail"
    assert first["check"]["check_id"] != second["check"]["check_id"]
    checks = {c["check_id"]: c["status"] for c in rt.store.checks("p")}
    assert checks[first["check"]["check_id"]] == "pass"
    assert checks[second["check"]["check_id"]] == "fail"
    assert first["trajectory_path"] != second["trajectory_path"]
    # Explicit labels keep their caller-chosen identity.
    assert rt.motion("p", [{"t": 0.0, "drivers": {"j1": 0.0}}], label="sweep")["check"]["check_id"] == "motion:sweep"


def test_restore_carries_build_state_of_restored_revision(tmp_path):
    rt, source, first = _runtime(tmp_path, hi="0.1")
    source.write_text(DOOR_SOURCE % {"hi": "0.2"}, encoding="utf-8")
    second = rt.build("p", source)
    restored = rt.revision("p", "restore", before=first["revision"], expected_revision=second["revision"])
    new_revision = restored["revision"]
    states = {s["name"]: s["payload"] for s in rt.store.states("p", new_revision)}
    assert states["build"]["output_dir"] == first["output_dir"]
    motion = rt.motion("p", [{"t": 0.0, "drivers": {"j1": 0.05}}], label="after_restore")
    assert Path(motion["trajectory_path"]).resolve().is_relative_to(Path(first["output_dir"]).resolve())


def test_motion_without_build_state_fails_loudly(tmp_path):
    rt, _, _ = _runtime(tmp_path, hi="0.1")
    scene = rt.store.scene("p")["scene"]
    revision = rt.store.import_scene("p", scene, message="direct import, no build")["revision"]
    with pytest.raises(ValueError, match="no build state"):
        rt.motion("p", [{"t": 0.0, "drivers": {"j1": 0.0}}], label="x")
    assert not (rt.artifacts_root / "p" / f"build-r{revision}").exists()
