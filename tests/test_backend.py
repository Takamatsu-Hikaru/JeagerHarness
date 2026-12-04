"""Contract tests for the native geometry backend and kinematics layer.

Kinematics-only tests are stdlib/numpy-free and always runnable; geometry and
render tests require build123d/OCP and matplotlib (the configured runtime).
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pytest

from mechharness import kinematics
from mechharness.backend import (
    build_scene,
    evaluate,
    load_shapes,
    measure_scene,
    render_scene,
    sample_motion,
)
from mechharness.kinematics import (
    MANIFEST_SCHEMA,
    ConflictError,
    CycleError,
    MissingReferenceError,
    UnresolvedDependencyError,
    UnsupportedRelationError,
    apply_transform,
    pose_matrix,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _mk(definitions=None, instances=None, relations=None, drivers=None, states=None):
    return {
        "definitions": definitions if definitions is not None else [{"id": "p"}],
        "instances": instances
        if instances is not None
        else [{"id": "base", "definition_id": "p", "pose": {"position": [0, 0, 0], "rotation": [0, 0, 0]}}],
        "relations": relations if relations is not None else [],
        "drivers": drivers if drivers is not None else {},
        "states": states if states is not None else {},
    }


def _instance(iid, position=(0, 0, 0), rotation=(0, 0, 0), definition_id="p", parent_id=None):
    return {
        "id": iid,
        "definition_id": definition_id,
        "parent_id": parent_id,
        "pose": {"position": list(position), "rotation": list(rotation)},
    }


def _write_source(tmp_path: Path, body: str, name: str = "scene.py") -> Path:
    source = tmp_path / name
    source.write_text(body, encoding="utf-8")
    return source


BOX_SOURCE = """
from build123d import Box

def build():
    box = Box(10, 10, 10)
    return {
        "definitions": [{"id": "box", "shape": box}],
        "instances": [
            {"id": "a", "definition_id": "box",
             "pose": {"position": [0, 0, 0], "rotation": [0, 0, 0]}},
            {"id": "b", "definition_id": "box",
             "pose": {"position": [%(x)f, 0, 0], "rotation": [0, 0, 0]}},
        ],
        "relations": [],
        "drivers": {},
        "states": {},
    }
"""


def _dim_source(dim):
    return f"""
from build123d import Box

def build():
    box = Box({dim}, 10, 10)
    return {{
        "definitions": [{{"id": "box", "shape": box}}],
        "instances": [
            {{"id": "a", "definition_id": "box",
              "pose": {{"position": [0, 0, 0], "rotation": [0, 0, 0]}}}}
        ],
        "relations": [],
        "drivers": {{}},
        "states": {{}},
    }}
