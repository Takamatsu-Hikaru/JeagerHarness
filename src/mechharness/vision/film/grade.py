"""Per-channel quantile monotone LUT grade matching: fit, apply, and review.

CLI::

    python -m mechharness.vision grade fit <ours_dir> <ref_dir> <out_grade.json> [--strength 0.8] [--sheet fit.jpg]
    python -m mechharness.vision grade apply <grade.json> <src_dir_or_img> <out_dir_or_img>
    python -m mechharness.vision grade review <out_sheet.jpg> <ref1,ours1> [ref2,ours2 ...]
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

ImageInput = str | Path | Image.Image | np.ndarray

QUANTILES = np.array([0.01, 0.05, 0.15, 0.30, 0.50, 0.70, 0.85, 0.95, 0.99], dtype=np.float64)
CHANNELS = ("R", "G", "B")
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}


def _to_rgb_uint8(src: ImageInput) -> np.ndarray:
    if isinstance(src, Image.Image):
        return np.asarray(src.convert("RGB"), dtype=np.uint8)
    if isinstance(src, np.ndarray):
        arr = np.clip(src, 0, 255).astype(np.uint8)
        if arr.ndim == 2:
            arr = np.repeat(arr[..., None], 3, axis=2)
        return arr[..., :3]
    return np.asarray(Image.open(src).convert("RGB"), dtype=np.uint8)


def default_mask(h: int, w: int) -> np.ndarray:
    """Ignore subtitle band (bottom 18%) and watermark corner (top-left 12% x 10%)."""
    m = np.ones((h, w), dtype=bool)
    m[int(h * 0.82) :, :] = False
    m[: int(h * 0.10), : int(w * 0.12)] = False
    return m


def lut_from_points(xs: Sequence[float] | np.ndarray, ys: Sequence[float] | np.ndarray) -> np.ndarray:
    """Build a monotone non-decreasing 256-entry uint8 LUT from control points."""
    x_arr = np.concatenate([[0.0], np.asarray(xs, dtype=np.float64), [255.0]])
    y_arr = np.concatenate([[0.0], np.asarray(ys, dtype=np.float64), [255.0]])
    order = np.argsort(x_arr, kind="mergesort")
    x_arr = x_arr[order]
    y_arr = np.maximum.accumulate(np.clip(y_arr[order], 0.0, 255.0))
    lut = np.interp(np.arange(256, dtype=np.float64), x_arr, y_arr)
    lut = np.maximum.accumulate(np.clip(np.rint(lut), 0, 255))
    return lut.astype(np.uint8)


def luts_from_grade(grade_doc: dict[str, Any]) -> list[np.ndarray]:
    """Return ``[lut_R, lut_G, lut_B]`` from a grade dictionary."""
    curves = grade_doc["curves"]
    out = []
    for ch in CHANNELS:
        pts = curves[ch]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        out.append(lut_from_points(xs, ys))
    return out


def apply_luts(img: ImageInput, luts: Sequence[np.ndarray]) -> np.ndarray:
    """Apply 3 per-channel uint8 LUTs to an RGB image array."""
    arr = _to_rgb_uint8(img)
    return np.stack([luts[c][arr[..., c]] for c in range(3)], axis=2)


def fit_grade(
    ours_images: Sequence[ImageInput],
    ref_images: Sequence[ImageInput],
    *,
    strength: float = 0.8,
    quantiles: Sequence[float] = QUANTILES,
    mask_subtitles: bool = True,
    max_frames: int = 24,
    out_json: str | Path | None = None,
    out_sheet: str | Path | None = None,
) -> dict[str, Any]:
    """Fit per-channel monotone tone curves mapping ``ours`` quantiles to ``ref`` quantiles."""
    if not ours_images or not ref_images:
        raise ValueError("ours_images and ref_images must be non-empty")
    if len(ours_images) != len(ref_images):
        raise ValueError(f"Mismatched counts: ours={len(ours_images)} vs ref={len(ref_images)}")
    strength = float(strength)
    if not (0.0 <= strength <= 1.0):
        raise ValueError(f"strength must be in [0, 1], got {strength}")

    n = len(ours_images)
    indices = np.linspace(0, n - 1, min(n, max_frames)).round().astype(int).tolist()
    sample_w, sample_h = 320, 141
    mask = default_mask(sample_h, sample_w) if mask_subtitles else np.ones((sample_h, sample_w), dtype=bool)

    ours_px, ref_px = [], []
    for idx in indices:
        o_im = Image.fromarray(_to_rgb_uint8(ours_images[idx])).resize((sample_w, sample_h), Image.Resampling.BOX)
        r_im = Image.fromarray(_to_rgb_uint8(ref_images[idx])).resize((sample_w, sample_h), Image.Resampling.BOX)
        ours_px.append(np.asarray(o_im, dtype=np.uint8)[mask])
        ref_px.append(np.asarray(r_im, dtype=np.uint8)[mask])

    O = np.concatenate(ours_px, axis=0).astype(np.float64)
    R = np.concatenate(ref_px, axis=0).astype(np.float64)
    qs = np.asarray(quantiles, dtype=np.float64)

    curves: dict[str, list[list[float]]] = {}
    for c, name in enumerate(CHANNELS):
        xo = np.quantile(O[:, c], qs)
        yr = np.quantile(R[:, c], qs)
        xs: list[float] = []
        ys: list[float] = []
        for x, y in zip(xo, yr):
            if xs and x <= xs[-1] + 0.5:
                ys[-1] = max(ys[-1], float(y))
                continue
            xs.append(float(x))
            ys.append(float(y))
        blended = [x + strength * (y - x) for x, y in zip(xs, ys)]
        # Enforce monotonicity on control points
        mono_y = np.maximum.accumulate(np.clip(blended, 0.0, 255.0))
        curves[name] = [[round(float(x), 2), round(float(y), 2)] for x, y in zip(xs, mono_y)]

    grade_doc: dict[str, Any] = {
        "strength": strength,
        "quantiles": [float(q) for q in qs],
        "channels": list(CHANNELS),
        "curves": curves,
    }
    luts = luts_from_grade(grade_doc)
    after = np.stack([luts[c][O[:, c].astype(np.uint8)] for c in range(3)], axis=1).astype(np.float64)

    err_before = float(np.mean([np.abs(np.quantile(O[:, c], qs) - np.quantile(R[:, c], qs)).mean() for c in range(3)]))
    err_after = float(np.mean([np.abs(np.quantile(after[:, c], qs) - np.quantile(R[:, c], qs)).mean() for c in range(3)]))
    grade_doc["quantile_error_before"] = round(err_before, 4)
    grade_doc["quantile_error_after"] = round(err_after, 4)
    grade_doc["median_rgb_ref"] = [int(round(np.median(R[:, c]))) for c in range(3)]
    grade_doc["median_rgb_before"] = [int(round(np.median(O[:, c]))) for c in range(3)]
    grade_doc["median_rgb_after"] = [int(round(np.median(after[:, c]))) for c in range(3)]

    if out_json is not None:
        p = Path(out_json)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(grade_doc, indent=2), encoding="utf-8")

    if out_sheet is not None:
        picks = sorted({indices[0], indices[len(indices) // 2], indices[-1]})
        rows = []
        tw, th = 426, 188
        for idx in picks:
            o_arr = np.asarray(Image.fromarray(_to_rgb_uint8(ours_images[idx])).resize((tw, th), Image.Resampling.LANCZOS))
            r_arr = np.asarray(Image.fromarray(_to_rgb_uint8(ref_images[idx])).resize((tw, th), Image.Resampling.LANCZOS))
            g_arr = apply_luts(o_arr, luts)
            rows.append(np.hstack([r_arr, o_arr, g_arr]))
        sheet_p = Path(out_sheet)
        sheet_p.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(np.vstack(rows)).save(sheet_p, quality=88)

    return grade_doc


def apply_grade(
    grade: dict[str, Any] | str | Path,
    src: str | Path,
    dst: str | Path,
) -> list[Path]:
    """Apply a fitted grade JSON/dict to a single image or a directory of images."""
    doc = json.loads(Path(grade).read_text(encoding="utf-8")) if isinstance(grade, (str, Path)) else grade
    luts = luts_from_grade(doc)
    src_p = Path(src)
    dst_p = Path(dst)

    if src_p.is_file():
        dst_p.parent.mkdir(parents=True, exist_ok=True)
        graded = apply_luts(src_p, luts)
        Image.fromarray(graded).save(dst_p)
        return [dst_p]
    if src_p.is_dir():
        files = sorted(p for p in src_p.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS)
        if not files:
            raise FileNotFoundError(f"No images found in {src_p}")
        dst_p.mkdir(parents=True, exist_ok=True)
        written: list[Path] = []
        for f in files:
            out_file = dst_p / f.name
            Image.fromarray(apply_luts(f, luts)).save(out_file)
            written.append(out_file)
        return written
    raise FileNotFoundError(f"Source path not found: {src_p}")


def image_tone_stats(img: ImageInput, *, mask_subtitles: bool = True) -> dict[str, Any]:
    """Measure luminance p5/p50/p95 and shadow/mid/highlight mean RGB."""
    arr = np.asarray(Image.fromarray(_to_rgb_uint8(img)).resize((320, 141), Image.Resampling.BOX), dtype=np.float32)
    if mask_subtitles:
        arr = arr[: int(arr.shape[0] * 0.82)]
    luma = 0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2]
    p5, p50, p95 = [float(v) for v in np.percentile(luma, [5, 50, 95])]
    out: dict[str, Any] = {"p5": round(p5, 2), "p50": round(p50, 2), "p95": round(p95, 2)}
    for name, lo, hi in (("shadow", 0, 25), ("mid", 40, 60), ("highlight", 90, 100)):
        a_, b_ = np.percentile(luma, [lo, hi])
        m = (luma >= a_) & (luma <= b_)
        rgb = arr[m].mean(axis=0) if m.any() else np.zeros(3, dtype=np.float32)
        out[name] = [int(round(float(v))) for v in rgb]
    return out


def review_grade(
    pairs: Sequence[tuple[ImageInput, ImageInput]],
    *,
    labels: Sequence[str] | None = None,
    out_sheet: str | Path | None = None,
    mask_subtitles: bool = True,
) -> dict[str, Any]:
    """Build a tone/grade review summary table and optional review sheet (ref | ours | stats + swatches)."""
    if not pairs:
        raise ValueError("review_grade requires at least one (ref, ours) pair")
    rows_meta: list[dict[str, Any]] = []
    visual_rows = []
    for i, (ref_in, ours_in) in enumerate(pairs):
        lbl = labels[i] if labels is not None and i < len(labels) else f"pair_{i:02d}"
        s_ref = image_tone_stats(ref_in, mask_subtitles=mask_subtitles)
        s_ours = image_tone_stats(ours_in, mask_subtitles=mask_subtitles)
        rows_meta.append({"label": lbl, "ref": s_ref, "ours": s_ours})
        if out_sheet is not None:
            r_im = Image.fromarray(_to_rgb_uint8(ref_in)).resize((480, 211), Image.Resampling.LANCZOS)
            o_im = Image.fromarray(_to_rgb_uint8(ours_in)).resize((480, 211), Image.Resampling.LANCZOS)
            visual_rows.append((lbl, r_im, o_im, s_ref, s_ours))

    out_str: str | None = None
    if out_sheet is not None:
        row_h = 211
        w = 480 * 2 + 300
        sheet = Image.new("RGB", (w, row_h * len(visual_rows)), (18, 18, 18))
        d = ImageDraw.Draw(sheet)
        for i, (lbl, r_im, o_im, sr, so) in enumerate(visual_rows):
            y = i * row_h
            sheet.paste(r_im, (0, y))
            sheet.paste(o_im, (480, y))
            d.text((6, y + 4), f"REF {lbl}", fill=(255, 220, 0))
            d.text((486, y + 4), "OURS", fill=(0, 220, 255))
            lines_txt = [
                f"p5/50/95 ref {sr['p5']:.0f}/{sr['p50']:.0f}/{sr['p95']:.0f}",
                f"        ours {so['p5']:.0f}/{so['p50']:.0f}/{so['p95']:.0f}",
                f"sh  ref {tuple(sr['shadow'])}",
                f"   ours {tuple(so['shadow'])}",
                f"mid ref {tuple(sr['mid'])}",
                f"   ours {tuple(so['mid'])}",
                f"hi  ref {tuple(sr['highlight'])}",
                f"   ours {tuple(so['highlight'])}",
            ]
            for j, text in enumerate(lines_txt):
                d.text((970, y + 6 + j * 22), text, fill=(230, 230, 230))
            for j, key in enumerate(("shadow", "mid", "highlight")):
                d.rectangle([1200, y + 8 + j * 60, 1225, y + 30 + j * 60], fill=tuple(sr[key]))
                d.rectangle([1230, y + 8 + j * 60, 1255, y + 30 + j * 60], fill=tuple(so[key]))
        out_p = Path(out_sheet)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        sheet.save(out_p, quality=88)
        out_str = str(out_p)

    res: dict[str, Any] = {"rows": rows_meta}
    if out_str is not None:
        res["sheet"] = out_str
    return res


def _list_images(path: Path) -> list[Path]:
    if path.is_file():
        return [path]
    if path.is_dir():
        files = sorted(p for p in path.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS)
        if not files:
            raise FileNotFoundError(f"No images found in {path}")
        return files
    raise FileNotFoundError(f"Path not found: {path}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mechharness.vision grade", description="Per-channel monotone LUT grading")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_fit = sub.add_parser("fit", help="Fit monotone per-channel LUT from ours -> ref")
    p_fit.add_argument("ours", help="Image file or directory of rendered frames")
    p_fit.add_argument("ref", help="Image file or directory of reference frames")
    p_fit.add_argument("out_json")
    p_fit.add_argument("--strength", type=float, default=0.8)
    p_fit.add_argument("--sheet", default=None, help="Optional ref|before|after comparison JPG")
    p_fit.add_argument("--no-mask", action="store_true", help="Do not mask subtitle/watermark regions")

    p_app = sub.add_parser("apply", help="Apply fitted grade JSON to an image or directory")
    p_app.add_argument("grade_json")
    p_app.add_argument("src")
    p_app.add_argument("dst")

    p_rev = sub.add_parser("review", help="Build a grade review table and comparison sheet")
    p_rev.add_argument("out_sheet")
    p_rev.add_argument("pairs", nargs="+", help="ref_path,ours_path entries")
    p_rev.add_argument("--no-mask", action="store_true")

    args = parser.parse_args(argv)
    if args.cmd == "fit":
        doc = fit_grade(
            _list_images(Path(args.ours)),
            _list_images(Path(args.ref)),
            strength=args.strength,
            mask_subtitles=not args.no_mask,
            out_json=args.out_json,
            out_sheet=args.sheet,
        )
        print(
            f"GRADE fit err {doc['quantile_error_before']:.2f} -> {doc['quantile_error_after']:.2f} -> {args.out_json}"
        )
    elif args.cmd == "apply":
        written = apply_grade(args.grade_json, args.src, args.dst)
        print(f"GRADE apply ({len(written)} files) -> {args.dst}")
    elif args.cmd == "review":
        parsed = []
        for entry in args.pairs:
            a, b = entry.split(",", 1)
            parsed.append((a, b))
        res = review_grade(parsed, out_sheet=args.out_sheet, mask_subtitles=not args.no_mask)
        print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
