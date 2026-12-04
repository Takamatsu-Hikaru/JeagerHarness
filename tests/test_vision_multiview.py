"""Tests for mechharness.vision.multiview."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from mechharness.vision import multiview
from mechharness.vision.multiview import PinholeCamera


def _two_synthetic_cameras() -> tuple[PinholeCamera, PinholeCamera]:
    cam_a = PinholeCamera.from_look_at(
        position=(-3.0, -5.0, 2.0),
        target=(0.0, 0.0, 0.5),
        focal_px=900.0,
        size=(1280, 720),
        name="cam_a",
    )
    cam_b = PinholeCamera.from_look_at(
        position=(4.0, -4.5, 2.5),
        target=(0.0, 0.0, 0.5),
        focal_px=950.0,
        size=(1280, 720),
        name="cam_b",
    )
    return cam_a, cam_b


def test_pinhole_project_unproject_roundtrip() -> None:
    cam_a, _ = _two_synthetic_cameras()
    pts = np.array([[0.3, -0.4, 0.8], [-1.1, 0.7, 1.2], [0.0, 0.0, 0.0]])
    uv, depths = cam_a.project(pts)
    assert np.all(depths > 0)
    recovered = cam_a.unproject(uv, depths)
    assert float(np.max(np.linalg.norm(recovered - pts, axis=1))) < 1e-9


def test_triangulate_known_3d_points_error_below_1e_6() -> None:
    cam_a, cam_b = _two_synthetic_cameras()
    truth = np.array([0.45, -0.35, 1.15])
    uv_a, _ = cam_a.project(truth)
    uv_b, _ = cam_b.project(truth)

    res = multiview.triangulate([(cam_a, uv_a), (cam_b, uv_b)])
    err_3d = float(np.linalg.norm(np.asarray(res["point"]) - truth))
    assert err_3d < 1e-6
    assert res["max_error_px"] < 1e-6


def test_triangulate_negative_control_wrong_camera_increases_reprojection_error() -> None:
    """Negative control: passing a mis-calibrated / shifted camera produces a large reprojection error."""
    cam_a, cam_b = _two_synthetic_cameras()
    cam_c = PinholeCamera.from_look_at(
        position=(0.5, -6.0, 3.5),
        target=(0.0, 0.0, 0.5),
        focal_px=920.0,
        size=(1280, 720),
        name="cam_c",
    )
    truth = np.array([0.45, -0.35, 1.15])
    uv_a, _ = cam_a.project(truth)
    uv_b, _ = cam_b.project(truth)
    uv_c, _ = cam_c.project(truth)

    good = multiview.triangulate([(cam_a, uv_a), (cam_b, uv_b), (cam_c, uv_c)])
    # Corrupt cam_b's translation noticeably
    wrong_cam_b = PinholeCamera(K=cam_b.K, R=cam_b.R, t=cam_b.t + np.array([0.4, -0.3, 0.2]), size=cam_b.size)
    bad = multiview.triangulate([(cam_a, uv_a), (wrong_cam_b, uv_b), (cam_c, uv_c)])

    assert good["max_error_px"] < 1e-6
    assert bad["max_error_px"] > 10.0
    assert bad["mean_error_px"] > good["mean_error_px"] + 10.0


def test_sfm_rejects_missing_or_insufficient_images(tmp_path: Path) -> None:
    try:
        import pycolmap  # noqa: F401
    except Exception:
        pytest.skip("pycolmap not installed")
    with pytest.raises(FileNotFoundError):
        multiview.sfm(tmp_path / "does_not_exist", tmp_path / "out")
    empty = tmp_path / "empty_imgs"
    empty.mkdir()
    with pytest.raises(ValueError, match="at least 2 images"):
        multiview.sfm(empty, tmp_path / "out")


def test_multiview_cli_triangulate(tmp_path: Path) -> None:
    cam_a, cam_b = _two_synthetic_cameras()
    truth = np.array([0.2, 0.3, 0.9])
    uv_a, _ = cam_a.project(truth)
    uv_b, _ = cam_b.project(truth)

    cams_json = tmp_path / "cams.json"
    cams_json.write_text(
        json.dumps({"cameras": {"a": cam_a.to_dict(), "b": cam_b.to_dict()}}),
        encoding="utf-8",
    )
    obs_json = tmp_path / "obs.json"
    obs_json.write_text(
        json.dumps({"p0": [["a", uv_a.tolist()], ["b", uv_b.tolist()]]}),
        encoding="utf-8",
    )
    out_json = tmp_path / "tri.json"
    subprocess.run(
        [sys.executable, "-m", "mechharness.vision", "multiview", "triangulate", str(cams_json), str(obs_json), str(out_json)],
        check=True,
        capture_output=True,
        text=True,
    )
    data = json.loads(out_json.read_text(encoding="utf-8"))
    assert float(np.linalg.norm(np.asarray(data["p0"]["point"]) - truth)) < 1e-6