"""


def _png_signature(path: Path) -> bytes:
    with open(path, "rb") as handle:
        return handle.read(8)


# ---------------------------------------------------------------------------
# Kinematics: transform tree / FK
# ---------------------------------------------------------------------------


def test_static_pose_becomes_world_translation():
    scene = _mk(instances=[_instance("base", position=(10, 20, 30))])
    result = evaluate(scene)
    assert result["transforms"]["base"][0][3] == 10
    assert result["transforms"]["base"][1][3] == 20
    assert result["transforms"]["base"][2][3] == 30
    assert result["coordinates"] == {}


def test_revolute_fk_uses_radians_and_joint_frame():
    scene = _mk(
        instances=[
            _instance("base"),
            _instance("door", position=(1, 0, 0)),
        ],
        relations=[
            {"id": "j1", "type": "revolute", "parent": "base", "child": "door",
             "origin": [0, 0, 0], "axis": [0, 0, 1]},
        ],
        drivers={"j1": 0.5},
    )
    result = evaluate(scene)
    assert result["coordinates"]["j1"] == pytest.approx(0.5)
    pos = result["transforms"]["door"]
    assert pos[0][3] == pytest.approx(math.cos(0.5))
    assert pos[1][3] == pytest.approx(math.sin(0.5))
    assert pos[2][3] == pytest.approx(0.0)


def test_prismatic_fk_translates_along_axis():
    scene = _mk(
        instances=[_instance("base"), _instance("jaw")],
        relations=[
            {"id": "s1", "type": "prismatic", "parent": "base", "child": "jaw",
             "origin": [0, 0, 0], "axis": [1, 0, 0], "limits": [0, 40]},
        ],
        drivers={"s1": 10},
    )
    result = evaluate(scene)
    assert result["coordinates"]["s1"] == pytest.approx(10)
    assert result["transforms"]["jaw"][0][3] == pytest.approx(10)
    assert result["transforms"]["jaw"][1][3] == pytest.approx(0)


def test_zero_q_arbitrary_axis_preserves_child_static_orientation():
    scene = _mk(
        instances=[
            _instance("base"),
            _instance("child", position=(1, 2, 3), rotation=(10, 20, 30)),
        ],
        relations=[
            {"id": "j1", "type": "revolute", "parent": "base", "child": "child",
             "origin": [5, 6, 7], "axis": [1, 1, 0]},
        ],
    )
    result = evaluate(scene)
    m = result["transforms"]["child"]

    # World = T(origin) * I * pose: rotation is exactly the static pose
    # rotation and translation is origin + pose.position.
    pose = pose_matrix({"position": [1, 2, 3], "rotation": [10, 20, 30]})
    for i in range(3):
        for j in range(3):
            assert m[i][j] == pytest.approx(pose[i][j])
    assert m[0][3] == pytest.approx(6)
    assert m[1][3] == pytest.approx(8)
    assert m[2][3] == pytest.approx(10)


def test_prismatic_x_moves_without_rotating_box():
    scene = _mk(
        instances=[_instance("base"), _instance("box")],
        relations=[
            {"id": "s1", "type": "prismatic", "parent": "base", "child": "box",
             "origin": [0, 0, 0], "axis": [1, 0, 0]},
        ],
        drivers={"s1": 10},
    )
    m = evaluate(scene)["transforms"]["box"]
    assert [m[0][3], m[1][3], m[2][3]] == pytest.approx([10, 0, 0])
    for i in range(3):
        for j in range(3):
            assert m[i][j] == pytest.approx(1.0 if i == j else 0.0)


def test_y_revolute_endpoint_transforms_correctly():
    scene = _mk(
        instances=[_instance("base"), _instance("arm")],
        relations=[
            {"id": "j1", "type": "revolute", "parent": "base", "child": "arm",
             "origin": [0, 0, 0], "axis": [0, 1, 0]},
        ],
        drivers={"j1": math.pi / 2},
    )
    m = evaluate(scene)["transforms"]["arm"]
    assert apply_transform(m, [1, 0, 0]) == pytest.approx([0, 0, -1])
    assert apply_transform(m, [0, 0, 1]) == pytest.approx([1, 0, 0])
    assert apply_transform(m, [0, 1, 0]) == pytest.approx([0, 1, 0])


def test_parent_id_tree_composes_with_pose():
    scene = _mk(
        instances=[
            _instance("root", position=(1, 0, 0)),
            _instance("child", position=(0, 2, 0), parent_id="root"),
        ]
    )
    result = evaluate(scene)
    assert result["transforms"]["child"][0][3] == pytest.approx(1)
    assert result["transforms"]["child"][1][3] == pytest.approx(2)


# ---------------------------------------------------------------------------
# Kinematics: transmission propagation
# ---------------------------------------------------------------------------


def _revolute(rid, parent, child, axis=(0, 0, 1)):
    return {"id": rid, "type": "revolute", "parent": parent, "child": child,
            "origin": [0, 0, 0], "axis": list(axis)}


def _prismatic(rid, parent, child, axis=(0, 0, 1)):
    return {"id": rid, "type": "prismatic", "parent": parent, "child": child,
            "origin": [0, 0, 0], "axis": list(axis)}


def test_gear_propagation_ratio_and_phase():
    scene = _mk(
        instances=[_instance("base"), _instance("g1"), _instance("g2")],
        relations=[
            _revolute("j1", "base", "g1"),
            _revolute("j2", "base", "g2"),
            {"id": "ratio", "type": "gear", "input": "j1", "output": "j2",
             "ratio": -0.5, "phase": 0.2},
        ],
        drivers={"j1": 0.5},
    )
    result = evaluate(scene)
    assert result["coordinates"]["j1"] == pytest.approx(0.5)
    assert result["coordinates"]["j2"] == pytest.approx(-0.5 * 0.5 + 0.2)


def test_screw_propagation_linear_output():
    scene = _mk(
        instances=[_instance("base"), _instance("rot"), _instance("slide")],
        relations=[
            _revolute("spin", "base", "rot"),
            _prismatic("slide", "base", "slide", axis=(0, 0, 1)),
            {"id": "feed", "type": "screw", "input": "spin", "output": "slide", "lead": 4},
        ],
        drivers={"spin": 2 * math.pi},
    )
    result = evaluate(scene)
    assert result["coordinates"]["slide"] == pytest.approx(4.0)


def test_slider_crank_propagation():
    scene = _mk(
        instances=[_instance("base"), _instance("crank"), _instance("slider")],
        relations=[
            _revolute("spin", "base", "crank"),
            _prismatic("slide", "base", "slider", axis=(0, 0, 1)),
            {"id": "link", "type": "slider_crank", "input": "spin", "output": "slide",
             "radius": 10, "rod_length": 35},
        ],
        drivers={"spin": 0},
    )
    result = evaluate(scene)
    assert result["coordinates"]["slide"] == pytest.approx(45.0)


def test_transmission_chain_topological_order():
    scene = _mk(
        instances=[_instance("base"), _instance("a"), _instance("b"), _instance("c")],
        relations=[
            _revolute("j1", "base", "a"),
            _revolute("j2", "base", "b"),
            _revolute("j3", "base", "c"),
            {"id": "g1", "type": "gear", "input": "j1", "output": "j2", "ratio": 2},
            {"id": "g2", "type": "gear", "input": "j2", "output": "j3", "ratio": 3},
        ],
        drivers={"j1": 1.0},
    )
    result = evaluate(scene)
    assert result["coordinates"]["j2"] == pytest.approx(2.0)
    assert result["coordinates"]["j3"] == pytest.approx(6.0)


def test_limits_clamp_final_q_and_report_issue():
    scene = _mk(
        instances=[_instance("base"), _instance("door")],
        relations=[
            {"id": "j1", "type": "revolute", "parent": "base", "child": "door",
             "origin": [0, 0, 0], "axis": [0, 0, 1], "limits": [0, 1.0]},
        ],
        drivers={"j1": 1.5},
    )
    result = evaluate(scene)
    assert result["coordinates"]["j1"] == pytest.approx(1.0)
    assert result["issues"][0]["code"] == "limit_violation"
    assert result["issues"][0]["value"] == pytest.approx(1.5)


def test_sample_motion_returns_poses_and_limit_issues():
    scene = _mk(
        instances=[_instance("base"), _instance("door")],
        relations=[
            {"id": "j1", "type": "revolute", "parent": "base", "child": "door",
             "origin": [0, 0, 0], "axis": [0, 0, 1], "limits": [0, 1.0]},
        ],
    )
    samples = sample_motion(
        scene,
        [
            {"t": 0.0, "drivers": {"j1": 0.0}},
            {"t": 1.0, "drivers": {"j1": 1.5}},
        ],
    )
    assert len(samples) == 2
    assert samples[0]["coordinates"]["j1"] == pytest.approx(0.0)
    assert samples[0]["issues"] == []
    assert samples[1]["coordinates"]["j1"] == pytest.approx(1.0)
    assert samples[1]["issues"][0]["code"] == "limit_violation"
    assert samples[1]["poses"]["door"]["position"]


def test_backend_reexports_motion_api():
    from mechharness import backend

    assert backend.evaluate is evaluate
    assert backend.sample_motion is sample_motion


# ---------------------------------------------------------------------------
# Kinematics: explicit failures
# ---------------------------------------------------------------------------


def test_unsupported_relation_type():
    scene = _mk(
        relations=[{"id": "weird", "type": "planar", "parent": "base", "child": "base"}]
    )
    with pytest.raises(UnsupportedRelationError):
        evaluate(scene)


def test_unsupported_transmission_joint_types():
    scene = _mk(
        instances=[_instance("base"), _instance("a"), _instance("b")],
        relations=[
            _prismatic("s1", "base", "a"),
            _prismatic("s2", "base", "b"),
            {"id": "g", "type": "gear", "input": "s1", "output": "s2", "ratio": 2},
        ],
        drivers={"s1": 1},
    )
    with pytest.raises(UnsupportedRelationError):
        evaluate(scene)


def test_missing_definition_reference():
    scene = _mk(instances=[_instance("base", definition_id="missing")])
    with pytest.raises(MissingReferenceError):
        evaluate(scene)


def test_missing_driver_joint_reference():
    scene = _mk(drivers={"nope": 1.0})
    with pytest.raises(MissingReferenceError):
        evaluate(scene)


def test_tree_cycle():
    scene = _mk(
        instances=[
            _instance("a", parent_id="b"),
            _instance("b", parent_id="a"),
        ]
    )
    with pytest.raises(CycleError):
        evaluate(scene)


def test_transmission_cycle():
    scene = _mk(
        instances=[_instance("base"), _instance("a"), _instance("b")],
        relations=[
            _revolute("j1", "base", "a"),
            _revolute("j2", "base", "b"),
            {"id": "g1", "type": "gear", "input": "j1", "output": "j2", "ratio": 2},
            {"id": "g2", "type": "gear", "input": "j2", "output": "j1", "ratio": 0.5},
        ],
        drivers={"j1": 1},
    )
    with pytest.raises(CycleError):
        evaluate(scene)


def test_conflict_multiple_joint_parents():
    scene = _mk(
        instances=[_instance("base"), _instance("a"), _instance("door")],
        relations=[
            _revolute("j1", "base", "door"),
            _revolute("j2", "a", "door"),
        ],
    )
    with pytest.raises(ConflictError):
        evaluate(scene)


def test_conflict_driver_and_transmission_output():
    scene = _mk(
        instances=[_instance("base"), _instance("a"), _instance("b")],
        relations=[
            _revolute("j1", "base", "a"),
            _revolute("j2", "base", "b"),
            {"id": "g", "type": "gear", "input": "j1", "output": "j2", "ratio": 2},
        ],
        drivers={"j1": 1, "j2": 3},
    )
    with pytest.raises(ConflictError):
        evaluate(scene)


def test_conflict_two_transmissions_same_output():
    scene = _mk(
        instances=[_instance("base"), _instance("a"), _instance("b"), _instance("c")],
        relations=[
            _revolute("j1", "base", "a"),
            _revolute("j2", "base", "b"),
            _revolute("j3", "base", "c"),
            {"id": "g1", "type": "gear", "input": "j1", "output": "j3", "ratio": 2},
            {"id": "g2", "type": "gear", "input": "j2", "output": "j3", "ratio": 3},
        ],
        drivers={"j1": 1, "j2": 1},
    )
    with pytest.raises(ConflictError):
        evaluate(scene)


def test_unresolved_transmission_dependency():
    scene = _mk(
        instances=[_instance("base"), _instance("a"), _instance("b")],
        relations=[
            _revolute("j1", "base", "a"),
            _revolute("j2", "base", "b"),
            {"id": "g", "type": "gear", "input": "j1", "output": "j2", "ratio": 2},
        ],
    )
    with pytest.raises(UnresolvedDependencyError):
        evaluate(scene)


def test_driving_fixed_joint_is_conflict():
    scene = _mk(
        instances=[_instance("base"), _instance("child")],
        relations=[{"id": "f", "type": "fixed", "parent": "base", "child": "child",
                    "origin": [0, 0, 0], "axis": [0, 0, 1]}],
        drivers={"f": 1.0},
    )
    with pytest.raises(ConflictError):
        evaluate(scene)


# ---------------------------------------------------------------------------
# Geometry: build / STEP roundtrip / measurement
# ---------------------------------------------------------------------------


def test_build_scene_step_roundtrip_and_manifest(tmp_path):
    build123d = pytest.importorskip("build123d")
    source = _write_source(
        tmp_path,
        """
