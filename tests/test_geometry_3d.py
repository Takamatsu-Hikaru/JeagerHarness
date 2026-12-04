import json

import numpy as np
import pytest
from build123d import Box, Cylinder, export_step, export_stl
from trimesh import Trimesh, proximity
from trimesh.creation import box

from mechharness.geometry_3d import _NearestTriangles, geometry_review_3d


def _spec(reference, candidate, *, transform=None, tolerances=None):
    entry = {"id": "sample", "reference": {"path": str(reference)}, "candidate": {"path": str(candidate)}}
    if transform is not None:
        entry["candidate"]["transform"] = transform
    if tolerances is not None:
        entry["tolerances"] = tolerances
    return {"parts": [entry], "samples": 192}


def test_step_mesh_surface_and_cross_section_in_fixed_world_frame(tmp_path):
    ref, same, narrow = (tmp_path / name for name in ("same.step", "same.stl", "narrow.stl"))
    assert export_step(Box(12, 5, 8), ref)
    assert export_stl(Box(12, 5, 8).translate((20, 0, 0)), same)
    assert export_stl(Box(10, 5, 8).translate((-1, 0, 0)), narrow)
    transform = np.eye(4)
    transform[0, 3] = -20
    tolerances = {"max_directed_p95_mm": .05, "max_sampled_distance_mm": .1,
                  "max_normal_p95_deg": 1, "require_closed": True}
    spec = _spec(ref, same, transform=transform.tolist(), tolerances=tolerances)
    spec["parts"][0]["sections"] = [
        {"id": "mid-height", "origin_mm": [0, 0, .3], "normal": [0, 0, 1], "max_bound_delta_mm": .05}
    ]
    supported = geometry_review_3d(spec, tmp_path / "positive")
    assert supported["status"] == "pass"
    good = supported["parts"][0]
    assert good["reference"]["native"] == {"valid_brep": True, "solid_count": 1, "tessellation_mm": .03}
    assert good["metrics"]["max_sampled_distance_mm"] < 1e-8
    assert good["sections"][0]["reference"]["contour_length_mm"] == pytest.approx(34)
    assert json.loads((tmp_path / "positive/geometry-review-3d.json").read_text())["status"] == "pass"

    spec["parts"][0]["candidate"] = {"path": str(narrow)}
    unsupported = geometry_review_3d(spec, tmp_path / "negative")
    result = unsupported["parts"][0]
    assert unsupported["status"] == "fail"
    assert result["metrics"]["max_sampled_distance_mm"] == pytest.approx(2)
    assert result["metrics"]["bounds_delta_mm"] == [[0, 0, 0], [-2, 0, 0]]
    assert result["checks"]["section.mid-height.max_bound_delta_mm"]["status"] == "fail"
    witness = result["directions"]["reference_to_candidate"]["worst_sample"]
    assert witness["source_mm"][0] == pytest.approx(6)
    assert witness["target_mm"][0] == pytest.approx(4)


def test_omitted_winding_and_missing_material_cannot_pass(tmp_path):
    ref, inverted, open_mesh = (tmp_path / f"{name}.ply" for name in ("ref", "inverted", "open"))
    mesh = box((4, 8, 12))
    mesh.export(ref)
    mesh.invert()
    mesh.export(inverted)
    mesh.update_faces(np.arange(len(mesh.faces) - 1))
    mesh.export(open_mesh)
    thresholds = {"max_directed_p95_mm": .01, "max_normal_p95_deg": 10, "require_closed": True}
    result = geometry_review_3d(_spec(ref, inverted, tolerances=thresholds), tmp_path / "inside-out")
    checks = result["parts"][0]["checks"]
    assert checks["max_directed_p95_mm"]["status"] == "pass"
    assert checks["max_normal_p95_deg"] == {"value": 180, "limit": 10, "status": "fail"}
    assert checks["candidate.closed_oriented_mesh"]["status"] == "fail"

    result = geometry_review_3d(_spec(ref, open_mesh, tolerances=thresholds), tmp_path / "missing-face")
    assert result["status"] == "fail"
    assert result["parts"][0]["candidate"]["boundary_edge_count"] == 3


def test_unchecked_or_unaligned_geometry_needs_evidence(tmp_path):
    ref = tmp_path / "native.step"
    assert export_step(Box(10, 10, 3), ref)
    spec = _spec(ref, ref)
    assert geometry_review_3d(spec, tmp_path / "no-targets")["status"] == "not_checked"
    spec["parts"][0]["sections"] = [
        {"id": "misses-both", "origin_mm": [0, 0, 5], "normal": [0, 0, 1], "max_bound_delta_mm": .1}
    ]
    assert geometry_review_3d(spec, tmp_path / "no-cross-section")["status"] == "not_checked"
    transform = np.eye(4)
    transform[1, 1] = 1.1
    spec["parts"][0]["candidate"]["transform"] = transform.tolist()
    with pytest.raises(ValueError, match="preserve length"):
        geometry_review_3d(spec, tmp_path / "invalid-placement")


