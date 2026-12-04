"""Tests for mechharness.vision.glance."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

from mechharness.vision import glance


def _render_arc_image(
    bend_sign: float,
    amplitude: float = 16.0,
    size: tuple[int, int] = (260, 200),
) -> tuple[np.ndarray, list[list[float]]]:
    """Synthesise an image with a single clean curved boundary (bend_sign=+1 or -1)."""
    w, h = size
    xs = np.linspace(40.0, 220.0, 37)
    t = np.linspace(0.0, np.pi, len(xs))
    ys = 100.0 + bend_sign * amplitude * np.sin(t)
    pts = [[float(x), float(y)] for x, y in zip(xs, ys)]

    img = Image.new("RGB", (w, h), (35, 35, 40))
    d = ImageDraw.Draw(img)
    # Fill region below the arc with bright tone so the arc is a strong edge
    poly = [(float(x), float(y)) for x, y in zip(xs, ys)] + [(220.0, float(h)), (40.0, float(h))]
    d.polygon(poly, fill=(225, 215, 195))
    arr = ndimage.gaussian_filter(np.asarray(img, dtype=np.float64), (1.0, 1.0, 0.0))
    return arr, pts


def _synthetic_mass_scene(shift_x: int = 0, size: tuple[int, int] = (240, 180)) -> np.ndarray:
    w, h = size
    arr = np.full((h, w, 3), 30, dtype=np.uint8)
    x0 = max(0, 50 + shift_x)
    x1 = min(w, 150 + shift_x)
    arr[35:145, x0:x1] = (225, 220, 210)
    # Add an internal dark panel for richer tone masses
    px0 = max(0, 75 + shift_x)
    px1 = min(w, 125 + shift_x)
    arr[60:110, px0:px1] = (70, 75, 80)
    return arr


def test_named_line_check_detects_same_vs_opposite_bend_and_no_pass_fail() -> None:
    """Positive + negative control: render A bends the same way, render B bends opposite and must report opposite."""
    _, ref_arc_pts = _render_arc_image(bend_sign=-1.0, amplitude=16.0)  # outward-bulging (upward) arc
    render_a, _ = _render_arc_image(bend_sign=-1.0, amplitude=16.0)  # same bend
    render_b, _ = _render_arc_image(bend_sign=+1.0, amplitude=16.0)  # opposite bend!

    ref_doc = {
        "photo": "",
        "lines": [{"id": "nose_brow", "kind": "silhouette", "pts": ref_arc_pts, "closed": False}],
    }

    res_a = glance.check_named_lines(ref_doc, render_a)
    res_b = glance.check_named_lines(ref_doc, render_b)

    # Glance must never return pass/fail verdicts
    for res in (res_a, res_b):
        text = json.dumps(res).lower()
        assert "pass" not in text
        assert "fail" not in text

    fa = res_a["findings"][0]
    fb = res_b["findings"][0]

    assert fa["id"] == "nose_brow"
    assert fa["found"] is True
    assert fa["offset_px"] < 2.0
    assert fa["bend_direction"] == "same"

    assert fb["id"] == "nose_brow"
    assert fb["found"] is True
    assert fb["bend_direction"] == "opposite"
    assert fb["note"] == "opposite_bend"
    assert fb["sag_ref_px"] * fb["sag_render_px"] < 0


def test_squint_mass_diff_clearly_larger_when_shifted_15_percent() -> None:
    """Positive + negative control: 15% horizontal shift produces much larger squint diff than aligned."""
    ref = _synthetic_mass_scene(shift_x=0, size=(240, 180))
    aligned = _synthetic_mass_scene(shift_x=0, size=(240, 180))
    shifted_15pct = _synthetic_mass_scene(shift_x=int(round(240 * 0.15)), size=(240, 180))

    res_aligned = glance.squint_compare(ref, aligned, cell=16)
    res_shifted = glance.squint_compare(ref, shifted_15pct, cell=16)

    assert res_aligned["mean_abs_diff"] < 0.01
    assert res_aligned["correlation"] > 0.99
    assert res_shifted["mean_abs_diff"] > res_aligned["mean_abs_diff"] + 0.12
    assert res_shifted["correlation"] < 0.85
    assert len(res_shifted["findings"]) > 0
    assert "location_px" in res_shifted["findings"][0]


def test_lineart_compare_aligned_vs_shifted(tmp_path: Path) -> None:
    ref = _synthetic_mass_scene(shift_x=0)
    shifted = _synthetic_mass_scene(shift_x=24)

    res_same = glance.lineart_compare(ref, ref, tol_px=3.0)
    out_img = tmp_path / "lineart.jpg"
    res_shift = glance.lineart_compare(ref, shifted, tol_px=3.0, out=out_img)

    assert out_img.is_file()
    assert res_same["f1"] > 0.99
    assert res_shift["f1"] < 0.75
    assert len(res_shift["findings"]) > 0


def test_glance_cli_squint(tmp_path: Path) -> None:
    p1 = tmp_path / "ref.png"
    p2 = tmp_path / "ren.png"
    Image.fromarray(_synthetic_mass_scene(0)).save(p1)
    Image.fromarray(_synthetic_mass_scene(36)).save(p2)
    res = subprocess.run(
        [sys.executable, "-m", "mechharness.vision", "glance", "squint", str(p1), str(p2), "--cell", "16"],
        capture_output=True,
        text=True,
        check=True,
    )
    payload = json.loads(res.stdout)
    assert payload["mean_abs_diff"] > 0.1
    assert "pass" not in res.stdout.lower()
