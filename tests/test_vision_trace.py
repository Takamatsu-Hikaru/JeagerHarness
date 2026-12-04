"""Tests for mechharness.vision.trace."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

from mechharness.vision import lines, trace


def _synthetic_blurred_arc(
    size: tuple[int, int] = (240, 200),
    center: tuple[float, float] = (120.0, 150.0),
    radius: float = 80.0,
    blur_sigma: float = 1.6,
) -> np.ndarray:
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    dist = np.hypot(xx - center[0], yy - center[1])
    img = np.where(dist <= radius, 220.0, 30.0)
    blurred = ndimage.gaussian_filter(img, blur_sigma)
    return np.repeat(blurred[..., None], 3, axis=2)


def test_snap_pulls_3px_offset_polyline_within_1px_of_blurred_arc() -> None:
    center = (120.0, 150.0)
    radius = 80.0
    rgb = _synthetic_blurred_arc(center=center, radius=radius, blur_sigma=1.6)
    angles = np.linspace(np.deg2rad(-145), np.deg2rad(-35), 9)
    # Rough points intentionally shifted 3 px outward from the true arc
    rough = np.column_stack(
        [center[0] + (radius + 3.0) * np.cos(angles), center[1] + (radius + 3.0) * np.sin(angles)]
    )
    dense = trace.densify(rough, step=3.0)
    snapped = trace.snap(rgb, dense, search=5.0, smooth=1.5)
    err_before = np.abs(np.hypot(dense[:, 0] - center[0], dense[:, 1] - center[1]) - radius)
    err_after = np.abs(np.hypot(snapped[:, 0] - center[0], snapped[:, 1] - center[1]) - radius)
    assert float(np.median(err_before)) > 2.5
    assert float(np.median(err_after)) < 1.0
    assert float(np.percentile(err_after, 90)) < 1.0


def test_snap_negative_control_cannot_reach_edge_beyond_5px_radius() -> None:
    """Negative control: an edge outside the 5 px search radius must not be snapped to."""
    center = (120.0, 150.0)
    radius = 80.0
    rgb = _synthetic_blurred_arc(center=center, radius=radius, blur_sigma=1.2)
    angles = np.linspace(np.deg2rad(-145), np.deg2rad(-35), 9)
    # 12 px away from the true arc (well outside +-5 px search window)
    rough = np.column_stack(
        [center[0] + (radius + 12.0) * np.cos(angles), center[1] + (radius + 12.0) * np.sin(angles)]
    )
    dense = trace.densify(rough, step=3.0)
    snapped = trace.snap(rgb, dense, search=5.0, smooth=1.5)
    err_after = np.abs(np.hypot(snapped[:, 0] - center[0], snapped[:, 1] - center[1]) - radius)
    # Must remain far from the true edge (>= 6 px away)
    assert float(np.median(err_after)) > 6.0


def test_livewire_follows_arc_between_anchors() -> None:
    center = (120.0, 150.0)
    radius = 80.0
    rgb = _synthetic_blurred_arc(center=center, radius=radius, blur_sigma=1.0)
    angles = np.deg2rad([-140.0, -90.0, -40.0])
    anchors = np.column_stack([center[0] + radius * np.cos(angles), center[1] + radius * np.sin(angles)])
    path = trace.livewire(rgb, anchors, closed=False, margin=16)
    radial_err = np.abs(np.hypot(path[:, 0] - center[0], path[:, 1] - center[1]) - radius)
    assert float(np.median(radial_err)) < 1.5


def test_fit_clean_handles_straight_polygon_and_curved_spline() -> None:
    # Closed rectangle with slight jitter -> straight polygon fit
    corners = np.array([[40.0, 40.0], [160.0, 40.0], [160.0, 120.0], [40.0, 120.0]])
    rng = np.random.default_rng(7)
    dense = trace.densify(np.vstack([corners, corners[:1]]), step=4.0)
    noisy = dense + rng.normal(0.0, 0.4, size=dense.shape)
    cleaned = trace.fit_clean(noisy, corners, closed=True)
    # Points should lie very close to the rectangle perimeter
    d_top = np.abs(cleaned[:, 1] - 40.0)
    d_bot = np.abs(cleaned[:, 1] - 120.0)
    d_left = np.abs(cleaned[:, 0] - 40.0)
    d_right = np.abs(cleaned[:, 0] - 160.0)
    perim_err = np.minimum.reduce([d_top, d_bot, d_left, d_right])
    assert float(np.median(perim_err)) < 0.8

    # Smooth open curve with an outlier spike
    t = np.linspace(0, np.pi, 30)
    curve = np.column_stack([20.0 + 180.0 * t / np.pi, 120.0 - 40.0 * np.sin(t)])
    spiked = curve.copy()
    spiked[15, 1] += 12.0  # outlier
    smooth = trace.fit_clean(spiked, curve[::6], closed=False, tol=2.0)
    # Spline should suppress the 12 px spike significantly
    mid_idx = len(smooth) // 2
    assert abs(smooth[mid_idx, 1] - 80.0) < 4.0


def test_cli_trace_snap_and_livewire_write_unified_lines_json(tmp_path: Path) -> None:
    center = (120.0, 150.0)
    radius = 80.0
    rgb = _synthetic_blurred_arc(center=center, radius=radius, blur_sigma=1.4)
    photo = tmp_path / "arc.png"
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).save(photo)

    angles = np.linspace(np.deg2rad(-140), np.deg2rad(-40), 5)
    rough_pts = np.column_stack(
        [center[0] + (radius + 3.0) * np.cos(angles), center[1] + (radius + 3.0) * np.sin(angles)]
    ).tolist()
    rough_json = tmp_path / "rough.json"
    rough_json.write_text(
        json.dumps({"photo": str(photo), "lines": [{"id": "arc", "kind": "silhouette", "pts": rough_pts, "closed": False}]}),
        encoding="utf-8",
    )
    out_snap = tmp_path / "snapped.json"
    subprocess.run(
        [sys.executable, "-m", "mechharness.vision", "trace", "snap", str(photo), str(rough_json), str(out_snap)],
        check=True,
        capture_output=True,
        text=True,
    )
    doc_snap = lines.load(out_snap)
    assert doc_snap["lines"][0]["id"] == "arc"
    assert doc_snap["lines"][0]["kind"] == "silhouette"
    pts_snap = np.asarray(doc_snap["lines"][0]["pts"])
    assert float(np.median(np.abs(np.hypot(pts_snap[:, 0] - center[0], pts_snap[:, 1] - center[1]) - radius))) < 1.0

    # Livewire CLI
    anchor_pts = np.column_stack(
        [center[0] + radius * np.cos(angles[[0, 2, 4]]), center[1] + radius * np.sin(angles[[0, 2, 4]])]
    ).tolist()
    anchors_json = tmp_path / "anchors.json"
    anchors_json.write_text(
        json.dumps({"photo": str(photo), "lines": [{"id": "arc_lw", "kind": "part", "pts": anchor_pts, "closed": False}]}),
        encoding="utf-8",
    )
    out_lw = tmp_path / "lw.json"
    subprocess.run(
        [sys.executable, "-m", "mechharness.vision", "trace", "livewire", str(photo), str(anchors_json), str(out_lw)],
        check=True,
        capture_output=True,
        text=True,
    )
    doc_lw = lines.load(out_lw)
    assert doc_lw["lines"][0]["kind"] == "part"
    pts_lw = np.asarray(doc_lw["lines"][0]["pts"])
    assert float(np.median(np.abs(np.hypot(pts_lw[:, 0] - center[0], pts_lw[:, 1] - center[1]) - radius))) < 1.5
