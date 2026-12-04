"""Tests for mechharness.vision.render_views (real Blender clay + black_stage renders)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import trimesh
from PIL import Image

from mechharness.vision import render_views


def _make_cube_stl(path: Path) -> Path:
    cube = trimesh.creation.box(extents=(20.0, 12.0, 10.0))
    cube.export(path)
    return path


def test_render_views_negative_controls_missing_or_bad_extension_and_black_check(tmp_path: Path) -> None:
    """Negative controls: missing model / unsupported extension fail; black image helper detects all-black."""
    black_png = tmp_path / "black.png"
    Image.new("RGB", (64, 64), (0, 0, 0)).save(black_png)
    assert render_views.is_black_image(black_png) is True

    lit_png = tmp_path / "lit.png"
    Image.new("RGB", (64, 64), (120, 120, 120)).save(lit_png)
    assert render_views.is_black_image(lit_png) is False

    with pytest.raises(FileNotFoundError):
        render_views.render_clay(tmp_path / "missing.stl", tmp_path / "out")

    bad_ext = tmp_path / "cube.txt"
    bad_ext.write_text("not a mesh", encoding="utf-8")
    with pytest.raises(ValueError, match="Unsupported model extension"):
        render_views.render_clay(bad_ext, tmp_path / "out")


def test_render_clay_four_views_real_blender(tmp_path: Path) -> None:
    if render_views.find_blender() is None:
        pytest.skip("Blender executable not installed")
    cube_stl = _make_cube_stl(tmp_path / "cube.stl")
    out_dir = tmp_path / "clay"
    res = render_views.render_clay(
        cube_stl,
        out_dir,
        views=("side", "front", "top", "three_quarter"),
        size=(256, 256),
        samples=8,
        cpu=True,
    )
    assert set(res["views"]) == {"side", "front", "top", "three_quarter"}
    for name, img_path in res["views"].items():
        p = Path(img_path)
        assert p.is_file(), f"Missing clay view {name}"
        im = Image.open(p).convert("RGB")
        assert im.size == (256, 256)
        assert not render_views.is_black_image(p), f"View {name} rendered black"
        arr = np.asarray(im)
        # Black background corner must remain black (no sky/stage)
        assert arr[0:5, 0:5].mean() < 5.0
        # Model centre must be visibly lit
        assert arr[96:160, 96:160].mean() > 30.0


def test_render_black_stage_real_blender(tmp_path: Path) -> None:
    if render_views.find_blender() is None:
        pytest.skip("Blender executable not installed")
    cube_stl = _make_cube_stl(tmp_path / "cube.stl")
    out_dir = tmp_path / "stage"
    res = render_views.render_black_stage(
        cube_stl,
        out_dir,
        views=("three_quarter",),
        size=(256, 256),
        samples=8,
        cpu=True,
    )
    p = Path(res["views"]["three_quarter"])
    assert p.is_file()
    im = Image.open(p).convert("RGB")
    assert im.size == (256, 256)
    assert not render_views.is_black_image(p)
    arr = np.asarray(im)
    assert arr[0:5, 0:5].mean() < 5.0
    assert arr[96:160, 96:160].mean() > 30.0
