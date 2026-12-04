"""Tests for mechharness.vision.rectify."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

from mechharness.vision import rectify


def _make_grid_with_dots(
    window: tuple[float, float, float, float] = (0.0, 100.0, 0.0, 100.0),
    scale: float = 4.0,
    dots_uv: list[tuple[float, float]] = ((20.0, 20.0), (80.0, 20.0), (80.0, 80.0), (20.0, 80.0), (50.0, 50.0)),
) -> Image.Image:
    u0, u1, v0, v1 = window
    w, h = int(round((u1 - u0) * scale)), int(round((v1 - v0) * scale))
    img = Image.new("RGB", (w, h), (20, 20, 20))
    d = ImageDraw.Draw(img)
    for u, v in dots_uv:
        cx, cy = (u - u0) * scale, (v1 - v) * scale
        d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=(255, 255, 255))
    return img


def _dot_centroid(arr: np.ndarray, guess_x: float, guess_y: float, radius: int = 15) -> tuple[float, float]:
    h, w = arr.shape[:2]
    x0, x1 = max(0, int(guess_x) - radius), min(w, int(guess_x) + radius + 1)
    y0, y1 = max(0, int(guess_y) - radius), min(h, int(guess_y) + radius + 1)
    patch = arr[y0:y1, x0:x1].mean(axis=2)
    mask = patch > 120.0
    yy, xx = np.nonzero(mask)
    weights = patch[mask]
    return float(x0 + np.average(xx, weights=weights)), float(y0 + np.average(yy, weights=weights))


def test_rectify_recovers_known_homography_under_half_pixel_error() -> None:
    window = (0.0, 100.0, 0.0, 100.0)
    scale = 4.0
    dots_uv = [(20.0, 20.0), (80.0, 20.0), (80.0, 80.0), (20.0, 80.0), (50.0, 50.0)]
    plane_img = _make_grid_with_dots(window, scale, dots_uv)

    # Known perspective warp: photo (x, y) -> plane_img (i, j)
    # Build H_true mapping plane (u, v) -> photo (x, y)
    plane_corners = np.array([[0.0, 0.0], [100.0, 0.0], [100.0, 100.0], [0.0, 100.0]])
    photo_corners = np.array([[70.0, 390.0], [430.0, 360.0], [390.0, 80.0], [110.0, 110.0]])
    pairs_true = np.hstack([photo_corners, plane_corners])
    H_true = rectify.fit_transform(pairs_true)

    # Warp plane_img into a simulated hand-held photo (500x460)
    # For PIL.PERSPECTIVE on plane_img -> photo, we need photo_px -> plane_img_px
    plane_to_img = np.array([[scale, 0.0, -window[0] * scale], [0.0, -scale, window[3] * scale], [0.0, 0.0, 1.0]])
    M_photo_to_plane_img = plane_to_img @ np.linalg.inv(H_true)
    M_photo_to_plane_img /= M_photo_to_plane_img[2, 2]
    warped_photo = plane_img.transform(
        (500, 460),
        Image.Transform.PERSPECTIVE,
        tuple(M_photo_to_plane_img.reshape(-1)[:8]),
        Image.Resampling.BICUBIC,
    )

    # Now rectify back using the 4 corner pairs (homography)
    recovered, info = rectify.rectify(
        warped_photo,
        pairs_true,
        window=window,
        px_per_unit=scale,
        grid=False,
    )
    assert info["mode"] == "homography"
    assert info["unit"] == "%"  # default unit is percentage
    assert info["max_error_px"] < 1e-4

    # Measure all 5 recovered dot centroids (including the un-used interior center dot!)
    rec_arr = np.asarray(recovered, dtype=np.float64)
    errs = []
    for u, v in dots_uv:
        expected_x = (u - window[0]) * scale
        expected_y = (window[3] - v) * scale
        cx, cy = _dot_centroid(rec_arr, expected_x, expected_y)
        errs.append(float(np.hypot(cx - expected_x, cy - expected_y)))
    assert max(errs) < 0.5


def test_rectify_similarity_affine_and_unit_defaults() -> None:
    # 2 pairs -> similarity
    p2 = [[100.0, 200.0, 0.0, 0.0], [200.0, 200.0, 50.0, 0.0]]
    H2 = rectify.fit_transform(p2)
    assert float(rectify.reprojection_errors(H2, p2).max()) < 1e-9

    # 3 pairs -> affine
    p3 = [[100.0, 200.0, 0.0, 0.0], [200.0, 205.0, 50.0, 0.0], [95.0, 100.0, 0.0, 50.0]]
    H3 = rectify.fit_transform(p3)
    assert float(rectify.reprojection_errors(H3, p3).max()) < 1e-9

    # Default percentage vs explicit real_mm
    photo = Image.new("RGB", (300, 300), (40, 40, 40))
    _, info_pct = rectify.rectify(photo, p3, window=(0, 100, 0, 100), px_per_unit=2.0)
    assert info_pct["unit"] == "%"
    _, info_mm = rectify.rectify(photo, p3, window=(0, 100, 0, 100), px_per_unit=2.0, real_mm=50.0)
    assert info_mm["unit"] == "mm"
    assert info_mm["window"] == [0.0, 50.0, 0.0, 50.0]


def test_rectify_negative_controls_bad_pairs_and_corrupted_landmark() -> None:
    """Negative controls: <2 pairs raises ValueError; a 25 px corrupted 5th pair increases reprojection error."""
    with pytest.raises(ValueError, match="At least 2"):
        rectify.fit_transform([[10, 20, 0, 0]])

    clean_pairs = [
        [50.0, 250.0, 0.0, 0.0],
        [250.0, 250.0, 100.0, 0.0],
        [250.0, 50.0, 100.0, 100.0],
        [50.0, 50.0, 0.0, 100.0],
        [150.0, 150.0, 50.0, 50.0],
    ]
    H_clean = rectify.fit_transform(clean_pairs)
    bad_pairs = [list(p) for p in clean_pairs]
    bad_pairs[4][0] += 25.0  # corrupt interior point by 25 px
    H_bad = rectify.fit_transform(bad_pairs)
    assert float(rectify.reprojection_errors(H_clean, clean_pairs).max()) < 1e-6
    assert float(rectify.reprojection_errors(H_bad, bad_pairs).max()) > 5.0


def test_rectify_cli(tmp_path: Path) -> None:
    photo = tmp_path / "p.png"
    Image.new("RGB", (200, 200), (50, 60, 70)).save(photo)
    spec = tmp_path / "spec.json"
    spec.write_text(
        json.dumps(
            {
                "pairs": [[20, 180, 0, 0], [180, 180, 100, 0], [180, 20, 100, 100], [20, 20, 0, 100]],
                "window": [0, 100, 0, 100],
            }
        ),
        encoding="utf-8",
    )
    out = tmp_path / "rect.jpg"
    res = subprocess.run(
        [sys.executable, "-m", "mechharness.vision", "rectify", str(photo), str(spec), str(out), "--scale", "2"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert out.is_file()
    assert "(%)" in res.stdout
