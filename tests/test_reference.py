"""Contract tests for the photo-reference tool.

The fitting tests use an independent pinhole projection formula so the camera
recovered by ``reference_action`` is checked against ground truth rather than
against the implementation's own projector.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np
import pytest
from PIL import Image, ImageOps
from scipy.spatial.transform import Rotation

from mechharness.reference import ReferenceError, reference_action


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _png_signature(path: Path) -> bytes:
    return Path(path).read_bytes()[:8]


def _sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _make_image(path: Path, size=(80, 60), color=(120, 140, 160)) -> Path:
    Image.new("RGB", size, color).save(path, format="PNG")
    return path


def _register_reference(tmp_path: Path, size=(800, 600), color=(240, 240, 240)) -> dict:
    source = _make_image(tmp_path / "source.png", size=size, color=color)
    return reference_action(
        "register",
        {"image_path": str(source), "scale_note": "pixels only"},
        tmp_path / "registered",
    )


def _independent_project(world, R, t, focal, cx, cy):
    """Projection formula written independently of mechharness.reference."""
    camera = world @ R.T + t
    x = cx + focal * camera[:, 0] / camera[:, 2]
    y = cy + focal * camera[:, 1] / camera[:, 2]
    return np.column_stack([x, y])


def _box_points():
    """Eight non-coplanar box corners plus two interior points."""
    corners = np.array(
        [
            [x, y, z]
            for x in (-40.0, 40.0)
            for y in (-30.0, 30.0)
            for z in (-20.0, 20.0)
        ]
    )
    interior = np.array([[-10.0, 5.0, 0.0], [20.0, -15.0, 10.0]])
    return np.vstack([corners, interior])


# ---------------------------------------------------------------------------
# register
# ---------------------------------------------------------------------------


def test_register_normalizes_exif_orientation_and_preserves_source_bytes(tmp_path):
    source = tmp_path / "rotated.jpg"
    image = Image.new("RGB", (40, 25), (200, 30, 30))
    exif = Image.Exif()
    exif[274] = 6  # Rotate 90 CW when displayed.
    image.save(source, format="JPEG", exif=exif)
    original_bytes = source.read_bytes()

    result = reference_action("register", {"image_path": str(source)}, tmp_path / "out")

    assert result["status"] == "ok"
    assert result["source_sha256"] == _sha256(source)
    assert source.read_bytes() == original_bytes  # source image untouched

    normalized = Image.open(result["reference_png"])
    expected = ImageOps.exif_transpose(Image.open(source)).size
    assert normalized.size == expected
    assert (result["width"], result["height"]) == expected
    assert result["sha256"] == _sha256(Path(result["reference_png"]))
    assert result["scale_status"] == "unknown"

    reference = json.loads(Path(result["reference_path"]).read_text(encoding="utf-8"))
    assert reference["kind"] == "reference"
    assert reference["source_sha256"] == result["source_sha256"]
    assert reference["sha256"] == result["sha256"]
    assert Path(reference["reference_png"]).is_absolute()


def test_register_honors_supplied_scale_note(tmp_path):
    source = _make_image(tmp_path / "source.png")
    result = reference_action(
        "register",
        {"image_path": str(source), "scale_note": "1 unit = 25.4 mm"},
        tmp_path / "out",
    )
    assert result["scale_status"] == "noted"
    assert result["scale_note"] == "1 unit = 25.4 mm"


def test_register_requires_readable_image(tmp_path):
    with pytest.raises(ReferenceError):
        reference_action("register", {"image_path": str(tmp_path / "missing.png")}, tmp_path / "out")


# ---------------------------------------------------------------------------
# fit
# ---------------------------------------------------------------------------


def test_fit_recovers_nontrivial_camera_and_held_out_landmarks(tmp_path):
    registered = _register_reference(tmp_path)
    width, height = registered["width"], registered["height"]
    cx, cy = width / 2.0, height / 2.0

    world = _box_points()
    true_R = Rotation.from_euler("xyz", [15.0, 20.0, 5.0], degrees=True).as_matrix()
    true_t = np.array([5.0, -8.0, 120.0])
    true_focal = 700.0
    image = _independent_project(world, true_R, true_t, true_focal, cx, cy)

    fit_world, holdout_world = world[:8], world[8:]
    fit_image, holdout_image = image[:8], image[8:]

    result = reference_action(
        "fit",
        {
            "reference_path": registered["reference_path"],
            "world_points": fit_world.tolist(),
            "image_points": fit_image.tolist(),
            "holdout_world_points": holdout_world.tolist(),
            "holdout_image_points": holdout_image.tolist(),
        },
        tmp_path / "fit",
    )

    assert result["status"] == "ok"
    assert result["n_points"] == 8
    assert result["optimizer_success"] is True
    assert result["rms_residual_px"] < 1e-5
    assert result["holdout"]["n_points"] == 2
    assert result["holdout"]["rms_residual_px"] < 1e-5

    camera = json.loads(Path(result["camera_path"]).read_text(encoding="utf-8"))
    assert camera["kind"] == "pinhole"
    assert camera["width"] == width and camera["height"] == height
    assert camera["principal_px"] == [cx, cy]

    fit_R = np.asarray(camera["world_to_camera_R"])
    fit_t = np.asarray(camera["world_to_camera_t"])
    fit_focal = camera["focal_px"]
    assert np.allclose(fit_R, true_R, atol=1e-4)
    assert np.allclose(fit_t, true_t, atol=1e-4)
    assert fit_focal == pytest.approx(true_focal, rel=1e-4)

    # Distinct held-out landmarks are projected independently in the saved data.
    pairs = json.loads(Path(result["fit_pairs_path"]).read_text(encoding="utf-8"))
    assert np.asarray(pairs["world_points"]).shape == (8, 3)
    assert np.asarray(pairs["projected_points"]).shape == (8, 2)

    landmarks = Image.open(result["landmarks_png"])
    assert landmarks.size == (width, height)
    assert _png_signature(Path(result["landmarks_png"])) == b"\x89PNG\r\n\x1a\n"


def test_fit_supports_initial_camera_and_fixed_focal(tmp_path):
    registered = _register_reference(tmp_path)
    width, height = registered["width"], registered["height"]
    cx, cy = width / 2.0, height / 2.0

    world = _box_points()
    true_R = Rotation.from_euler("xyz", [-20.0, 10.0, 15.0], degrees=True).as_matrix()
    true_t = np.array([-10.0, 4.0, 90.0])
    true_focal = 500.0
    image = _independent_project(world, true_R, true_t, true_focal, cx, cy)

    result = reference_action(
        "fit",
        {
            "reference_path": registered["reference_path"],
            "world_points": world.tolist(),
            "image_points": image.tolist(),
            "focal_px": true_focal,
            "initial_camera": {
                "rotation_vector": Rotation.from_euler("xyz", [-15.0, 8.0, 12.0], degrees=True).as_rotvec().tolist(),
                "translation": [-5.0, 2.0, 80.0],
                "focal_px": 400.0,
            },
        },
        tmp_path / "fit",
    )

    camera = json.loads(Path(result["camera_path"]).read_text(encoding="utf-8"))
    assert camera["focal_px"] == pytest.approx(true_focal, rel=1e-4)
    assert camera["fit"]["focal_optimized"] is False
    assert camera["fit"]["fixed_focal_px"] == true_focal
    assert np.allclose(np.asarray(camera["world_to_camera_R"]), true_R, atol=1e-4)
    assert np.allclose(np.asarray(camera["world_to_camera_t"]), true_t, atol=1e-4)
    assert result["rms_residual_px"] < 1e-5


def test_fit_rejects_coplanar_landmarks(tmp_path):
    registered = _register_reference(tmp_path)
    world = np.array(
        [[-1, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0], [0, 0, 0], [2, 0, 0]]
    )
    image = np.array(
        [[100, 100], [200, 100], [200, 200], [100, 200], [150, 150], [250, 150]]
    )
    with pytest.raises(ReferenceError, match="coplanar"):
        reference_action(
            "fit",
            {
                "reference_path": registered["reference_path"],
                "world_points": world.tolist(),
                "image_points": image.tolist(),
            },
            tmp_path / "fit",
        )


def test_fit_requires_six_or_more_landmarks(tmp_path):
    registered = _register_reference(tmp_path)
    world = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1], [1, 1, 1]])
    image = np.array([[10, 10], [20, 10], [10, 20], [10, 30], [20, 20]])
    with pytest.raises(ReferenceError, match="at least 6"):
        reference_action(
            "fit",
            {
                "reference_path": registered["reference_path"],
                "world_points": world.tolist(),
                "image_points": image.tolist(),
            },
            tmp_path / "fit",
        )


# ---------------------------------------------------------------------------
# compare
# ---------------------------------------------------------------------------


def test_compare_writes_side_by_side_and_overlay_pngs(tmp_path):
    reference = _make_image(tmp_path / "reference_source.png", size=(100, 80), color=(200, 40, 40))
    render = _make_image(tmp_path / "render.png", size=(100, 80), color=(40, 40, 200))
    registered = reference_action("register", {"image_path": str(reference)}, tmp_path / "reg")

    result = reference_action(
        "compare",
        {"reference_path": registered["reference_path"], "render_path": str(render)},
        tmp_path / "cmp",
    )

    assert result["status"] == "ok"
    assert result["width"] == 100 and result["height"] == 80
    assert result["render_sha256"] == _sha256(render)
    assert Path(result["side_by_side_path"]).is_absolute()
    assert Path(result["overlay_path"]).is_absolute()

    side = Image.open(result["side_by_side_path"])
    overlay = Image.open(result["overlay_path"])
    assert side.size == (200, 80)
    assert overlay.size == (100, 80)
    assert _png_signature(Path(result["side_by_side_path"])) == b"\x89PNG\r\n\x1a\n"
    assert _png_signature(Path(result["overlay_path"])) == b"\x89PNG\r\n\x1a\n"


def test_compare_rejects_mismatched_image_dimensions(tmp_path):
    reference = _make_image(tmp_path / "reference_source.png", size=(100, 80))
    render = _make_image(tmp_path / "render.png", size=(120, 80))
    registered = reference_action("register", {"image_path": str(reference)}, tmp_path / "reg")

    with pytest.raises(ReferenceError, match="dimensions differ"):
        reference_action(
            "compare",
            {"reference_path": registered["reference_path"], "render_path": str(render)},
            tmp_path / "cmp",
        )


def test_compare_mask_iou_and_one_sided_mask_error(tmp_path):
    reference = _make_image(tmp_path / "reference_source.png", size=(100, 80))
    render = _make_image(tmp_path / "render.png", size=(100, 80))
    registered = reference_action("register", {"image_path": str(reference)}, tmp_path / "reg")

    ref_mask = tmp_path / "ref_mask.png"
    render_mask = tmp_path / "render_mask.png"
    Image.new("L", (100, 80), 0).save(ref_mask)
    Image.new("L", (100, 80), 0).save(render_mask)
    ref = np.zeros((80, 100), dtype=np.uint8)
    ren = np.zeros((80, 100), dtype=np.uint8)
    ref[:, :60] = 255
    ren[:, :45] = 255
    Image.fromarray(ref).save(ref_mask)
    Image.fromarray(ren).save(render_mask)
    expected_iou = np.count_nonzero(ref & ren) / np.count_nonzero(ref | ren)

    result = reference_action(
        "compare",
        {
            "reference_path": registered["reference_path"],
            "render_path": str(render),
            "reference_mask_path": str(ref_mask),
            "render_mask_path": str(render_mask),
        },
        tmp_path / "cmp",
    )
    assert result["mask_iou"] == pytest.approx(expected_iou)
    assert result["photometric"]["shape_accuracy"] == "silhouette_iou_only"

    with pytest.raises(ReferenceError, match="together"):
        reference_action(
            "compare",
            {
                "reference_path": registered["reference_path"],
                "render_path": str(render),
                "reference_mask_path": str(ref_mask),
            },
            tmp_path / "cmp",
        )


def test_compare_crop_preserves_full_frames_and_adds_crops(tmp_path):
    reference = _make_image(tmp_path / "reference_source.png", size=(100, 80))
    render = _make_image(tmp_path / "render.png", size=(100, 80))
    registered = reference_action("register", {"image_path": str(reference)}, tmp_path / "reg")

    result = reference_action(
        "compare",
        {
            "reference_path": registered["reference_path"],
            "render_path": str(render),
            "crop": [10, 20, 40, 30],
        },
        tmp_path / "cmp",
    )

    assert Image.open(result["side_by_side_path"]).size == (200, 80)  # full frame kept
    assert Image.open(result["crop_side_by_side_path"]).size == (80, 30)
    assert Image.open(result["crop_overlay_path"]).size == (40, 30)


def test_compare_projects_landmarks_under_saved_camera_without_refitting(tmp_path):
    registered = _register_reference(tmp_path)
    width, height = registered["width"], registered["height"]
    cx, cy = width / 2.0, height / 2.0

    world = _box_points()
    true_R = Rotation.from_euler("xyz", [25.0, -10.0, 20.0], degrees=True).as_matrix()
    true_t = np.array([0.0, 0.0, 130.0])
    true_focal = 650.0
    image = _independent_project(world, true_R, true_t, true_focal, cx, cy)

    fit = reference_action(
        "fit",
        {
            "reference_path": registered["reference_path"],
            "world_points": world[:7].tolist(),
            "image_points": image[:7].tolist(),
        },
        tmp_path / "fit",
    )

    render = _make_image(tmp_path / "render.png", size=(width, height))
    result = reference_action(
        "compare",
        {
            "reference_path": registered["reference_path"],
            "render_path": str(render),
            "camera_path": fit["camera_path"],
            "world_points": world[7:].tolist(),
            "image_points": image[7:].tolist(),
        },
        tmp_path / "cmp",
    )

    assert result["camera_path"] == fit["camera_path"]
    assert result["camera_sha256"] == _sha256(Path(fit["camera_path"]))
    assert result["landmarks"]["n_points"] == 3
    assert result["landmarks"]["rms_residual_px"] < 1e-4
    assert Path(result["compare_landmarks_png"]).is_file()
    assert Path(result["compare_landmarks_json"]).is_file()


def _write_camera(path: Path, width=800, height=600, R=None, t=None, focal=500.0, principal=(400.0, 300.0)) -> Path:
    R = np.eye(3) if R is None else np.asarray(R, dtype=float)
    t = [0.0, 0.0, 100.0] if t is None else t
    camera = {
        "kind": "pinhole",
        "schema": "mechharness.camera/v1",
        "width": int(width),
        "height": int(height),
        "focal_px": float(focal),
        "principal_px": [float(principal[0]), float(principal[1])],
        "world_to_camera_R": R.tolist(),
        "world_to_camera_t": list(t),
    }
    path.write_text(json.dumps(camera), encoding="utf-8")
    return path


def test_compare_overlay_preserves_reference_under_transparent_render(tmp_path):
    reference = tmp_path / "reference.png"
    ref = Image.new("RGBA", (2, 1))
    ref.putdata([(10, 20, 30, 255), (40, 50, 60, 255)])
    ref.save(reference, format="PNG")

    render = tmp_path / "render.png"
    ren = Image.new("RGBA", (2, 1))
    ren.putdata([(100, 150, 200, 0), (200, 180, 160, 255)])
    ren.save(render, format="PNG")

    result = reference_action(
        "compare",
        {"reference_path": str(reference), "render_path": str(render), "crop": [0, 0, 2, 1]},
        tmp_path / "cmp",
    )

    overlay = np.asarray(Image.open(result["overlay_path"]).convert("RGBA"))
    # A transparent render pixel leaves the reference pixel exactly unchanged.
    assert overlay[0, 0].tolist() == [10, 20, 30, 255]
    # An opaque render pixel contributes half of its colour.
    np.testing.assert_allclose(overlay[0, 1][:3], [120.0, 115.0, 110.0], atol=2)
    assert overlay[0, 1][3] == 255

    crop_overlay = np.asarray(Image.open(result["crop_overlay_path"]).convert("RGBA"))
    np.testing.assert_array_equal(crop_overlay, overlay)


@pytest.mark.parametrize("ref_mode,render_mode", [("L", "RGB"), ("L", "L"), ("RGB", "RGB")])
def test_compare_overlay_accepts_grayscale_and_rgb_inputs(tmp_path, ref_mode, render_mode):
    reference = tmp_path / "reference.png"
    render = tmp_path / "render.png"

    ref = Image.new(ref_mode, (2, 1))
    ref.putdata([0, 200] if ref_mode == "L" else [(0, 0, 0), (200, 200, 200)])
    ref.save(reference, format="PNG")

    ren = Image.new(render_mode, (2, 1))
    ren.putdata([10, 210] if render_mode == "L" else [(10, 20, 30), (210, 220, 230)])
    ren.save(render, format="PNG")

    result = reference_action(
        "compare",
        {"reference_path": str(reference), "render_path": str(render)},
        tmp_path / "cmp",
    )

    overlay = np.asarray(Image.open(result["overlay_path"]).convert("RGBA"))
    expected = (np.asarray(Image.open(reference).convert("RGB"), dtype=float)
                + np.asarray(Image.open(render).convert("RGB"), dtype=float)) / 2.0
    np.testing.assert_allclose(overlay[..., :3], expected, atol=2)
    assert np.all(overlay[..., 3] == 255)


def test_compare_records_current_sha_for_raw_reference_image(tmp_path):
    reference = _make_image(tmp_path / "reference.png", size=(40, 30))
    render = _make_image(tmp_path / "render.png", size=(40, 30))
    result = reference_action(
        "compare",
        {"reference_path": str(reference), "render_path": str(render)},
        tmp_path / "cmp",
    )
    assert result["reference_sha256"] == _sha256(reference)


def test_fit_and_compare_reject_tampered_registered_reference(tmp_path):
    registered = _register_reference(tmp_path)
    reference_png = Path(registered["reference_png"])

    world = _box_points()
    image = _independent_project(world, np.eye(3), np.array([0.0, 0.0, 100.0]), 500.0, 400.0, 300.0)
    render = _make_image(tmp_path / "render.png", size=(registered["width"], registered["height"]))

    # Both actions accept the untouched registered reference.
    reference_action(
        "fit",
        {"reference_path": registered["reference_path"], "world_points": world.tolist(), "image_points": image.tolist()},
        tmp_path / "fit_before",
    )
    reference_action(
        "compare",
        {"reference_path": registered["reference_path"], "render_path": str(render)},
        tmp_path / "cmp_before",
    )

    Image.new("RGB", (registered["width"], registered["height"]), (255, 0, 0)).save(reference_png)

    with pytest.raises(ReferenceError, match="sha256"):
        reference_action(
            "fit",
            {"reference_path": registered["reference_path"], "world_points": world.tolist(), "image_points": image.tolist()},
            tmp_path / "fit_after",
        )
    with pytest.raises(ReferenceError, match="sha256"):
        reference_action(
            "compare",
            {"reference_path": registered["reference_path"], "render_path": str(render)},
            tmp_path / "cmp_after",
        )


def test_fit_rejects_registered_reference_dimension_mismatch(tmp_path):
    registered = _register_reference(tmp_path)
    reference_json = Path(registered["reference_path"])
    data = json.loads(reference_json.read_text(encoding="utf-8"))
    data["width"] = data["width"] + 1
    data["height"] = data["height"] + 1
    reference_json.write_text(json.dumps(data), encoding="utf-8")

    world = _box_points()
    image = _independent_project(world, np.eye(3), np.array([0.0, 0.0, 100.0]), 500.0, 400.0, 300.0)
    with pytest.raises(ReferenceError, match="dimensions"):
        reference_action(
            "fit",
            {"reference_path": str(reference_json), "world_points": world.tolist(), "image_points": image.tolist()},
            tmp_path / "fit",
        )


def test_compare_rejects_camera_dimension_mismatch(tmp_path):
    reference = _make_image(tmp_path / "reference.png", size=(800, 600))
    render = _make_image(tmp_path / "render.png", size=(800, 600))
    camera = _write_camera(tmp_path / "camera.json", width=100, height=80)

    with pytest.raises(ReferenceError, match="camera dimensions"):
        reference_action(
            "compare",
            {
                "reference_path": str(reference),
                "render_path": str(render),
                "camera_path": str(camera),
                "world_points": [[0.0, 0.0, 0.0]],
                "image_points": [[400.0, 300.0]],
            },
            tmp_path / "cmp",
        )


def test_compare_rejects_nonfinite_camera_parameters(tmp_path):
    reference = _make_image(tmp_path / "reference.png", size=(800, 600))
    render = _make_image(tmp_path / "render.png", size=(800, 600))
    R = np.eye(3)
    R[0, 0] = np.nan
    camera = _write_camera(tmp_path / "camera.json", R=R)

    with pytest.raises(ReferenceError, match="finite"):
        reference_action(
            "compare",
            {
                "reference_path": str(reference),
                "render_path": str(render),
                "camera_path": str(camera),
                "world_points": [[0.0, 0.0, 0.0]],
                "image_points": [[400.0, 300.0]],
            },
            tmp_path / "cmp",
        )


def test_compare_rejects_landmarks_behind_camera(tmp_path):
    reference = _make_image(tmp_path / "reference.png", size=(800, 600))
    render = _make_image(tmp_path / "render.png", size=(800, 600))
    camera = _write_camera(tmp_path / "camera.json", t=[0.0, 0.0, -100.0])

    with pytest.raises(ReferenceError, match="behind"):
        reference_action(
            "compare",
            {
                "reference_path": str(reference),
                "render_path": str(render),
                "camera_path": str(camera),
                "world_points": [[0.0, 0.0, 0.0]],
                "image_points": [[400.0, 300.0]],
            },
            tmp_path / "cmp",
        )


def test_fit_surfaces_invalid_explicit_initial_camera(tmp_path):
    registered = _register_reference(tmp_path)
    world = _box_points()
    image = _independent_project(world, np.eye(3), np.array([0.0, 0.0, 100.0]), 500.0, 400.0, 300.0)

    with pytest.raises(ReferenceError, match="initial_camera"):
        reference_action(
            "fit",
            {
                "reference_path": registered["reference_path"],
                "world_points": world.tolist(),
                "image_points": image.tolist(),
                "initial_camera": {"rotation_vector": [1.0, 2.0], "translation": [0.0, 0.0, 100.0]},
            },
            tmp_path / "fit",
        )

