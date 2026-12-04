"""Tests for mechharness.vision.gridcrop."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from mechharness.vision import gridcrop


def _synthetic_blocks(size: tuple[int, int] = (300, 220)) -> np.ndarray:
    w, h = size
    arr = np.full((h, w, 3), 30, dtype=np.uint8)
    arr[60:160, 80:220] = (220, 200, 60)
    return arr


def test_gridcrop_outputs_stacked_crop_and_edge_panel(tmp_path: Path) -> None:
    photo = tmp_path / "blocks.png"
    Image.fromarray(_synthetic_blocks()).save(photo)
    out = tmp_path / "grid.jpg"
    gridcrop.gridcrop(photo, (40, 40, 240, 180), out, zoom=1.5, minor_step=20, major_step=100)
    assert out.is_file()
    sheet = np.asarray(Image.open(out).convert("RGB"))
    # Crop is 200x140 -> zoomed 300x210 -> stacked 300 x (210*2 + 6) = 300x426
    assert sheet.shape == (426, 300, 3)
    # Separator bar at y=210..215 is dark
    assert sheet[210:216].mean() < 15.0
    # Lower edge panel should be mostly white background with dark edge strokes around the rectangle
    edge_panel = sheet[216:, :]
    assert edge_panel.mean() > 180.0
    assert edge_panel.min() < 80


def test_gridcrop_negative_controls_invalid_crop_and_flat_image(tmp_path: Path) -> None:
    """Negative controls: inverted/out-of-bounds crop fails; flat image has no gradient edges."""
    flat = np.full((120, 160, 3), 120, dtype=np.uint8)
    edge_img = np.asarray(gridcrop.gradient_edge_image(flat))
    assert edge_img.min() == 255

    with pytest.raises(ValueError, match="Invalid crop"):
        gridcrop.gridcrop(flat, (100, 20, 50, 80), tmp_path / "bad1.jpg")
    with pytest.raises(ValueError, match="exceeds image size"):
        gridcrop.gridcrop(flat, (0, 0, 200, 120), tmp_path / "bad2.jpg")


def test_gridcrop_cli(tmp_path: Path) -> None:
    photo = tmp_path / "p.png"
    Image.fromarray(_synthetic_blocks()).save(photo)
    out = tmp_path / "out.jpg"
    res = subprocess.run(
        [sys.executable, "-m", "mechharness.vision", "gridcrop", str(photo), "20", "20", "220", "180", str(out), "--zoom", "1.0"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert out.is_file()
    assert "GRIDCROP" in res.stdout
