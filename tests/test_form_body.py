"""Tests for mechharness.form.body, combine, and export."""

from __future__ import annotations

from pathlib import Path

import manifold3d as md
import numpy as np
import pytest
import trimesh

from mechharness.form.body import SectionBody, closed_mesh
from mechharness.form.combine import intersect, seam, subtract, union
from mechharness.form.export import save_parts
from mechharness.vision import lines as vision_lines
from mechharness.vision import render_views


def _rect_ring(x: float, half_y: float, z0: float, z1: float) -> list[list[float]]:
    return [
        [x, -half_y, z0],
        [x, half_y, z0],
        [x, half_y, z1],
        [x, -half_y, z1],
    ]


def test_section_body_produces_closed_manifold_with_positive_volume() -> None:
    # Tapered prism from x=0..20, y in [-5..5], z in [0..4]
    body = SectionBody(
        "tapered_prism",
        np.linspace(0.0, 1.0, 9),
        lambda u: _rect_ring(20.0 * u, 5.0 - 1.5 * u, 0.0, 4.0),
        material="grey",
    )
    solid = body.to_manifold()
    assert solid.status() == md.Error.NoError
    assert not solid.is_empty()
    assert solid.volume() > 0.0
    # Exact analytical volume: length 20 * height 4 * average width (10 + 7)/2 = 680
    assert solid.volume() == pytest.approx(680.0, rel=1e-3)

    mesh = body.to_mesh()
    assert isinstance(mesh, trimesh.Trimesh)
    assert mesh.is_watertight
    assert len(mesh.faces) > 0


def test_section_body_mismatched_point_count_raises() -> None:
    def bad_section(u: float) -> list[list[float]]:
        if u > 0.5:
            return [[u * 10.0, -2.0, 0.0], [u * 10.0, 2.0, 0.0], [u * 10.0, 0.0, 3.0]]
        return _rect_ring(u * 10.0, 2.0, 0.0, 3.0)

    body = SectionBody("mismatch", np.linspace(0.0, 1.0, 5), bad_section)
    with pytest.raises(ValueError, match="point count mismatch"):
        body.to_manifold()


def test_closed_mesh_rejects_open_mesh_with_reason() -> None:
    # Open box missing its top face (only 10 triangles instead of 12)
    verts = np.array(
        [
            [0, 0, 0],
            [1, 0, 0],
            [1, 1, 0],
            [0, 1, 0],
            [0, 0, 1],
            [1, 0, 1],
            [1, 1, 1],
            [0, 1, 1],
        ],
        dtype=float,
    )
    faces = np.array(
        [
            [0, 2, 1],
            [0, 3, 2],
            [0, 1, 5],
            [0, 5, 4],
            [1, 2, 6],
            [1, 6, 5],
            [2, 3, 7],
            [2, 7, 6],
            [3, 0, 4],
            [3, 4, 7],
        ],
        dtype=int,
    )
    with pytest.raises(ValueError, match="open boundary|Non-closed|NotManifold"):
        closed_mesh(verts, faces)


def test_combine_booleans_and_seam_unified_line_format() -> None:
    base = md.Manifold.cube([20.0, 12.0, 6.0], center=True)
    hump = md.Manifold.cube([12.0, 6.0, 8.0], center=True).translate([0.0, 0.0, 4.0])

    u = union(base, hump)
    d = subtract(base, hump)
    i = intersect(base, hump)
    assert u.status() == md.Error.NoError
    assert d.status() == md.Error.NoError
    assert i.status() == md.Error.NoError
    assert u.volume() == pytest.approx(base.volume() + hump.volume() - i.volume(), rel=1e-3)
    assert d.volume() == pytest.approx(base.volume() - i.volume(), rel=1e-3)

    seam_doc = seam(base, hump, tol=0.5, view="side")
    assert len(seam_doc["lines"]) >= 1
    for ln in seam_doc["lines"]:
        assert ln["kind"] == "intersection"
        assert len(ln["pts"]) >= 2
        assert len(ln["pts_3d"]) == len(ln["pts"])
    # Must validate cleanly under mechharness.vision.lines
    norm = vision_lines.normalize(seam_doc)
    assert len(norm["lines"]) == len(seam_doc["lines"])


def test_save_parts_writes_stl_scene_and_blender_views(tmp_path: Path) -> None:
    if render_views.find_blender() is None:
        pytest.skip("Blender not installed")

    parts = {
        "base": md.Manifold.cube([40.0, 20.0, 12.0], center=True),
        "cap": md.Manifold.cube([24.0, 12.0, 12.0], center=True).translate([0.0, 0.0, 8.0]),
    }
    res = save_parts(parts, tmp_path / "pkg", size=(256, 256), samples=8, render=True, export_scene=True)

    assert Path(res["stls"]["base"]).is_file()
    assert Path(res["stls"]["cap"]).is_file()
    assert Path(res["combined_stl"]).is_file()
    assert Path(res["scene"]["scene_json"]).is_file()
    assert Path(res["scene"]["animation_json"]).is_file()
    for view in ("side", "front", "top", "three_quarter"):
        p = Path(res["views"][view])
        assert p.is_file()
        assert not render_views.is_black_image(p), f"View {view} rendered black"
