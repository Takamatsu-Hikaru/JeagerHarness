"""Tests for mechharness.vision.scene_export."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
import trimesh

from mechharness.vision import render_views, scene_export


def test_export_mesh_creates_valid_workbench_scene_package(tmp_path: Path) -> None:
    stl = tmp_path / "block.stl"
    trimesh.creation.box(extents=(10.0, 20.0, 30.0)).export(stl)
    out = tmp_path / "pkg"
    res = scene_export.export_scene(stl, out, part_id="demo_block", unit="mm")

    assert res["parts"] == 1
    assert (out / "scene.json").is_file()
    assert (out / "animation.json").is_file()
    scene = json.loads((out / "scene.json").read_text(encoding="utf-8"))
    anim = json.loads((out / "animation.json").read_text(encoding="utf-8"))
    assert scene["parts"][0]["id"] == "demo_block"
    mesh_rel = scene["parts"][0]["pieces"][0]["mesh"]
    assert (out / mesh_rel).is_file()
    assert anim["frame_count"] == 1
    assert "demo_block" in anim["tracks"]


def test_export_blend_reuses_blend_to_scene_with_real_blender(tmp_path: Path) -> None:
    blender = render_views.find_blender()
    if blender is None:
        pytest.skip("Blender executable not installed")

    blend_file = tmp_path / "cube.blend"
    make_script = tmp_path / "make_cube.py"
    make_script.write_text(
        "import bpy, sys\n"
        "bpy.ops.wm.read_factory_settings(use_empty=True)\n"
        "bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0, 0, 1))\n"
        "bpy.context.scene.frame_start = 1\n"
        "bpy.context.scene.frame_end = 2\n"
        "bpy.ops.wm.save_as_mainfile(filepath=sys.argv[sys.argv.index('--') + 1])\n",
        encoding="utf-8",
    )
    subprocess.run(
        [str(blender), "-b", "--factory-startup", "--python-exit-code", "1", "--python", str(make_script), "--", str(blend_file)],
        check=True,
        capture_output=True,
        text=True,
    )
    assert blend_file.is_file()

    out = tmp_path / "blend_pkg"
    res = scene_export.export_scene(blend_file, out)
    assert res["parts"] >= 1
    assert (out / "scene.json").is_file()
    assert (out / "animation.json").is_file()
    stl_files = list((out / "meshes").glob("*.stl"))
    assert len(stl_files) >= 1
    anim = json.loads((out / "animation.json").read_text(encoding="utf-8"))
    assert anim["frame_count"] == 2


def test_scene_export_negative_controls(tmp_path: Path) -> None:
    """Negative controls: missing source and unsupported extension fail clearly."""
    with pytest.raises(FileNotFoundError):
        scene_export.export_scene(tmp_path / "missing.stl", tmp_path / "out")

    bad = tmp_path / "notes.txt"
    bad.write_text("hello", encoding="utf-8")
    with pytest.raises(ValueError, match="Unsupported source extension"):
        scene_export.export_scene(bad, tmp_path / "out")


def test_scene_export_cli_mesh(tmp_path: Path) -> None:
    stl = tmp_path / "cube.stl"
    trimesh.creation.box(extents=(5.0, 5.0, 5.0)).export(stl)
    out = tmp_path / "cli_pkg"
    res = subprocess.run(
        [sys.executable, "-m", "mechharness.vision", "scene_export", str(stl), str(out)],
        check=True,
        capture_output=True,
        text=True,
    )
    assert (out / "scene.json").is_file()
    assert "SCENE_EXPORT" in res.stdout
