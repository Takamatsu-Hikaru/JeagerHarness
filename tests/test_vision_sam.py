"""Tests for mechharness.vision.sam."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from mechharness.vision import lines, sam


def _synthetic_disc_photo(path: Path, size: tuple[int, int] = (256, 256)) -> Path:
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w]
    arr = np.full((h, w, 3), 25, dtype=np.uint8)
    disc = (xx - 128) ** 2 + (yy - 128) ** 2 <= 55**2
    arr[disc] = (230, 180, 40)
    Image.fromarray(arr).save(path)
    return path


def test_sam_missing_models_returns_not_checked_without_raising(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Negative control: missing model directory returns not_checked instead of throwing."""
    empty_models = tmp_path / "no_models"
    empty_models.mkdir()
    monkeypatch.setenv("MECHHARNESS_VISION_MODELS", str(empty_models))
    photo = _synthetic_disc_photo(tmp_path / "disc.png")
    res = sam.segment_regions(photo, {"disc": {"pos": [[128, 128]], "neg": [[20, 20]]}})
    assert res["status"] == "not_checked"
    assert "reason" in res and res["reason"]


def test_mask_to_contours_and_smooth_contour_on_synthetic_circle() -> None:
    yy, xx = np.mgrid[0:200, 0:200]
    mask = (xx - 100) ** 2 + (yy - 100) ** 2 <= 45**2
    contours = sam.mask_to_contours(mask)
    assert len(contours) == 1
    smooth = sam.smooth_contour(contours[0], closed=True)
    radii = np.hypot(smooth[:, 0] - 100.0, smooth[:, 1] - 100.0)
    assert float(np.abs(radii - 45.0).mean()) < 1.5


def test_sam_real_inference_on_synthetic_disc(tmp_path: Path) -> None:
    ok, reason = sam.check_available()
    if not ok:
        pytest.skip(f"MobileSAM models or onnxruntime not installed: {reason}")
    photo = _synthetic_disc_photo(tmp_path / "disc.png")
    out_dir = tmp_path / "masks"
    out_lines = tmp_path / "sam_lines.json"
    res = sam.segment_regions(
        photo,
        {"disc": {"pos": [[128, 128]], "neg": [[20, 20], [235, 235]], "kind": "silhouette"}},
        out_dir=out_dir,
        out_lines=out_lines,
    )
    assert res["status"] == "ok"
    info = res["regions"]["disc"]
    # True disc area is pi * 55^2 ~= 9503 px
    assert 6000 < info["pixels"] < 13000
    assert (out_dir / "disc.png").is_file()
    assert (out_dir / "overlay.jpg").is_file()
    doc = lines.load(out_lines)
    assert len(doc["lines"]) == 1
    pts = np.asarray(doc["lines"][0]["pts"])
    radii = np.hypot(pts[:, 0] - 128.0, pts[:, 1] - 128.0)
    assert float(np.median(np.abs(radii - 55.0))) < 4.0


def test_sam_cli_not_checked_exits_cleanly(tmp_path: Path) -> None:
    photo = _synthetic_disc_photo(tmp_path / "disc.png")
    prompts = tmp_path / "prompts.json"
    prompts.write_text(json.dumps({"regions": {"disc": {"pos": [[128, 128]]}}}), encoding="utf-8")
    empty_dir = tmp_path / "empty_models"
    empty_dir.mkdir()
    res = subprocess.run(
        [sys.executable, "-m", "mechharness.vision", "sam", str(photo), str(prompts), "--model-dir", str(empty_dir)],
        capture_output=True,
        text=True,
        check=True,
    )
    payload = json.loads(res.stdout)
    assert payload["status"] == "not_checked"