from build123d import Box

def build():
    return {
        "definitions": [
            {"id": "plate", "name": "base plate", "shape": Box(80, 50, 8),
             "parameters": {"width": 80},
             "ports": {"mount": {"position": [0, 0, 0], "axis": [0, 0, 1]}}}
        ],
        "instances": [
            {"id": "base", "definition_id": "plate",
             "pose": {"position": [0, 0, 0], "rotation": [0, 0, 0]}}
        ],
        "relations": [], "drivers": {}, "states": {},
    }
""",
    )
    manifest = build_scene(source, tmp_path / "out")

    assert manifest["schema"] == MANIFEST_SCHEMA
    assert manifest["metadata"]["backend"] == "build123d"
    assert manifest["metadata"]["version"]["build123d"]
    assert len(manifest["metadata"]["source"]["hash"]) == 64
    assert manifest["metadata"]["cache_key"]
    assert Path(manifest["metadata"]["source"]["path"]).is_absolute()

    definition = manifest["definitions"][0]
    assert "shape" not in definition
    assert Path(definition["step"]).is_absolute() and Path(definition["step"]).is_file()
    assert Path(definition["stl"]).is_absolute() and Path(definition["stl"]).is_file()
    assert Path(manifest["metadata"]["assembly_step"]).is_file()

    native = build123d.Box(80, 50, 8)
    assert definition["properties"]["volume"] == pytest.approx(float(native.volume))
    assert definition["properties"]["bounds"]["size"] == pytest.approx([80.0, 50.0, 8.0])
    assert definition["properties"]["geometry_hash"]

    shapes = load_shapes(manifest)
    assert set(shapes) == {"plate"}
    assert shapes["plate"].volume == pytest.approx(float(native.volume))


def test_build_scene_measure_distance_and_interference(tmp_path):
    pytest.importorskip("build123d")
    source = _write_source(tmp_path, BOX_SOURCE % {"x": 30.0})
    manifest = build_scene(source, tmp_path / "out")

    distance = measure_scene(manifest, {"type": "distance", "a": "a", "b": "b"})
    assert distance["status"] == "ok"
    assert distance["distance"] == pytest.approx(20.0, abs=1e-4)

    interference = measure_scene(manifest, {"type": "interference", "a": "a", "b": "b"})
    assert interference["status"] == "clear"
    assert interference["intersection_volume"] == pytest.approx(0.0, abs=1e-6)

    volume = measure_scene(manifest, {"type": "volume"})
    assert volume["volume"] == pytest.approx(2000.0)


def test_build_scene_measure_interference_when_overlapping(tmp_path):
    pytest.importorskip("build123d")
    source = _write_source(tmp_path, BOX_SOURCE % {"x": 0.0})
    manifest = build_scene(source, tmp_path / "out")

    interference = measure_scene(manifest, {"type": "interference", "a": "a", "b": "b"})
    assert interference["status"] == "interfering"
    assert interference["intersection_volume"] == pytest.approx(1000.0, rel=1e-3)


def test_per_instance_pose_applies_world_transform(tmp_path):
    build123d = pytest.importorskip("build123d")
    source = _write_source(
        tmp_path,
        """
