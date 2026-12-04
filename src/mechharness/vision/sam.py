"""Point-prompted MobileSAM (ONNX) region segmentation -> smoothed boundary lines.

Model directory is read from environment variable ``MECHHARNESS_VISION_MODELS``
(default ``D:/cadjeagerbench-runtime/vision-models``). When ``onnxruntime`` or the
ONNX model files are missing, :func:`segment_regions` returns
``{"status": "not_checked", "reason": ...}`` instead of raising.
"""

from __future__ import annotations

import argparse
import json
import os
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
from scipy import ndimage

from . import lines as lines_mod
from . import trace

DEFAULT_MODELS_DIR = "D:/cadjeagerbench-runtime/vision-models"
ENCODER_FILE = "mobile_sam_image_encoder.onnx"
DECODER_FILE = "sam_mask_decoder_multi.onnx"

_OVERLAY_COLORS = (
    (60, 255, 90),
    (255, 0, 255),
    (0, 200, 255),
    (255, 200, 0),
    (255, 80, 80),
    (120, 120, 255),
    (255, 255, 255),
)


def models_dir(override: str | Path | None = None) -> Path:
    if override is not None:
        return Path(override)
    return Path(os.environ.get("MECHHARNESS_VISION_MODELS", DEFAULT_MODELS_DIR))


def check_available(model_dir: str | Path | None = None) -> tuple[bool, str | None]:
    """Return ``(True, None)`` if onnxruntime and both MobileSAM ONNX files exist."""
    try:
        import onnxruntime  # noqa: F401
    except Exception as exc:
        return False, f"onnxruntime unavailable: {exc}"
    mdir = models_dir(model_dir)
    enc = mdir / ENCODER_FILE
    dec = mdir / DECODER_FILE
    missing = [str(p) for p in (enc, dec) if not p.is_file()]
    if missing:
        return False, f"SAM model files missing in {mdir}: {', '.join(missing)}"
    return True, None


