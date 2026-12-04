"""Integration tests for the mechanical harness runtime.

These exercise the real build123d backend through the Runtime: native build ->
store revision -> actual measure -> actual PNG, motion -> recorded states and
checks, and revision restore.  They use only their own temporary workspaces.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pytest

from mechharness.runtime import Runtime


def _write_source(path: Path, body: str) -> Path:
    path.write_text(body, encoding="utf-8")
    return path


PLATE_SOURCE = """
from build123d import Box

def build():
    return {
        "definitions": [
            {"id": "plate", "name": "base plate", "shape": Box(80, 50, %(height)d),
             "parameters": {"width": 80, "depth": 50, "height": %(height)d}}
        ],
        "instances": [
            {"id": "base", "definition_id": "plate",
             "pose": {"position": [0, 0, 0], "rotation": [0, 0, 0]}}
        ],
        "relations": [], "drivers": {}, "states": {},
    }
"""

REVOLUTE_SOURCE = """
from build123d import Box

def build():
    box = Box(10, 10, 10)
    return {
        "definitions": [{"id": "box", "shape": box}],
        "instances": [
            {"id": "base", "definition_id": "box",
             "pose": {"position": [0, 0, 0], "rotation": [0, 0, 0]}},
            {"id": "door", "definition_id": "box",
             "pose": {"position": [10, 0, 0], "rotation": [0, 0, 0]}},
        ],
        "relations": [
            {"id": "j1", "type": "revolute", "parent": "base", "child": "door",
             "origin": [0, 0, 0], "axis": [0, 0, 1], "limits": [0.0, 1.0]}
        ],
        "drivers": {}, "states": {},
    }
"""


def _png_signature(path: Path) -> bytes:
    return Path(path).read_bytes()[:8]


def test_build_import_measure_and_render(tmp_path):
    pytest.importorskip("build123d")
    runtime = Runtime(tmp_path)
    project = runtime.project("create", name="plate", project_id="p1")
    assert project["id"] == "p1"

    source = _write_source(tmp_path / "plate.py", PLATE_SOURCE % {"height": 8})
    built = runtime.build("p1", source)
    assert built["ok"] is True
    assert built["revision"] == 1
    assert built["build_id"].startswith("build-")
    assert Path(built["manifest_path"]).is_file()
    assert (tmp_path / ".mechanical" / "artifacts" / "p1" / built["build_id"]).is_dir()

    # Actual measurement comes from the native shape, not the input parameter.
    measured = runtime.measure("p1", {"type": "volume"})
    assert measured["measurement"]["volume"] == pytest.approx(80 * 50 * 8)
    assert measured["check"]["status"] == "pass"

    bounds = runtime.measure("p1", {"type": "bounds", "part": "base"})
    assert bounds["measurement"]["bounds"]["size"] == pytest.approx([80.0, 50.0, 8.0])

    # Rendering writes a real PNG.
    observed = runtime.observe("p1", view="iso")
    assert observed["render"]["status"] == "ok"
    assert observed["render"]["triangles"] > 0
    assert _png_signature(observed["render"]["output_path"]) == b"\x89PNG\r\n\x1a\n"


def test_motion_records_states_and_checks(tmp_path):
    pytest.importorskip("build123d")
    runtime = Runtime(tmp_path)
    runtime.project("create", name="linkage", project_id="p1")

    source = _write_source(tmp_path / "scene.py", REVOLUTE_SOURCE)
    runtime.build("p1", source)

    clean = runtime.motion(
        "p1",
        [
            {"t": 0.0, "drivers": {"j1": 0.0}},
            {"t": 1.0, "drivers": {"j1": 0.5}},
        ],
        label="sweep",
    )
    assert clean["status"] == "pass"
    assert clean["summary"]["sample_count"] == 2
    assert clean["summary"]["coordinates_minmax"]["j1"] == {"min": 0.0, "max": 0.5}
    assert Path(clean["trajectory_path"]).is_file()

    trajectory = json.loads(Path(clean["trajectory_path"]).read_text(encoding="utf-8"))
    assert trajectory["samples"][0]["poses"]["door"]["position"]
    assert set(trajectory["samples"][0]) == {"t", "drivers", "coordinates", "poses", "issues"}

    states = {state["name"]: state for state in runtime.store.states("p1")}
    assert states["motion:sweep"]["payload"]["status"] == "pass"
    checks = {check["check_id"]: check for check in runtime.store.checks("p1")}
    assert checks["motion:sweep"]["status"] == "pass"

    # A limit violation is recorded as fail, never pass.
    limited = runtime.motion("p1", [{"t": 0.0, "drivers": {"j1": 1.5}}], label="over")
    assert limited["status"] == "fail"
    assert limited["summary"]["issue_count"] == 1

    # A structural motion error is recorded as error and raised, never pass.
    with pytest.raises(Exception):
        runtime.motion("p1", [{"t": 0.0, "drivers": {"nope": 1.0}}], label="bad")
    assert {c["check_id"]: c for c in runtime.store.checks("p1")}["motion:bad"]["status"] == "error"


def test_restore_keeps_history_and_geometry(tmp_path):
    pytest.importorskip("build123d")
    runtime = Runtime(tmp_path)
    runtime.project("create", name="plate", project_id="p1")

    first = _write_source(tmp_path / "plate8.py", PLATE_SOURCE % {"height": 8})
    second = _write_source(tmp_path / "plate4.py", PLATE_SOURCE % {"height": 4})
    built1 = runtime.build("p1", first)
    built2 = runtime.build("p1", second)
    assert built2["revision"] == built1["revision"] + 1

    assert runtime.measure("p1", {"type": "volume"})["measurement"]["volume"] == pytest.approx(80 * 50 * 4)

    restored = runtime.revision("p1", "restore", before=built1["revision"], expected_revision=built2["revision"])
    assert restored["restored_from"] == built1["revision"]
    assert restored["revision"] == built2["revision"] + 1

    assert runtime.measure("p1", {"type": "volume"})["measurement"]["volume"] == pytest.approx(80 * 50 * 8)

    revisions = runtime.revision("p1", "list")["revisions"]
    assert [entry["revision"] for entry in revisions] == [1, 2, 3]
    assert revisions[-1]["kind"] == "restore"

def test_helper_change_preserves_old_revision(tmp_path):
    from mechharness.backend import measure_scene
    runtime = Runtime(tmp_path)
    runtime.project('create', name='helper', project_id='p')
    helper = tmp_path / 'helper.py'
    helper.write_text('HEIGHT = 8\n', encoding='utf-8')
    source = tmp_path / 'scene.py'
    source.write_text((PLATE_SOURCE % {'height':8}).replace('from build123d import Box', 'from build123d import Box\nfrom helper import HEIGHT').replace('Box(80, 50, 8)', 'Box(80, 50, HEIGHT)'), encoding='utf-8')
    one = runtime.build('p', source)
    helper.write_text('HEIGHT = 4\n', encoding='utf-8')
    two = runtime.build('p', source)
    assert one['source_hash'] == two['source_hash']
    assert one['output_dir'] != two['output_dir']
    old = runtime.store.scene('p', one['revision'])['scene']
    new = runtime.store.scene('p', two['revision'])['scene']
    assert measure_scene(old, {'type':'volume'})['volume'] == pytest.approx(32000)
    assert measure_scene(new, {'type':'volume'})['volume'] == pytest.approx(16000)
    assert (Path(one['output_dir'])/'source'/'helper.py').read_text() == 'HEIGHT = 8\n'
