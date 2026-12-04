import json

import pytest
from PIL import Image

from mechharness.geometry_review import COLORS, GeometryReviewError, geometry_review


def _mask(tmp_path, name, bounds=None, size=(80, 64)):
    file = tmp_path / (name + ".png")
    image = Image.new("L", size)
    if bounds is not None:
        image.paste(255, bounds)
    image.save(file)
    return str(file)


def _part(reference, candidate, **tolerances):
    return {"id": "forearm", "reference_mask_path": reference, "candidate_mask_path": candidate,
            "tolerances": tolerances}


def test_same_camera_pass_and_wrong_width_witness(tmp_path):
    reference = _mask(tmp_path, "reference", (20, 16, 50, 48))
    narrow = _mask(tmp_path, "narrow", (20, 16, 41, 48))
    wider = _mask(tmp_path, "wide", (20, 16, 54, 48))
    spec = {"views": [
        {"id": "front", "parts": [_part(reference, narrow, min_iou=.6,
                                         max_width_error_px=2, max_boundary_error_px=3)],
         "calibration": {"projection": "orthographic", "mm_per_px": .25, "evidence": "fixed CAD projection"}},
        {"id": "side", "parts": [_part(reference, reference, min_iou=.97, max_boundary_error_px=1)],
         "grid": {"step_px": 8}},
        {"id": "top", "parts": [_part(reference, wider, max_width_error_px=0)]},
    ]}
    report = geometry_review(spec, tmp_path / "review")
    assert report["status"] == "fail"
    assert [v["status"] for v in report["views"]] == ["fail", "pass", "fail"]
    front = report["views"][0]["parts"][0]
    assert front["checks"]["min_iou"]["status"] == "pass"
    assert front["checks"]["max_width_error_px"]["status"] == "fail"
    assert front["metrics"]["width_delta_px"] == -9
    assert front["metrics"]["width_delta_mm"] == -2.25
    assert front["metrics"]["missing_px"] == 9 * 32
    miss = front["metrics"]["directed_boundary"]["reference_to_candidate"]
    assert miss["max_px"] == 9
    assert miss["witness"]["delta_px"] == [-9, 0]
    with Image.open(front["overlay_path"]) as overlay:
        assert overlay.getpixel((47, 30)) == COLORS["missing"]
    with Image.open(report["views"][2]["parts"][0]["overlay_path"]) as overlay:
        assert overlay.getpixel((53, 30)) == COLORS["excess"]
    assert json.loads((tmp_path / "review" / "geometry-review.json").read_text("utf-8"))["status"] == "fail"


def test_recorded_g1_proportion_flags_short_arm_at_common_bumper(tmp_path):
    spec = {"views": [{"id": "front", "landmarks": [
        {"id": "chest-left", "reference": [301, 0], "candidate": [334, 0]},
        {"id": "chest-right", "reference": [622, 0], "candidate": [666, 0]},
        {"id": "bumper", "reference": [0, 485], "candidate": [0, 496]},
        {"id": "arm-end", "reference": [0, 556], "candidate": [0, 509]},
    ], "proportions": [{"id": "reach", "numerator": ["bumper", "arm-end"], "numerator_axis": "y",
                         "denominator": ["chest-left", "chest-right"], "denominator_axis": "x", "tolerance": .05}]}]}
    report = geometry_review(spec, tmp_path)
    assert report["status"] == "fail"
    view = report["views"][0]
    assert view["calibration"]["status"] == "unknown"
    assert view["proportions"][0]["reference"] == pytest.approx(71 / 321)
    assert view["proportions"][0]["candidate"] == pytest.approx(13 / 332)
    assert view["proportions"][0]["delta"] == pytest.approx(-.1820271741)


def test_missing_part_is_failure_and_untoleranced_review_is_diagnostic(tmp_path):
    reference = _mask(tmp_path, "reference", (20, 16, 50, 48))
    empty = _mask(tmp_path, "empty")
    report = geometry_review({"views": [{"id": "front", "parts": [_part(reference, empty)]}]}, tmp_path / "empty-review")
    part = report["views"][0]["parts"][0]
    assert part["status"] == "fail"
    assert part["metrics"]["directed_boundary"] is None
    assert part["checks"]["candidate_present"]["status"] == "fail"
    report = geometry_review({"views": [{"id": "front", "parts": [_part(reference, reference)]}]}, tmp_path / "diag-review")
    assert report["status"] == "diagnostic"


def test_external_contour_check_keeps_separate_internal_coverage(tmp_path):
    reference = _mask(tmp_path, "reference", (15, 13, 60, 54))
    candidate = tmp_path / "candidate.png"
    with Image.open(reference) as image:
        image.paste(0, (31, 31, 39, 38))
        image.save(candidate)
    part = {**_part(reference, str(candidate), max_boundary_error_px=1), "boundary_scope": "external"}
    spec = {"views": [{"id": "front", "parts": [part]}]}
    result = geometry_review(spec, tmp_path / "outline")["views"][0]["parts"][0]
    assert result["status"] == "pass"
    assert result["metrics"]["missing_px"] == 56
    assert result["metrics"]["silhouette_iou"] < 1
    part["boundary_scope"] = "all"
    assert geometry_review(spec, tmp_path / "all")["status"] == "fail"


def test_reject_mismatched_image_frame_and_metric_grid_without_scale(tmp_path):
    reference = _mask(tmp_path, "reference", (20, 16, 50, 48))
    mismatch = _mask(tmp_path, "mismatch", (20, 16, 50, 48), size=(82, 64))
    view = {"id": "front", "parts": [_part(reference, mismatch)]}
    with pytest.raises(GeometryReviewError, match="same dimensions"):
        geometry_review({"views": [view]}, tmp_path / "invalid")
    view["parts"] = [_part(reference, reference)]
    view["grid"] = {"step_mm": 1}
    with pytest.raises(GeometryReviewError, match="calibrated"):
        geometry_review({"views": [view]}, tmp_path / "invalid")
    assert not (tmp_path / "invalid" / "geometry-review.json").exists()
