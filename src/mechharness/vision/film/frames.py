"""Extract numbered frames from a video using ffmpeg (env ``FFMPEG`` or PATH) with OpenCV fallback.

CLI::

    python -m mechharness.vision frames <video> <out_dir> --frames 0,5,10
    python -m mechharness.vision frames <video> <out_dir> --f0 100 --f1 120 --step 5
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import tempfile
from collections.abc import Sequence
from pathlib import Path


def find_ffmpeg(explicit: str | Path | None = None) -> str | None:
    """Resolve ffmpeg executable: explicit -> env ``FFMPEG`` -> ``PATH``."""
    if explicit is not None:
        p = Path(explicit)
        return str(p) if p.is_file() else shutil.which(str(explicit))
    env_bin = os.environ.get("FFMPEG")
    if env_bin:
        p = Path(env_bin)
        if p.is_file():
            return str(p)
        found = shutil.which(env_bin)
        if found:
            return found
    return shutil.which("ffmpeg")


def parse_frames(spec: str | Sequence[int]) -> list[int]:
    """Parse frame indices from an int sequence or comma/range string (e.g. ``'0,5-8,12'``)."""
    if not isinstance(spec, str):
        out = sorted({int(x) for x in spec})
    else:
        nums: set[int] = set()
        for token in spec.split(","):
            tok = token.strip()
            if not tok:
                continue
            if "-" in tok:
                parts = tok.split("-", 1)
                a, b = int(parts[0].strip()), int(parts[1].strip())
                if b < a:
                    raise ValueError(f"Invalid frame range {tok!r}: end < start")
                nums.update(range(a, b + 1))
            else:
                nums.add(int(tok))
        out = sorted(nums)
    if not out:
        raise ValueError("Frame list is empty")
    if out[0] < 0:
        raise ValueError(f"Frame indices must be >= 0, got {out[0]}")
    return out


def _extract_cv2(video: Path, frames: list[int], out_dir: Path, jpeg_quality: int = 95) -> list[Path]:
    import cv2

    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise RuntimeError(f"OpenCV failed to open video: {video}")
    want = set(frames)
    written: list[Path] = []
    pos = 0
    try:
        while pos <= frames[-1]:
            ok, img = cap.read()
            if not ok or img is None:
                raise IndexError(f"Video {video} ended at frame {pos}, before requested frame {frames[-1]}")
            if pos in want:
                dst = out_dir / f"{pos:04d}.jpg"
                if not cv2.imwrite(str(dst), img, [cv2.IMWRITE_JPEG_QUALITY, int(jpeg_quality)]):
                    raise OSError(f"Failed to write frame {dst}")
                written.append(dst)
            pos += 1
    finally:
        cap.release()
    return written


def _extract_ffmpeg(ffmpeg_bin: str, video: Path, frames: list[int], out_dir: Path, quality: int = 2) -> list[Path]:
    runs: list[list[int]] = []
    for f in frames:
        if runs and f == runs[-1][1] + 1:
            runs[-1][1] = f
        else:
            runs.append([f, f])
    expr = "+".join(f"between(n\\,{a}\\,{b})" for a, b in runs)

    with tempfile.TemporaryDirectory(dir=out_dir, prefix=".frames_") as tmp:
        tmp_dir = Path(tmp)
        flt = tmp_dir / "filter.txt"
        flt.write_text(f"select='{expr}'", encoding="utf-8")
        cmd = [
            ffmpeg_bin,
            "-v",
            "error",
            "-y",
            "-i",
            str(video),
            "-filter_script:v",
            str(flt),
            "-vsync",
            "0",
            "-q:v",
            str(int(quality)),
            str(tmp_dir / "x_%06d.jpg"),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"ffmpeg failed (rc={res.returncode}): {res.stderr[-800:]}")
        got = sorted(p for p in tmp_dir.iterdir() if p.name.startswith("x_"))
        if len(got) != len(frames):
            raise IndexError(
                f"ffmpeg returned {len(got)} frames, expected {len(frames)} (requested frame beyond clip end?)"
            )
        written: list[Path] = []
        for f, src in zip(frames, got):
            dst = out_dir / f"{f:04d}.jpg"
            os.replace(src, dst)
            written.append(dst)
        return written


def extract_frames(
    video: str | Path,
    frames: str | Sequence[int],
    out_dir: str | Path,
    *,
    quality: int = 2,
    force: bool = False,
    ffmpeg: str | Path | None = None,
    prefer_cv2: bool = False,
) -> list[Path]:
    """Extract 0-based ``frames`` from ``video`` to ``out_dir/NNNN.jpg``.

    Uses ``ffmpeg`` (from ``ffmpeg`` arg, ``FFMPEG`` env var, or PATH) and falls back to OpenCV
    when ``ffmpeg`` is unavailable.
    """
    vid = Path(video)
    if not vid.is_file():
        raise FileNotFoundError(f"Video file not found: {vid}")
    wanted = parse_frames(frames)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    todo = wanted if force else [f for f in wanted if not (out / f"{f:04d}.jpg").is_file()]
    if todo:
        ff = None if prefer_cv2 else find_ffmpeg(ffmpeg)
        if ff:
            _extract_ffmpeg(ff, vid, todo, out, quality=quality)
        else:
            _extract_cv2(vid, todo, out)

    return [out / f"{f:04d}.jpg" for f in wanted]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mechharness.vision frames", description="Extract video frames by index")
    parser.add_argument("video")
    parser.add_argument("out_dir")
    parser.add_argument("--frames", default=None, help="Comma/range list of 0-based frames, e.g. '0,10,20-25'")
    parser.add_argument("--f0", type=int, default=None)
    parser.add_argument("--f1", type=int, default=None)
    parser.add_argument("--step", type=int, default=1)
    parser.add_argument("--quality", type=int, default=2)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--cv2", action="store_true", help="Force OpenCV fallback instead of ffmpeg")
    args = parser.parse_args(argv)

    if args.frames is not None:
        wanted: str | list[int] = args.frames
    elif args.f0 is not None and args.f1 is not None:
        if args.f1 < args.f0 or args.step < 1:
            parser.error("Invalid --f0/--f1/--step range")
        wanted = list(range(args.f0, args.f1 + 1, args.step))
    else:
        parser.error("Provide --frames or both --f0 and --f1")

    paths = extract_frames(
        args.video,
        wanted,
        args.out_dir,
        quality=args.quality,
        force=args.force,
        prefer_cv2=args.cv2,
    )
    print(f"FRAMES extracted {len(paths)} -> {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
