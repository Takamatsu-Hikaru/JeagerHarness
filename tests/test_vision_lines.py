"""Tests for mechharness.vision.lines."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from mechharness.vision import lines


def _synthetic_photo(path: Path, size: tuple[int, int] = (200, 140)) -> Path:
    w, h = size
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    arr[:, :] = (45, 55, 65)
    arr[30:110, 40:160] = (180, 140, 80)
    Image.fromarray(arr).save(path)
    return path


def test_load_legacy_lineart_format_maps_colour_to_paint(tmp_path: Path) -> None:
    src = tmp_path / "legacy_lineart.json"
    src.write_text(
        json.dumps(
            {
                "photo": "synthetic.png",
                "crop": [10, 10, 180, 130],
                "lines": [
                    {"id": "outline", "kind": "silhouette", "pts": [[20, 30], [160, 30], [160, 110]], "closed": False},
                    {"id": "stripe", "kind": "colour", "pts": [[30, 70], [150, 70]], "closed": False},
                    {"id": "screw", "kind": "hole", "circle": [90, 60, 8]},
                ],
            }
        ),
        encoding="utf-8",
    )
    doc = lines.load(src)
    assert doc["photo"] == "synthetic.png"
    assert doc["crop"] == [10, 10, 180, 130]
    by_id = {ln["id"]: ln for ln in doc["lines"]}
    assert by_id["outline"]["kind"] == "silhouette"
    assert by_id["stripe"]["kind"] == "paint"
    assert by_id["screw"]["kind"] == "hole"
    assert by_id["screw"]["circle"] == [90.0, 60.0, 8.0]
    assert by_id["screw"]["closed"] is True


def test_load_legacy_sr_lines_json_format(tmp_path: Path) -> None:
    src = tmp_path / "LINES.json"
    src.write_text(
        json.dumps(
            {
                "shot": "s01",
                "frames": {
                    "120": {
                        "anchors": {"corner": [40, 50]},
                        "lines": {
                            "body.sil": {"kind": "silhouette", "pts": [[10, 20], [80, 20]]},
                            "panel.fold": {"kind": "fold", "pts": [[15, 40], [90, 42]]},
                            "door.seam": {"kind": "seam", "pts": [[50, 20], [50, 100]]},
                            "lip.step": {"kind": "step", "pts": [[20, 80], [90, 80]]},
                            "band.paint": {"kind": "paint", "pts": [[10, 60], [95, 60]]},
                        },
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    doc = lines.load(src, frame=120)
    assert doc["frame"] == 120
    assert doc["anchors"]["corner"] == [40.0, 50.0]
    kinds = {ln["id"]: ln["kind"] for ln in doc["lines"]}
    assert kinds == {
        "body.sil": "silhouette",
        "panel.fold": "crease",
        "door.seam": "part",
        "lip.step": "step_up",
        "band.paint": "paint",
    }


def test_unknown_kind_raises_value_error(tmp_path: Path) -> None:
    """Negative control: an unknown line kind must be rejected."""
    bad = tmp_path / "bad.json"
    bad.write_text(
        json.dumps(
            {
                "photo": "x.png",
                "lines": [{"id": "bad_line", "kind": "mystery_edge", "pts": [[0, 0], [10, 10]]}],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Unknown line kind"):
        lines.load(bad)


def test_draw_produces_left_overlay_right_white_and_legend(tmp_path: Path) -> None:
    photo = _synthetic_photo(tmp_path / "photo.png", (200, 140))
    doc = {
        "photo": str(photo),
        "lines": [
            {"id": "sil", "kind": "silhouette", "pts": [[40, 30], [160, 30], [160, 110], [40, 110]], "closed": True},
            {"id": "cut", "kind": "groove", "pts": [[50, 70], [150, 70]], "closed": False},
            {"id": "h1", "kind": "hole", "circle": [100, 55, 10], "closed": True},
        ],
    }
    out = lines.draw(doc, photo, tmp_path / "sheet.jpg")
    assert out.exists()
    sheet = np.asarray(Image.open(out).convert("RGB"))
    # Width is 2 * 200 + 8 gap = 408; height is 140 + 34 legend = 174
    assert sheet.shape[1] == 408
    assert sheet.shape[0] == 174
    # Right side background corner should be white (drawn on white)
    right_bg = sheet[5:15, 215:225].mean()
    left_bg = sheet[5:15, 5:15].mean()
    assert right_bg > 240
    assert left_bg < 80
    # Right side must contain drawn dark/colored pixels (not blank white)
    assert sheet[:140, 208:].min() < 150


def test_cli_dispatcher_runs_lines_draw(tmp_path: Path) -> None:
    photo = _synthetic_photo(tmp_path / "p.png")
    lj = tmp_path / "l.json"
    lines.save(
        {"photo": str(photo), "lines": [{"id": "p1", "kind": "part", "pts": [[20, 20], [100, 100]], "closed": False}]},
        lj,
    )
    out = tmp_path / "out.jpg"
    res = subprocess.run(
        [sys.executable, "-m", "mechharness.vision", "lines", "draw", str(lj), str(photo), str(out)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert out.exists()
    assert "LINES draw" in res.stdout
