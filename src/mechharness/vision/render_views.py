"""Host-side Blender launcher for clay orthographic/perspective views and black-stage hero renders.

CLI::

    python -m mechharness.vision render_views clay <model> <out_dir> [--views side,front,top,three_quarter] [--size 512,512] [--perspective]
    python -m mechharness.vision render_views beauty <model> <out_dir> [--views three_quarter,side,front,top] [--size 512,512]
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from PIL import Image, ImageStat

SUPPORTED_EXTENSIONS = {".stl", ".obj", ".glb", ".gltf", ".blend"}
DEFAULT_BLENDER_PATHS = (
    r"C:\Program Files\Blender Foundation\Blender 4.5\blender.exe",
    r"C:\Program Files\Blender Foundation\Blender 4.4\blender.exe",
    r"C:\Program Files\Blender Foundation\Blender 4.3\blender.exe",
    r"C:\Program Files\Blender Foundation\Blender 4.2\blender.exe",
)
BLENDER_SCRIPTS_DIR = Path(__file__).resolve().parent / "blender"


def find_blender(explicit: str | Path | None = None) -> Path | None:
    """Locate a Blender executable from explicit path, environment, standard install dirs, or PATH."""
    candidates: list[str | Path] = []
    if explicit is not None:
        candidates.append(explicit)
    for env_key in ("BLENDER_EXE", "BLENDER"):
        val = os.environ.get(env_key)
        if val:
            candidates.append(val)
    candidates.extend(DEFAULT_BLENDER_PATHS)
    which = shutil.which("blender")
    if which:
        candidates.append(which)
    for c in candidates:
        p = Path(c)
        if p.is_file():
            return p
    return None


def is_black_image(path: str | Path, threshold: int = 8) -> bool:
    """Return True if an image is missing or effectively all-black (max luminance < threshold)."""
    p = Path(path)
    if not p.is_file():
        return True
    stat = ImageStat.Stat(Image.open(p).convert("L"))
    return int(stat.extrema[0][1]) < int(threshold)


def _validate_model(model: str | Path) -> Path:
    p = Path(model).resolve()
    if not p.is_file():
        raise FileNotFoundError(f"Model file not found: {p}")
    if p.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported model extension {p.suffix!r}; expected one of {sorted(SUPPORTED_EXTENSIONS)}")
    return p


def _run_blender_job(
    script_name: str,
    marker: str,
    job: dict[str, Any],
    *,
    blender: str | Path | None = None,
    timeout: int = 300,
) -> None:
    exe = find_blender(blender)
    if exe is None:
        raise FileNotFoundError("Blender executable not found (set BLENDER_EXE or install Blender 4.5)")
    script = BLENDER_SCRIPTS_DIR / script_name
    if not script.is_file():
        raise FileNotFoundError(f"Blender worker script missing: {script}")
    out_dir = Path(job["out_dir"]).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out_dir) as tmp:
        job_file = Path(tmp) / "job.json"
        job_file.write_text(json.dumps(job, indent=2), encoding="utf-8")
        cmd = [
            str(exe),
            "-b",
            "--factory-startup",
            "--python-exit-code",
            "1",
            "--python",
            str(script),
            "--",
            str(job_file),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if res.returncode != 0 or marker not in res.stdout:
            raise RuntimeError(
                f"Blender render ({script_name}) failed (rc={res.returncode}):\n"
                f"STDOUT: {res.stdout[-1200:]}\nSTDERR: {res.stderr[-1200:]}"
            )


def render_clay(
    model: str | Path,
    out_dir: str | Path,
    *,
    views: Sequence[str] = ("side", "front", "top", "three_quarter"),
    size: tuple[int, int] = (512, 512),
    perspective: bool = False,
    lens: float = 65.0,
    samples: int = 16,
    cpu: bool = True,
    blender: str | Path | None = None,
    timeout: int = 300,
) -> dict[str, Any]:
    """Render clay views (default orthographic side/front/top/three_quarter) via Blender."""
    model_p = _validate_model(model)
    out_p = Path(out_dir).resolve()
    job = {
        "model": str(model_p),
        "out_dir": str(out_p),
        "views": list(views),
        "size": [int(size[0]), int(size[1])],
        "perspective": bool(perspective),
        "lens": float(lens),
        "samples": int(samples),
        "cpu": bool(cpu),
    }
    _run_blender_job("clay_views.py", "CLAY_VIEWS_OK", job, blender=blender, timeout=timeout)
    return json.loads((out_p / "clay_views.json").read_text(encoding="utf-8"))


def render_black_stage(
    model: str | Path,
    out_dir: str | Path,
    *,
    views: Sequence[str] = ("three_quarter", "side", "front", "top"),
    size: tuple[int, int] = (512, 512),
    lens: float = 85.0,
    samples: int = 24,
    cpu: bool = True,
    blender: str | Path | None = None,
    timeout: int = 300,
) -> dict[str, Any]:
    """Render black-background, lights-only hero views (no sky, no stage) via Blender."""
    model_p = _validate_model(model)
    out_p = Path(out_dir).resolve()
    job = {
        "model": str(model_p),
        "out_dir": str(out_p),
        "views": list(views),
        "size": [int(size[0]), int(size[1])],
        "lens": float(lens),
        "samples": int(samples),
        "cpu": bool(cpu),
    }
    _run_blender_job("black_stage.py", "BLACK_STAGE_OK", job, blender=blender, timeout=timeout)
    data = json.loads((out_p / "black_stage.json").read_text(encoding="utf-8"))
    # Retry on CPU if GPU returned any black frame
    if not cpu:
        black = [v for v, p in data["views"].items() if is_black_image(p)]
        if black:
            retry_job = dict(job, views=black, cpu=True)
            _run_blender_job("black_stage.py", "BLACK_STAGE_OK", retry_job, blender=blender, timeout=timeout)
    return data


def _parse_size(text: str) -> tuple[int, int]:
    parts = [int(v.strip()) for v in text.replace("x", ",").split(",") if v.strip()]
    if len(parts) != 2 or parts[0] <= 0 or parts[1] <= 0:
        raise ValueError(f"size must be W,H or WxH, got {text!r}")
    return parts[0], parts[1]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mechharness.vision render_views", description="Blender clay & black-stage renderer")
    sub = parser.add_subparsers(dest="cmd", required=True)

    for name, default_views in (
        ("clay", "side,front,top,three_quarter"),
        ("beauty", "three_quarter,side,front,top"),
    ):
        p = sub.add_parser(name)
        p.add_argument("model")
        p.add_argument("out_dir")
        p.add_argument("--views", default=default_views)
        p.add_argument("--size", default="512,512")
        p.add_argument("--samples", type=int, default=16 if name == "clay" else 24)
        p.add_argument("--lens", type=float, default=65.0 if name == "clay" else 85.0)
        p.add_argument("--gpu", action="store_true")
        p.add_argument("--blender", default=None)
        if name == "clay":
            p.add_argument("--perspective", action="store_true")

    args = parser.parse_args(argv)
    views = [v.strip() for v in args.views.split(",") if v.strip()]
    size = _parse_size(args.size)
    if args.cmd == "clay":
        res = render_clay(
            args.model,
            args.out_dir,
            views=views,
            size=size,
            perspective=args.perspective,
            lens=args.lens,
            samples=args.samples,
            cpu=not args.gpu,
            blender=args.blender,
        )
    else:
        res = render_black_stage(
            args.model,
            args.out_dir,
            views=views,
            size=size,
            lens=args.lens,
            samples=args.samples,
            cpu=not args.gpu,
            blender=args.blender,
        )
    print(f"RENDER_VIEWS {args.cmd} ({len(res['views'])} views) -> {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
