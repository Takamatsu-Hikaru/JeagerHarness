"""Tests for mechharness.vision.film.frames."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from mechharness.vision.film import frames


def _make_synthetic_video(path: Path, n_frames: int = 10, size: tuple[int, int] = (96, 64)) -> Path:
    cv2 = pytest.importorskip("cv2")
    w, h = size
    fourcc = cv2.VideoWriter_fourcc(*"MJPG")
    writer = cv2.VideoWriter(str(path), fourcc, 15.0, (w, h))
    assert writer.isOpened(), "OpenCV MJPG VideoWriter failed to open"
    try:
        for idx in range(n_frames):
            val = 20 + idx * 22
            frame = np.full((h, w, 3), val, dtype=np.uint8)
            writer.write(frame)
    finally:
        writer.release()
    return path


def test_extract_frames_cv2_fallback_and_index_accuracy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    vid = _make_synthetic_video(tmp_path / "clip.avi", n_frames=10)
    # Simulate missing ffmpeg so the cv2 fallback path is exercised
    monkeypatch.delenv("FFMPEG", raising=False)
    monkeypatch.setattr(frames.shutil, "which", lambda _cmd: None)

    out_dir = tmp_path / "extracted"
    paths = frames.extract_frames(vid, [0, 3, 7, 9], out_dir)
    assert [p.name for p in paths] == ["0000.jpg", "0003.jpg", "0007.jpg", "0009.jpg"]
    for idx, p in zip((0, 3, 7, 9), paths):
        assert p.is_file()
        mean_val = float(np.asarray(Image.open(p).convert("L")).mean())
        expected = 20 + idx * 22
        assert abs(mean_val - expected) < 4.0


def test_extract_frames_negative_controls_missing_video_and_oob_frame(tmp_path: Path) -> None:
    """Negative controls: missing video raises FileNotFoundError; out-of-range frame raises IndexError."""
    with pytest.raises(FileNotFoundError):
        frames.extract_frames(tmp_path / "missing.avi", [0], tmp_path / "out")

    vid = _make_synthetic_video(tmp_path / "short.avi", n_frames=5)
    with pytest.raises(IndexError):
        frames.extract_frames(vid, [0, 20], tmp_path / "out_oob", prefer_cv2=True)

    with pytest.raises(ValueError, match=">= 0"):
        frames.parse_frames([-1, 2])


def test_extract_frames_cli(tmp_path: Path) -> None:
    vid = _make_synthetic_video(tmp_path / "cli.avi", n_frames=6)
    out_dir = tmp_path / "cli_out"
    res = subprocess.run(
        [sys.executable, "-m", "mechharness.vision", "frames", str(vid), str(out_dir), "--frames", "1,4", "--cv2"],
        check=True,
        capture_output=True,
        text=True,
    )
    assert (out_dir / "0001.jpg").is_file()
    assert (out_dir / "0004.jpg").is_file()
    assert "FRAMES extracted 2" in res.stdout
