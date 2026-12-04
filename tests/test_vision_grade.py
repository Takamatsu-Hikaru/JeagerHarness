"""Tests for mechharness.vision.film.grade."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from mechharness.vision.film import grade


def _synthetic_gradient_pair(size: tuple[int, int] = (200, 120)) -> tuple[np.ndarray, np.ndarray]:
    """Create a dark/cool 'ours' gradient and a brighter/warmer 'ref' target."""
    w, h = size
    x = np.linspace(0.0, 1.0, w)[None, :]
    y = np.linspace(0.0, 1.0, h)[:, None]
    base = 0.65 * x + 0.35 * y

    ours = np.stack(
        [
            np.clip(20.0 + 110.0 * base, 0, 255),
            np.clip(25.0 + 125.0 * base, 0, 255),
            np.clip(40.0 + 150.0 * base, 0, 255),
        ],
        axis=2,
    ).astype(np.uint8)
    ref = np.stack(
        [
            np.clip(45.0 + 195.0 * (base**0.85), 0, 255),
            np.clip(35.0 + 175.0 * (base**0.95), 0, 255),
            np.clip(18.0 + 120.0 * (base**1.15), 0, 255),
        ],
        axis=2,
    ).astype(np.uint8)
    return ours, ref


def test_fit_grade_reduces_quantile_error_and_is_monotone(tmp_path: Path) -> None:
    ours, ref = _synthetic_gradient_pair()
    grade_json = tmp_path / "grade.json"
    fit_sheet = tmp_path / "grade_fit.jpg"

    doc = grade.fit_grade(
        [ours],
        [ref],
        strength=1.0,
        mask_subtitles=False,
        out_json=grade_json,
        out_sheet=fit_sheet,
    )
    assert grade_json.is_file()
    assert fit_sheet.is_file()
    assert doc["quantile_error_before"] > 20.0
    assert doc["quantile_error_after"] < doc["quantile_error_before"] * 0.25

    # Monotonicity holds for every channel's 256-entry LUT
    luts = grade.luts_from_grade(doc)
    for lut in luts:
        assert lut.shape == (256,)
        assert np.all(np.diff(lut.astype(np.int32)) >= 0)


def test_grade_negative_controls_non_monotone_points_and_bad_args(tmp_path: Path) -> None:
    """Negative controls: non-monotone control points are clamped monotone; bad strength/empty inputs raise."""
    lut = grade.lut_from_points([40, 100, 160, 220], [50, 180, 90, 240])
    assert np.all(np.diff(lut.astype(np.int32)) >= 0)

    ours, ref = _synthetic_gradient_pair()
    with pytest.raises(ValueError, match="strength"):
        grade.fit_grade([ours], [ref], strength=1.5)
    with pytest.raises(ValueError, match="non-empty"):
        grade.fit_grade([], [])
    with pytest.raises(ValueError, match="Mismatched"):
        grade.fit_grade([ours, ours], [ref])


def test_grade_apply_review_and_cli(tmp_path: Path) -> None:
    ours, ref = _synthetic_gradient_pair()
    ours_p = tmp_path / "ours.png"
    ref_p = tmp_path / "ref.png"
    Image.fromarray(ours).save(ours_p)
    Image.fromarray(ref).save(ref_p)

    grade_json = tmp_path / "g.json"
    graded_p = tmp_path / "graded.png"
    review_jpg = tmp_path / "review.jpg"

    subprocess.run(
        [sys.executable, "-m", "mechharness.vision", "grade", "fit", str(ours_p), str(ref_p), str(grade_json), "--strength", "0.9", "--no-mask"],
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        [sys.executable, "-m", "mechharness.vision", "grade", "apply", str(grade_json), str(ours_p), str(graded_p)],
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        [sys.executable, "-m", "mechharness.vision", "grade", "review", str(review_jpg), f"{ref_p},{graded_p}", "--no-mask"],
        check=True,
        capture_output=True,
        text=True,
    )
    assert graded_p.is_file()
    assert review_jpg.is_file()
    # Graded image median brightness should be much closer to ref than ungraded
    err_orig = float(np.abs(np.median(ours, axis=(0, 1)) - np.median(ref, axis=(0, 1))).mean())
    graded_arr = np.asarray(Image.open(graded_p).convert("RGB"))
    err_graded = float(np.abs(np.median(graded_arr, axis=(0, 1)) - np.median(ref, axis=(0, 1))).mean())
    assert err_graded < err_orig * 0.35
