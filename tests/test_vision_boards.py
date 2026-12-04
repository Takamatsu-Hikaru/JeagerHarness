"""Tests for mechharness.vision.boards."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from mechharness.vision import boards


def _solid_img(color: tuple[int, int, int], size: tuple[int, int] = (160, 100)) -> Image.Image:
    return Image.new("RGB", size, color)


def test_all_four_boards_produce_white_bordered_jpegs(tmp_path: Path) -> None:
    ref = _solid_img((40, 80, 180), (160, 100))
    ours = _solid_img((180, 90, 40), (240, 150))  # intentionally different input size

    # 1. side_by_side
    out_sbs = boards.side_by_side(ref, ours, tmp_path / "sbs.jpg", labels=("photo", "render"))
    im_sbs = np.asarray(Image.open(out_sbs))
    assert im_sbs.shape[1] == 160 * 2 + 12 * 3
    assert im_sbs[0, 0].mean() > 245  # white border

    # 2. strip
    out_strip = boards.strip([(ref, ours), (ours, ref), (ref, ref)], tmp_path / "strip.jpg", cols=2, tile_width=120)
    im_strip = np.asarray(Image.open(out_strip))
    assert im_strip.shape[0] > 300
    assert im_strip[0, 0].mean() > 245

    # 3. contact_sheet
    out_cs = boards.contact_sheet([ref, ours, ref, ours, ref], tmp_path / "cs.jpg", cols=3, cell=100)
    im_cs = np.asarray(Image.open(out_cs))
    assert im_cs.shape[1] == 3 * 100 + 4 * 12
    assert im_cs[0, 0].mean() > 245

    # 4. ruler_compare
    out_rc = boards.ruler_compare(ref, ours, 0.0, 50.0, tmp_path / "ruler.jpg")
    im_rc = np.asarray(Image.open(out_rc))
    # Height includes ruler bar (36 px taller than side_by_side)
    assert im_rc.shape[0] == im_sbs.shape[0] + 36
    # Ruler region at bottom must contain dark tick marks on white background
    ruler_band = im_rc[-40:-12, :]
    assert ruler_band.mean() > 180
    assert ruler_band.min() < 80


def test_boards_negative_controls_invalid_inputs(tmp_path: Path) -> None:
    """Negative controls: empty inputs, invalid cols, and inverted ruler range must fail."""
    img = _solid_img((100, 100, 100))
    with pytest.raises(ValueError, match="at least one"):
        boards.strip([], tmp_path / "e1.jpg")
    with pytest.raises(ValueError, match="at least one"):
        boards.contact_sheet([], tmp_path / "e2.jpg")
    with pytest.raises(ValueError, match="cols must be >= 1"):
        boards.contact_sheet([img], tmp_path / "e3.jpg", cols=0)
    with pytest.raises(ValueError, match="greater than x0_pct"):
        boards.ruler_compare(img, img, 50.0, 20.0, tmp_path / "e4.jpg")


def test_boards_cli_ruler_compare(tmp_path: Path) -> None:
    p1 = tmp_path / "r.png"
    p2 = tmp_path / "o.png"
    _solid_img((50, 90, 140)).save(p1)
    _solid_img((140, 90, 50)).save(p2)
    out = tmp_path / "rc.jpg"
    res = subprocess.run(
        [sys.executable, "-m", "mechharness.vision", "boards", "ruler_compare", str(p1), str(p2), "0", "30", str(out)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert out.is_file()
    assert "BOARDS ruler_compare" in res.stdout