from build123d import Box

def build():
    return {
        "definitions": [{"id": "box", "shape": Box(10, 20, 30)}],
        "instances": [
            {"id": "a", "definition_id": "box",
             "pose": {"position": [0, 0, 0], "rotation": [0, 0, 90]}}
        ],
        "relations": [], "drivers": {}, "states": {},
    }
""",
    )
    manifest = build_scene(source, tmp_path / "out")

    native = build123d.Box(10, 20, 30)
    bb = native.bounding_box()
    corners = [
        [x, y, z]
        for x in (bb.min.X, bb.max.X)
        for y in (bb.min.Y, bb.max.Y)
        for z in (bb.min.Z, bb.max.Z)
    ]
    matrix = pose_matrix({"position": [0, 0, 0], "rotation": [0, 0, 90]})
    world = [apply_transform(matrix, c) for c in corners]
    expected_size = [
        max(c[i] for c in world) - min(c[i] for c in world) for i in range(3)
    ]

    bounds = measure_scene(manifest, {"type": "bounds", "part": "a"})
    assert bounds["bounds"]["size"] == pytest.approx(expected_size, abs=1e-6)


def test_build_scene_cache_reuse_and_no_stale(tmp_path):
    pytest.importorskip("build123d")
    source = _write_source(tmp_path, BOX_SOURCE % {"x": 30.0})
    out = tmp_path / "out"

    first = build_scene(source, out)
    second = build_scene(source, out)
    assert first == second  # deterministic reuse, not a silent rebuild

    source.write_text(BOX_SOURCE % {"x": 40.0}, encoding="utf-8")
    third = build_scene(source, out)
    assert third["metadata"]["cache_key"] != first["metadata"]["cache_key"]
    assert third["metadata"]["source"]["hash"] != first["metadata"]["source"]["hash"]

    distance = measure_scene(third, {"type": "distance", "a": "a", "b": "b"})
    assert distance["distance"] == pytest.approx(30.0, abs=1e-4)


def test_geometry_hash_is_native_and_stable(tmp_path):
    pytest.importorskip("build123d")
    source = _write_source(tmp_path, _dim_source(10), name="scene.py")
    first = build_scene(source, tmp_path / "out1")

    # Same geometry, different comment / path / time must keep the fingerprint.
    source.write_text("# comment-only change\n" + _dim_source(10), encoding="utf-8")
    second = build_scene(source, tmp_path / "out2")
    assert (
        first["definitions"][0]["properties"]["geometry_hash"]
        == second["definitions"][0]["properties"]["geometry_hash"]
    )

    # A real dimension change must change the fingerprint.
    source.write_text(_dim_source(12), encoding="utf-8")
    third = build_scene(source, tmp_path / "out3")
    assert (
        third["definitions"][0]["properties"]["geometry_hash"]
        != first["definitions"][0]["properties"]["geometry_hash"]
    )
    assert third["definitions"][0]["properties"]["bounds"]["size"] == pytest.approx(
        [12.0, 10.0, 10.0]
    )


def test_build_scene_repairs_tampered_artifact(tmp_path):
    pytest.importorskip("build123d")
    source = _write_source(tmp_path, BOX_SOURCE % {"x": 30.0})
    out = tmp_path / "out"

    first = build_scene(source, out)
    step = Path(first["definitions"][0]["step"])
    step.write_bytes(b"corrupted")

    second = build_scene(source, out)
    assert second["metadata"]["cache_key"] == first["metadata"]["cache_key"]
    assert step.read_bytes() != b"corrupted"
    assert (
        hashlib.sha256(step.read_bytes()).hexdigest()
        == second["definitions"][0]["step_sha256"]
    )
    assert load_shapes(second)["box"].volume == pytest.approx(1000.0)


def test_local_helper_edit_invalidates_cache_and_geometry(tmp_path):
    pytest.importorskip("build123d")
    helper = tmp_path / "helper.py"
    helper.write_text("DIMS = (10, 10, 10)\n", encoding="utf-8")
    scene = tmp_path / "scene.py"
    scene.write_text(
        """