def mask_to_contours(
    mask: np.ndarray,
    *,
    open_iters: int = 2,
    min_points: int = 12,
) -> list[np.ndarray]:
    """Extract boundary contours (list of (N, 2) [x, y] arrays) from a boolean mask, largest first."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    m = np.asarray(mask, dtype=bool)
    if not m.any():
        return []
    if open_iters > 0:
        opened = ndimage.binary_opening(m, iterations=open_iters)
        if opened.any():
            m = opened
    m = ndimage.binary_fill_holes(m)
    fig, ax = plt.subplots()
    try:
        cs = ax.contour(m.astype(float), levels=[0.5])
        paths = [p.vertices for p in cs.get_paths()] if hasattr(cs, "get_paths") else []
    finally:
        plt.close(fig)

    segs: list[np.ndarray] = []
    for verts in paths:
        if len(verts) < 2:
            continue
        jumps = np.where(np.linalg.norm(np.diff(verts, axis=0), axis=1) > 3.0)[0]
        for s in np.split(verts, jumps + 1):
            if len(s) >= min_points:
                segs.append(np.asarray(s, dtype=np.float64))
    segs.sort(key=len, reverse=True)
    return segs


def smooth_contour(pts: np.ndarray, *, closed: bool = True, tol: float = 1.5) -> np.ndarray:
    """Deduplicate and smooth a mask boundary using ``trace.fit_clean``."""
    P = np.asarray(pts, dtype=np.float64)
    if len(P) < 4:
        return P
    keep = np.r_[True, np.linalg.norm(np.diff(P, axis=0), axis=1) > 0.7]
    P = P[keep]
    if len(P) < 4:
        return P
    if closed and np.linalg.norm(P[0] - P[-1]) < 2.0:
        P = P[:-1]
    if closed:
        P = np.vstack([P, P[:1]])
    rough = P[:: max(1, len(P) // 8)]
    return trace.fit_clean(P, rough, closed=closed, straight=False, tol=tol)


def segment_regions(
    photo: str | Path | Image.Image | np.ndarray,
    regions: dict[str, dict[str, Any]],
    *,
    crop: Sequence[int] | None = None,
    model_dir: str | Path | None = None,
    out_dir: str | Path | None = None,
    out_lines: str | Path | None = None,
    intra_threads: int = 4,
) -> dict[str, Any]:
    """Run MobileSAM point prompts on ``photo`` and extract smoothed boundary lines.

    If ``onnxruntime`` or the model files are unavailable, returns
    ``{"status": "not_checked", "reason": ...}`` without raising.
    """
    ok, reason = check_available(model_dir)
    if not ok:
        return {"status": "not_checked", "reason": reason}

    import onnxruntime as ort

    photo_str = str(photo) if isinstance(photo, (str, Path)) else ""
    if isinstance(photo, Image.Image):
        img = photo.convert("RGB")
    elif isinstance(photo, np.ndarray):
        img = Image.fromarray(np.clip(photo, 0, 255).astype(np.uint8)).convert("RGB")
    else:
        img = Image.open(photo).convert("RGB")

    full_w, full_h = img.size
    if crop is not None:
        x0, y0, x1, y1 = [int(v) for v in crop]
        crop_img = img.crop((x0, y0, x1, y1))
    else:
        x0, y0, x1, y1 = 0, 0, full_w, full_h
        crop_img = img

    w, h = crop_img.size
    scale = 1024.0 / max(w, h)
    nw, nh = int(w * scale + 0.5), int(h * scale + 0.5)
    rgb = np.asarray(crop_img.resize((nw, nh), Image.Resampling.BICUBIC), dtype=np.float32)

    mdir = models_dir(model_dir)
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = int(intra_threads)
    enc = ort.InferenceSession(str(mdir / ENCODER_FILE), opts, providers=["CPUExecutionProvider"])
    dec = ort.InferenceSession(str(mdir / DECODER_FILE), opts, providers=["CPUExecutionProvider"])
    emb = enc.run(None, {"input_image": rgb})[0]

    out_path = Path(out_dir) if out_dir is not None else None
    if out_path is not None:
        out_path.mkdir(parents=True, exist_ok=True)

    over = np.asarray(crop_img, dtype=np.float64).copy()
    region_results: dict[str, dict[str, Any]] = {}
    line_items: list[dict[str, Any]] = []

    for idx, (name, pr) in enumerate(regions.items()):
        pos = pr.get("pos") or []
        neg = pr.get("neg") or []
        pts = [(p, 1) for p in pos] + [(p, 0) for p in neg]
        if not pts:
            raise ValueError(f"Region {name!r} needs at least one positive or negative point prompt")
        coords = np.array(
            [[(float(p[0]) - x0) * scale, (float(p[1]) - y0) * scale] for p, _ in pts] + [[0.0, 0.0]],
            dtype=np.float32,
        )[None]
        labels = np.array([[float(lbl) for _, lbl in pts] + [-1.0]], dtype=np.float32)
        outputs = dec.run(
            None,
            {
                "image_embeddings": emb,
                "point_coords": coords,
                "point_labels": labels,
                "mask_input": np.zeros((1, 1, 256, 256), dtype=np.float32),
                "has_mask_input": np.zeros(1, dtype=np.float32),
                "orig_im_size": np.array([h, w], dtype=np.float32),
            },
        )
        masks, scores = outputs[0], outputs[1]
        pick = pr.get("pick")
        if pick is not None:
            k = int(pick)
        else:
            # Prefer highest-scoring candidate consistent with positive/negative prompts
            consistent = []
            for ci in range(masks.shape[1]):
                cand = masks[0, ci] > 0
                pos_ok = all(
                    cand[int(np.clip(round(p[1] - y0), 0, h - 1)), int(np.clip(round(p[0] - x0), 0, w - 1))]
                    for p in pos
                )
                neg_ok = all(
                    not cand[int(np.clip(round(p[1] - y0), 0, h - 1)), int(np.clip(round(p[0] - x0), 0, w - 1))]
                    for p in neg
                )
                if pos_ok and neg_ok:
                    consistent.append(ci)
            pool = consistent if consistent else list(range(masks.shape[1]))
            k = max(pool, key=lambda ci: float(scores[0, ci]))
        m = masks[0, k] > 0

        full_mask = np.zeros((full_h, full_w), dtype=bool)
        full_mask[y0:y1, x0:x1] = m

        contours = mask_to_contours(full_mask)
        contour_pts: list[list[float]] = []
        if contours:
            smoothed = smooth_contour(contours[0], closed=True, tol=1.5)
            contour_pts = np.round(smoothed, 2).tolist()
            kind = lines_mod.normalize_kind(pr.get("kind", "silhouette"))
            line_items.append(
                {
                    "id": str(name),
                    "kind": kind,
                    "pts": contour_pts,
                    "closed": True,
                }
            )

        info: dict[str, Any] = {
            "score": float(scores[0, k]),
            "scores": [round(float(s), 4) for s in scores[0]],
            "pixels": int(m.sum()),
            "contour": contour_pts,
        }
        if out_path is not None:
            mask_file = out_path / f"{name}.png"
            Image.fromarray(full_mask.astype(np.uint8) * 255).save(mask_file)
            info["mask_path"] = str(mask_file)
            c = np.array(_OVERLAY_COLORS[idx % len(_OVERLAY_COLORS)], dtype=np.float64)
            over[m] = over[m] * 0.5 + c * 0.5
        region_results[str(name)] = info

    overlay_path: str | None = None
    if out_path is not None:
        ov_file = out_path / "overlay.jpg"
        Image.fromarray(np.clip(over, 0, 255).astype(np.uint8)).save(ov_file, quality=90)
        overlay_path = str(ov_file)

    lines_doc: dict[str, Any] = {"photo": photo_str, "lines": line_items}
    if crop is not None:
        lines_doc["crop"] = [x0, y0, x1, y1]
    if out_lines is not None:
        lines_mod.save(lines_doc, out_lines)

    result: dict[str, Any] = {
        "status": "ok",
        "regions": region_results,
        "lines": lines_doc,
    }
    if overlay_path is not None:
        result["overlay"] = overlay_path
    return result


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mechharness.vision sam", description="MobileSAM point-prompt segmentation")
    parser.add_argument("photo", help="Input image path")
    parser.add_argument("prompts_json", help="JSON with {'regions': {name: {'pos': [...], 'neg': [...]}}}")
    parser.add_argument("--out-dir", default=None, help="Directory for mask PNGs and overlay JPG")
    parser.add_argument("--out-lines", default=None, help="Output unified lines JSON path")
    parser.add_argument("--model-dir", default=None, help="Override MECHHARNESS_VISION_MODELS")
    args = parser.parse_args(argv)

    spec = json.loads(Path(args.prompts_json).read_text(encoding="utf-8"))
    res = segment_regions(
        args.photo,
        spec["regions"],
        crop=spec.get("crop"),
        model_dir=args.model_dir,
        out_dir=args.out_dir,
        out_lines=args.out_lines,
    )
    if res["status"] != "ok":
        print(json.dumps(res, ensure_ascii=False))
        return 0
    print(f"SAM ok: {len(res['regions'])} regions, {len(res['lines']['lines'])} lines")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
