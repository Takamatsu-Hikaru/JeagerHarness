"""Comparison boards: side-by-side, top/bottom strips, contact sheets, and percentage-ruler boards.

All functions resize inputs consistently, draw clear labels, apply a white border, and save JPEG output.

CLI::

    python -m mechharness.vision boards side_by_side <ref> <ours> <out.jpg> [--labels ref,ours]
    python -m mechharness.vision boards strip <out.jpg> <ref1:ours1> [ref2:ours2 ...] [--cols 4]
    python -m mechharness.vision boards contact_sheet <out.jpg> <cols> <img1> [img2 ...]
    python -m mechharness.vision boards ruler_compare <ref> <ours> <x0_pct> <x1_pct> <out.jpg>
"""

from __future__ import annotations

import argparse
import math
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ImageInput = str | Path | Image.Image | np.ndarray

WHITE = (255, 255, 255)
INK = (25, 25, 28)
SUBTLE = (110, 110, 118)


def _open_rgb(src: ImageInput) -> Image.Image:
    if isinstance(src, Image.Image):
        return src.convert("RGB")
    if isinstance(src, np.ndarray):
        return Image.fromarray(np.clip(src, 0, 255).astype(np.uint8)).convert("RGB")
    return Image.open(src).convert("RGB")


def _font(size: int = 14) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    for name in ("arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _save_jpg(img: Image.Image, out: str | Path, quality: int = 92) -> Path:
    out_path = Path(out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out_path, format="JPEG", quality=quality)
    return out_path


def _fit_same_size(a: Image.Image, b: Image.Image, height: int | None = None) -> tuple[Image.Image, Image.Image]:
    if height is not None:
        h = max(1, int(height))
        w = max(1, int(round(a.width * h / max(1, a.height))))
    else:
        w, h = a.size
    a_r = a.resize((w, h), Image.Resampling.LANCZOS) if a.size != (w, h) else a.copy()
    b_r = b.resize((w, h), Image.Resampling.LANCZOS) if b.size != (w, h) else b.copy()
    return a_r, b_r


def side_by_side(
    ref: ImageInput,
    ours: ImageInput,
    out: str | Path,
    labels: tuple[str, str] = ("ref", "ours"),
    *,
    height: int | None = None,
    border: int = 12,
    quality: int = 92,
) -> Path:
    """Place ``ref`` and ``ours`` side by side at identical size with labels and a white border."""
    if len(labels) != 2:
        raise ValueError("labels must be a 2-tuple (ref_label, ours_label)")
    a, b = _fit_same_size(_open_rgb(ref), _open_rgb(ours), height=height)
    w, h = a.size
    label_h = 24
    pad = max(2, int(border))
    canvas_w = pad * 3 + w * 2
    canvas_h = pad * 2 + label_h + h
    sheet = Image.new("RGB", (canvas_w, canvas_h), WHITE)
    d = ImageDraw.Draw(sheet)
    font = _font(14)

    for idx, (im, text) in enumerate(((a, labels[0]), (b, labels[1]))):
        x = pad + idx * (w + pad)
        d.text((x + 2, pad + 3), str(text), fill=INK, font=font)
        sheet.paste(im, (x, pad + label_h))
    return _save_jpg(sheet, out, quality=quality)


def strip(
    pairs: Sequence[tuple[ImageInput, ImageInput]],
    out: str | Path,
    *,
    cols: int = 4,
    tile_width: int = 400,
    labels: Sequence[str] | None = None,
    border: int = 12,
    quality: int = 90,
) -> Path:
    """Arrange multiple ``(ref, ours)`` pairs stacked top/bottom in a grid with labels and white borders."""
    if not pairs:
        raise ValueError("strip requires at least one (ref, ours) pair")
    cols = int(cols)
    if cols < 1:
        raise ValueError(f"cols must be >= 1, got {cols}")
    tile_width = max(32, int(tile_width))

    first_ref = _open_rgb(pairs[0][0])
    tile_h = max(32, int(round(tile_width * first_ref.height / max(1, first_ref.width))))
    label_h = 22
    gap_y = 4
    pad = max(2, int(border))
    cell_w = tile_width
    cell_h = label_h + tile_h * 2 + gap_y

    ncol = min(cols, len(pairs))
    nrow = (len(pairs) + ncol - 1) // ncol
    sheet_w = pad * (ncol + 1) + ncol * cell_w
    sheet_h = pad * (nrow + 1) + nrow * cell_h
    sheet = Image.new("RGB", (sheet_w, sheet_h), WHITE)
    d = ImageDraw.Draw(sheet)
    font = _font(13)

    for i, (ref_in, ours_in) in enumerate(pairs):
        r, c = divmod(i, ncol)
        x = pad + c * (cell_w + pad)
        y = pad + r * (cell_h + pad)
        ref_im = _open_rgb(ref_in).resize((tile_width, tile_h), Image.Resampling.LANCZOS)
        ours_im = _open_rgb(ours_in).resize((tile_width, tile_h), Image.Resampling.LANCZOS)
        title = labels[i] if labels is not None and i < len(labels) else f"#{i + 1} (top: ref / bottom: ours)"
        d.text((x + 2, y + 3), str(title), fill=INK, font=font)
        sheet.paste(ref_im, (x, y + label_h))
        sheet.paste(ours_im, (x, y + label_h + tile_h + gap_y))

    return _save_jpg(sheet, out, quality=quality)


def contact_sheet(
    images: Sequence[ImageInput],
    out: str | Path,
    cols: int = 4,
    *,
    cell: int = 320,
    labels: Sequence[str] | None = None,
    border: int = 12,
    quality: int = 90,
) -> Path:
    """Tile images into a white-bordered contact sheet with uniform cell scaling and labels."""
    if not images:
        raise ValueError("contact_sheet requires at least one image")
    cols = int(cols)
    if cols < 1:
        raise ValueError(f"cols must be >= 1, got {cols}")
    cell = max(32, int(cell))
    pad = max(2, int(border))
    label_h = 20

    ncol = min(cols, len(images))
    nrow = (len(images) + ncol - 1) // ncol
    sheet_w = pad * (ncol + 1) + ncol * cell
    sheet_h = pad * (nrow + 1) + nrow * (cell + label_h)
    sheet = Image.new("RGB", (sheet_w, sheet_h), WHITE)
    d = ImageDraw.Draw(sheet)
    font = _font(13)

    for i, src in enumerate(images):
        r, c = divmod(i, ncol)
        x = pad + c * (cell + pad)
        y = pad + r * (cell + label_h + pad)
        im = _open_rgb(src)
        im.thumbnail((cell, cell), Image.Resampling.LANCZOS)
        ox = x + (cell - im.width) // 2
        oy = y + label_h + (cell - im.height) // 2
        sheet.paste(im, (ox, oy))
        if labels is not None and i < len(labels):
            lbl = str(labels[i])
        elif isinstance(src, (str, Path)):
            lbl = f"{i + 1}: {Path(src).stem}"
        else:
            lbl = str(i + 1)
        d.text((x + 2, y + 2), lbl, fill=INK, font=font)

    return _save_jpg(sheet, out, quality=quality)


def _draw_ruler(
    draw: ImageDraw.ImageDraw,
    x_left: int,
    y_top: int,
    width: int,
    height: int,
    x0_pct: float,
    x1_pct: float,
    tick_step: float,
    font: ImageFont.ImageFont | ImageFont.FreeTypeFont,
) -> None:
    span = x1_pct - x0_pct
    draw.line([(x_left, y_top + 2), (x_left + width, y_top + 2)], fill=INK, width=2)
    minor = tick_step / 2.0
    start = math.ceil(x0_pct / minor) * minor
    k = 0
    while True:
        val = start + k * minor
        if val > x1_pct + 1e-9:
            break
        k += 1
        frac = (val - x0_pct) / span
        px = x_left + frac * width
        major = abs((val / tick_step) - round(val / tick_step)) < 1e-6
        tick_h = 12 if major else 6
        draw.line([(px, y_top + 2), (px, y_top + 2 + tick_h)], fill=INK if major else SUBTLE, width=1)
        if major:
            lbl = f"{val:g}%"
            tx = max(x_left, min(x_left + width - 28, px - 10))
            draw.text((tx, y_top + 16), lbl, fill=INK, font=font)


def ruler_compare(
    ref: ImageInput,
    ours: ImageInput,
    x0_pct: float,
    x1_pct: float,
    out: str | Path,
    *,
    labels: tuple[str, str] = ("ref", "ours"),
    height: int | None = None,
    border: int = 12,
    tick_step: float | None = None,
    quality: int = 92,
) -> Path:
    """Place ``ref`` and ``ours`` side by side with a percentage ruler ``[x0_pct, x1_pct]`` beneath each."""
    x0_pct, x1_pct = float(x0_pct), float(x1_pct)
    if x1_pct <= x0_pct:
        raise ValueError(f"x1_pct ({x1_pct}) must be greater than x0_pct ({x0_pct})")
    if len(labels) != 2:
        raise ValueError("labels must be a 2-tuple (ref_label, ours_label)")

    a, b = _fit_same_size(_open_rgb(ref), _open_rgb(ours), height=height)
    w, h = a.size
    pad = max(2, int(border))
    label_h = 24
    ruler_h = 36
    span = x1_pct - x0_pct
    step = float(tick_step) if tick_step is not None else (5.0 if span <= 35 else (10.0 if span <= 100 else 20.0))

    sheet_w = pad * 3 + w * 2
    sheet_h = pad * 2 + label_h + h + ruler_h
    sheet = Image.new("RGB", (sheet_w, sheet_h), WHITE)
    d = ImageDraw.Draw(sheet)
    font = _font(14)
    small_font = _font(12)

    for idx, (im, text) in enumerate(((a, f"{labels[0]} ({x0_pct:g}%..{x1_pct:g}%)"), (b, labels[1]))):
        x = pad + idx * (w + pad)
        d.text((x + 2, pad + 3), str(text), fill=INK, font=font)
        sheet.paste(im, (x, pad + label_h))
        _draw_ruler(d, x, pad + label_h + h + 2, w, ruler_h, x0_pct, x1_pct, step, small_font)

    return _save_jpg(sheet, out, quality=quality)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mechharness.vision boards", description="Comparison sheets & ruler boards")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_sbs = sub.add_parser("side_by_side", help="Side-by-side comparison board")
    p_sbs.add_argument("ref")
    p_sbs.add_argument("ours")
    p_sbs.add_argument("out")
    p_sbs.add_argument("--labels", default="ref,ours")
    p_sbs.add_argument("--height", type=int, default=None)

    p_strip = sub.add_parser("strip", help="Multi-pair top/bottom strip")
    p_strip.add_argument("out")
    p_strip.add_argument("pairs", nargs="+", help="ref_path:ours_path entries")
    p_strip.add_argument("--cols", type=int, default=4)
    p_strip.add_argument("--tile-width", type=int, default=400)

    p_cs = sub.add_parser("contact_sheet", help="Grid contact sheet")
    p_cs.add_argument("out")
    p_cs.add_argument("cols", type=int)
    p_cs.add_argument("images", nargs="+")
    p_cs.add_argument("--cell", type=int, default=320)

    p_rc = sub.add_parser("ruler_compare", help="Side-by-side with percentage ruler underneath")
    p_rc.add_argument("ref")
    p_rc.add_argument("ours")
    p_rc.add_argument("x0_pct", type=float)
    p_rc.add_argument("x1_pct", type=float)
    p_rc.add_argument("out")
    p_rc.add_argument("--labels", default="ref,ours")
    p_rc.add_argument("--height", type=int, default=None)

    args = parser.parse_args(argv)
    if args.cmd == "side_by_side":
        parts = tuple(args.labels.split(",", 1))
        if len(parts) != 2:
            parser.error("--labels must be 'left,right'")
        out = side_by_side(args.ref, args.ours, args.out, labels=parts, height=args.height)
    elif args.cmd == "strip":
        parsed = []
        for item in args.pairs:
            if "::" in item:
                a, b = item.split("::", 1)
            else:
                a, b = item.split(",", 1)
            parsed.append((a, b))
        out = strip(parsed, args.out, cols=args.cols, tile_width=args.tile_width)
    elif args.cmd == "contact_sheet":
        out = contact_sheet(args.images, args.out, cols=args.cols, cell=args.cell)
    elif args.cmd == "ruler_compare":
        parts = tuple(args.labels.split(",", 1))
        if len(parts) != 2:
            parser.error("--labels must be 'left,right'")
        out = ruler_compare(args.ref, args.ours, args.x0_pct, args.x1_pct, args.out, labels=parts, height=args.height)
    print(f"BOARDS {args.cmd} -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