from build123d import Box
import helper

def build():
    return {
        "definitions": [{"id": "box", "shape": Box(*helper.DIMS)}],
        "instances": [
            {"id": "a", "definition_id": "box",
             "pose": {"position": [0, 0, 0], "rotation": [0, 0, 0]}}
        ],
        "relations": [], "drivers": {}, "states": {},
    }
""",
        encoding="utf-8",
    )
    out = tmp_path / "out"

    first = build_scene(scene, out)
    assert first["definitions"][0]["properties"]["bounds"]["size"] == pytest.approx(
        [10.0, 10.0, 10.0]
    )

    helper.write_text("DIMS = (10, 10, 20)\n", encoding="utf-8")
    second = build_scene(scene, out)

    assert second["metadata"]["cache_key"] != first["metadata"]["cache_key"]
    assert second["definitions"][0]["properties"]["bounds"]["size"] == pytest.approx(
        [10.0, 10.0, 20.0]
    )
    assert (
        second["definitions"][0]["properties"]["geometry_hash"]
        != first["definitions"][0]["properties"]["geometry_hash"]
    )


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------


def test_render_scene_writes_real_png(tmp_path):
    pytest.importorskip("build123d")
    source = _write_source(tmp_path, BOX_SOURCE % {"x": 30.0})
    manifest = build_scene(source, tmp_path / "out")

    png = tmp_path / "render.png"
    result = render_scene(manifest, png, view="iso", highlight="b")
    assert result["status"] == "ok"
    assert result["output_path"] == str(png.resolve())
    assert result["triangles"] > 0

    data = png.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert len(data) > 500