def test_nearest_surface_search_agrees_with_all_triangles_for_long_thin_faces():
    mesh = Trimesh(vertices=[[0, 0, 0], [100, 0, 0], [100, .1, 0], [50, .5, .1], [50, .4, .1], [49, .5, .1]],
                   faces=[[0, 1, 2], [3, 4, 5]], process=False)
    points = np.array([[50, .01, .01], [80, .01, .07], [30, .02, .07], [50, .5, .1], [101, 10, -1]])
    _, exhaustive, _ = proximity.closest_point_naive(mesh, points)
    result = _NearestTriangles(mesh).compare(points, np.tile([0, 0, 1], (len(points), 1)))
    assert exhaustive[0] == pytest.approx(.01)
    assert result["mean_mm"] == pytest.approx(exhaustive.mean())
    assert result["max_sampled_mm"] == pytest.approx(exhaustive.max())


def test_section_contour_locates_shifted_hole_with_unchanged_outer_bounds(tmp_path):
    ref, moved = tmp_path / "ref.step", tmp_path / "moved.step"
    base = Box(10, 10, 5)
    hole = Cylinder(1.5, 7)
    assert export_step(base - hole, ref)
    assert export_step(base - hole.translate((1, 0, 0)), moved)
    spec = _spec(ref, moved)
    spec["parts"][0]["sections"] = [
        {"id": "pin-bore", "origin_mm": [0, 0, 0], "normal": [0, 0, 1],
         "max_bound_delta_mm": .05, "max_sampled_contour_distance_mm": .05}
    ]
    result = geometry_review_3d(spec, tmp_path / "shifted-hole")
    assert result["status"] == "fail"
    checks = result["parts"][0]["checks"]
    assert checks["section.pin-bore.max_bound_delta_mm"]["status"] == "pass"
    worst = checks["section.pin-bore.max_sampled_contour_distance_mm"]
    assert worst["status"] == "fail"
    assert worst["value"] == pytest.approx(1, abs=.005)


def test_signed_depth_sections_measure_span_and_named_datum(tmp_path):
    candidate = tmp_path / "surface.ply"
    datum = tmp_path / "brow.ply"
    box((10, 4, 4)).export(candidate)
    box((10, 6, 4)).export(datum)
    spec = {"parts": [{
        "id": "head", "candidate": {"path": str(candidate)}, "regions": {"brow": {"path": str(datum)}},
        "sections": [{"id": "axial", "origin_mm": [0, 0, .2], "normal": [0, 0, 1], "depth": {
            "direction": [0, -2, 0], "datum": {"region": "brow"},
            "probes": [
                {"id": "recess", "span_mm": [[-2, 0, .2], [2, 0, .2]], "samples": 3, "target": {"max": -.8}},
                {"id": "too_shallow", "location_mm": [1, 0, .2], "target": {"max": -1.5}},
                {"id": "diagnostic", "location_mm": [1, 0, .2]},
                {"id": "no_surface", "location_mm": [30, 0, .2], "target": {"min": 0}},
            ],
        }}],
    }]}
    report = geometry_review_3d(spec, tmp_path / "depth")
    assert report["status"] == "fail"
    result = json.loads((tmp_path / "depth/geometry-review-3d.json").read_text())
    section = result["parts"][0]["sections"][0]
    assert section["candidate"]["segments_uv_mm"]
    assert section["depth"]["candidate_regions"]["brow"]["segments_uv_mm"]
    assert section["depth"]["direction"] == [0, -1, 0]
    checks = result["parts"][0]["checks"]
    assert checks["section.axial.depth.recess"]["status"] == "pass"
    assert checks["section.axial.depth.too_shallow"]["status"] == "fail"
    assert checks["section.axial.depth.diagnostic"]["status"] == "not_checked"
    probes = section["depth"]["probes"]
    assert [p["value_mm"] for p in probes[0]["samples"]] == pytest.approx([-1, -1, -1])
    assert probes[2]["samples"][0]["value_mm"] == pytest.approx(-1)
    assert probes[3]["status"] == "not_checked"
    assert probes[3]["samples"][0]["value_mm"] is None


def test_signed_depth_interpolates_two_point_datum_and_computes_reference_target(tmp_path):
    reference, candidate = tmp_path / "reference.ply", tmp_path / "surface.ply"
    box((10, 5, 4)).export(reference)
    box((10, 4, 4)).export(candidate)
    spec = _spec(reference, candidate)
    spec["parts"][0]["sections"] = [
        {"id": "axial", "origin_mm": [0, 0, .2], "normal": [0, 0, 1], "depth": {
            "direction": [0, -1, 0], "datum": {"points_mm": [[-2, -1, .2], [2, -2, .2]]},
            "probes": [
                {"id": "match", "location_mm": [0, 9, .2], "target": {"reference": {"tolerance_mm": .6}}},
                {"id": "both_bounds", "location_mm": [0, 9, .2], "target": {"min": .4, "max": .6}},
                {"id": "mismatch", "location_mm": [0, 9, .2], "target": {"reference": {}}},
            ],
        }},
    ]
    result = geometry_review_3d(spec, tmp_path / "depth")
    probes = result["parts"][0]["sections"][0]["depth"]["probes"]
    assert [p["status"] for p in probes] == ["pass", "pass", "fail"]
    witness = probes[0]["samples"][0]
    assert witness["datum_mm"] == pytest.approx([0, -1.5, .2])
    assert witness["surface_mm"] == pytest.approx([0, -2, .2])
    assert witness["value_mm"] == pytest.approx(.5)
    assert witness["reference_mm"] == pytest.approx(1)
    assert witness["delta_mm"] == pytest.approx(-.5)
