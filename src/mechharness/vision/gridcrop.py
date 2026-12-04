"""Zoomed image crop with photo-coordinate pixel grid and a gradient edge panel below.

CLI::

    python -m mechharness.vision gridcrop <photo> <x0> <y0> <x1> <y1> <out.jpg> [--zoom 1.5]
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

GAP_PX = 6


def gradient_magnitude(rgb: np.ndarray, sigma: float = 1.2) -> np.ndarray:
    """Max-across-channels Sobel gradient magnitude after Gaussian smoothing."""
    arr = np.asarray(rgb, dtype=np.float64)
    if arr.ndim == 2:
        arr = np.repeat(arr[..., None], 3, axis=2)
    f = ndimage.gaussian_filter(arr[..., :3], (sigma, sigma, 0.0))
    mag = np.zeros(f.shape[:2], dtype=np.float64)
    for c in range(3):
        gx = ndimage.sobel(f[..., c], axis=1)
        gy = ndimage.sobel(f[..., c], axis=0)
        mag = np.maximum(mag, np.hypot(gx, gy))
    return mag


def gradient_edge_image(rgb: np.ndarray, sigma: float = 1.2) -> Image.Image:
    """Render a white-background dark-line gradient edge map."""
    mag = gradient_magnitude(rgb, sigma=sigma)
    level = float(np.percentile(mag, 88))
    if level <= 1e-9:
        return Image.fromarray(np.full(mag.shape, 255, dtype=np.uint8)).convert("RGB")
    line = (np.clip(mag / (2.2 * level), 0.0, 1.0) * 255.0).astype(np.uint8)
    return Image.fromarray(255 - line).convert("RGB")


def _draw_grid(
    canvas: Image.Image,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    zoom: float,
    minor_step: int,
    major_step: int,
    label_color: tuple[int, int, int],
) -> None:
    d = ImageDraw.Draw(canvas)
    w, h = canvas.size
    first_x = (x0 // minor_step) * minor_step
    for x in range(first_x, x1, minor_step):
        if x < x0:
            continue
        major = (x % major_step) == 0
        px = (x - x0) * zoom
        d.line([(px, 0), (px, h)], fill=(255, 0, 255) if major else (0, 200, 200), width=1)
        if major:
            for yy in range(2, h, 400):
                d.text((px + 2, yy), str(x), fill=label_color)
    first_y = (y0 // minor_step) * minor_step
    for y in range(first_y, y1, minor_step):
        if y < y0:
            continue
        major = (y % major_step) == 0
        py = (y - y0) * zoom
        d.line([(0, py), (w, py)], fill=(255, 0, 255) if major else (0, 200, 200), width=1)
        if major:
            for xx in range(2, w, 400):
                d.text((xx, py + 2), str(y), fill=label_color)


def gridcrop(
    photo: str | Path | Image.Image | np.ndarray,
    crop: Sequence[int] | None,
    out: str | Path,
    *,
    zoom: float = 1.5,
    minor_step: int = 20,
    major_step: int = 100,
    with_edges: bool = True,
    sigma: float = 1.2,
) -> Path:
    """Create a zoomed photo crop with pixel-coordinate grid and gradient edge panel below."""
    if isinstance(photo, Image.Image):
        img = photo.convert("RGB")
    elif isinstance(photo, np.ndarray):
        img = Image.fromarray(np.clip(photo, 0, 255).astype(np.uint8)).convert("RGB")
    else:
        img = Image.open(photo).convert("RGB")

    if crop is None:
        x0, y0, x1, y1 = 0, 0, img.width, img.height
    else:
        if len(crop) != 4:
            raise ValueError(f"crop must be (x0, y0, x1, y1), got {crop!r}")
        x0, y0, x1, y1 = [int(v) for v in crop]
        if x1 <= x0 or y1 <= y0:
            raise ValueError(f"Invalid crop box ({x0}, {y0}, {x1}, {y1}): empty or inverted")
        if x0 < 0 or y0 < 0 or x1 > img.width or y1 > img.height:
            raise ValueError(f"Crop box ({x0}, {y0}, {x1}, {y1}) exceeds image size {img.size}")

    zoom = float(zoom)
    if zoom <= 0:
        raise ValueError(f"zoom must be > 0, got {zoom}")
    if minor_step <= 0 or major_step <= 0:
        raise ValueError("minor_step and major_step must be positive integers")

    cropped = img.crop((x0, y0, x1, y1))
    size = (max(1, int(round(cropped.width * zoom))), max(1, int(round(cropped.height * zoom))))

    top = cropped.resize(size, Image.Resampling.LANCZOS)
    _draw_grid(top, x0, y0, x1, y1, zoom, minor_step, major_step, label_color=(255, 255, 0))

    if with_edges:
        edge = gradient_edge_image(np.asarray(cropped), sigma=sigma).resize(size, Image.Resampling.LANCZOS)
        _draw_grid(edge, x0, y0, x1, y1, zoom, minor_step, major_step, label_color=(200, 0, 0))
        sheet = Image.new("RGB", (size[0], size[1] * 2 + GAP_PX), (0, 0, 0))
        sheet.paste(top, (0, 0))
        sheet.paste(edge, (0, size[1] + GAP_PX))
    else:
        sheet = top

    out_path = Path(out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    save_kwargs: dict[str, Any] = {}
    if out_path.suffix.lower() in (".jpg", ".jpeg"):
        save_kwargs["quality"] = 90
    sheet.save(out_path, **save_kwargs)
    return out_path


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mechharness.vision gridcrop", description="Gridded zoom crop + edge panel")
    parser.add_argument("photo")
    parser.add_argument("x0", type=int)
    parser.add_argument("y0", type=int)
    parser.add_argument("x1", type=int)
    parser.add_argument("y1", type=int)
    parser.add_argument("out")
    parser.add_argument("--zoom", type=float, default=1.5)
    parser.add_argument("--step", type=int, default=20)
    parser.add_argument("--major", type=int, default=100)
    parser.add_argument("--no-edges", action="store_true")
    args = parser.parse_args(argv)
    out = gridcrop(
        args.photo,
        (args.x0, args.y0, args.x1, args.y1),
        args.out,
        zoom=args.zoom,
        minor_step=args.step,
        major_step=args.major,
        with_edges=not args.no_edges,
    )
    print(f"GRIDCROP -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
