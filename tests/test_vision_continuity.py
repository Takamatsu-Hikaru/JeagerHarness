"""Tests for mechharness.vision.film.continuity and blender/camera_readback.py."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from mechharness.vision import render_views
from mechharness.vision.film import continuity


def _smooth_sequence(n: int = 15, size: tuple[int, int] = (160, 90)) -> list[np.ndarray]:
    w, h = size
    frames = []
    for i in range(n):
        val = int(40 + i * 4)
        arr = np.full((h, w, 3), val, dtype=np.uint8)
        # Slowly moving bright bar
        x0 = 20 + i * 3
        arr[20:60, x0 : x0 + 20] = 200
        frames.append(arr)
    return frames


def test_picture_jumps_clean_passes_and_inserted_jump_is_flagged() -> None:
    ref = _smooth_sequence(15)
    ours_smooth = _smooth_sequence(15)
    clean = continuity.check_picture_jumps(ours_smooth, ref, f0=100)
    assert clean["ok"] is True
    assert clean["jumps"] == []

    # Negative control: insert a sudden bright flash on frame index 7 (frame 107) only in ours
    ours_jump = [f.copy() for f in ours_smooth]
    ours_jump[7] = np.full_like(ours_jump[7], 245)
    flagged = continuity.check_picture_jumps(ours_jump, ref, f0=100)
    assert flagged["ok"] is False
    assert 107 in flagged["jumps"]

    # If the reference film has the exact same cut at frame 107, it must NOT be flagged
    ref_cut = [f.copy() for f in ref]
    ref_cut[7] = np.full_like(ref_cut[7], 245)
    same_cut = continuity.check_picture_jumps(ours_jump, ref_cut, f0=100)
    assert same_cut["ok"] is True


def test_camera_curve_smooth_passes_and_spike_or_constant_key_flagged() -> None:
    # Smooth camera turning 0.5 deg/frame and moving 0.1 m/frame
    v = np.full(20, 0.10)
    w = np.full(20, 0.50)
    ok_res = continuity.check_camera(v, w, const_keys=[], f0=50)
    assert ok_res["ok"] is True

    # Negative control 1: rotation spike at step 10 (50+10 = 60 -> 61)
    w_spike = w.copy()
    w_spike[10] = 6.0  # > 3 * 0.5 + 1.0 = 2.5 deg
    bad_rot = continuity.check_camera(v, w_spike, f0=50)
    assert bad_rot["ok"] is False
    assert 60 in bad_rot["spike_indices"]

    # Negative control 2: translation spike (> 3x neighbours AND > 5x p90)
    v_spike = v.copy()
    v_spike[8] = 1.2
    bad_pos = continuity.check_camera(v_spike, w, f0=50)
    assert bad_pos["ok"] is False
    assert 58 in bad_pos["spike_indices"]

    # Negative control 3: CONSTANT keyframe
    bad_const = continuity.check_camera(v, w, const_keys=[55], f0=50)
    assert bad_const["ok"] is False
    assert bad_const["const_keys"] == [55]


def test_camera_pinned_allowlist_and_popping_checks() -> None:
    # Lens-effect names are allowed; solid objects are flagged
    ok_pin = continuity.check_camera_pinned(["lens_flare_main", "vignette_card", "cam_bloom"])
    assert ok_pin["ok"] is True
    bad_pin = continuity.check_camera_pinned(["lens_flare_main", "hero_ship_hull"])
    assert bad_pin["ok"] is False
    assert bad_pin["solid_pinned"] == ["hero_ship_hull"]

    assert continuity.check_popping({})["ok"] is True
    bad_pop = continuity.check_popping({"crate_01": [12]})
    assert bad_pop["ok"] is False
    assert bad_pop["pops"] == {"crate_01": [12]}


def test_camera_readback_real_blender_detects_pinned_solid_and_pop(tmp_path: Path) -> None:
    blender = render_views.find_blender()
    if blender is None:
        pytest.skip("Blender executable not installed")

    blend_file = tmp_path / "shot.blend"
    script = tmp_path / "build_shot.py"
    script.write_text(
        "import bpy, sys\n"
        "bpy.ops.wm.read_factory_settings(use_empty=True)\n"
        "sc = bpy.context.scene\n"
        "sc.frame_start, sc.frame_end = 1, 10\n"
        "cd = bpy.data.cameras.new('Cam')\n"
        "cam = bpy.data.objects.new('Cam', cd)\n"
        "sc.collection.objects.link(cam)\n"
        "sc.camera = cam\n"
        "for f in (1, 10):\n"
        "    cam.location = (0.0, -5.0 + f * 0.1, 1.0)\n"
        "    cam.keyframe_insert('location', frame=f)\n"
        "bpy.ops.mesh.primitive_cube_add(size=0.5, location=(0, 0, 0))\n"
        "cube = bpy.context.active_object\n"
        "cube.name = 'solid_prop'\n"
        "cube.parent = cam\n"
        "cube.hide_render = False; cube.keyframe_insert('hide_render', frame=1)\n"
        "cube.hide_render = True;  cube.keyframe_insert('hide_render', frame=5)\n"
        "bpy.ops.wm.save_as_mainfile(filepath=sys.argv[sys.argv.index('--') + 1])\n",
        encoding="utf-8",
    )
    subprocess.run(
        [str(blender), "-b", "--factory-startup", "--python-exit-code", "1", "--python", str(script), "--", str(blend_file)],
        check=True,
        capture_output=True,
        text=True,
    )

    rb = continuity.readback_blend(blend_file)
    assert rb["f0"] == 1 and rb["f1"] == 10
    assert "solid_prop" in rb["pinned"]
    assert rb["pops"].get("solid_prop") == [5]
    assert continuity.check_camera_pinned(rb["pinned"])["ok"] is False
    assert continuity.check_popping(rb["pops"])["ok"] is False


def test_continuity_cli_on_frame_dirs(tmp_path: Path) -> None:
    ours_dir = tmp_path / "ours"
    ref_dir = tmp_path / "ref"
    ours_dir.mkdir()
    ref_dir.mkdir()
    for i, (o, r) in enumerate(zip(_smooth_sequence(10), _smooth_sequence(10))):
        Image.fromarray(o).save(ours_dir / f"{i:04d}.png")
        Image.fromarray(r).save(ref_dir / f"{i:04d}.png")
    res = subprocess.run(
        [sys.executable, "-m", "mechharness.vision", "continuity", str(ours_dir), str(ref_dir)],
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(res.stdout)
    assert payload["ok"] is True
