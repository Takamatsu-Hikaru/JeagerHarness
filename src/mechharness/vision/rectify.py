"""Rectify hand-held photos onto an orthographic 2D plane with a measurement grid.

Point pairs are ``[photo_x, photo_y, plane_u, plane_v]``:
- 2 pairs: similarity transform (optional ``mirror=True``)
- 3 pairs: affine transform
- >= 4 pairs: least-squares homography (normalized DLT)

By default, the grid unit is **percent of a reference length** (e.g., 100% = full height).
Millimetre grids are only drawn when the caller supplies a real-world scale (``real_mm`` or ``unit="mm"``).
"""

from __future__ import annotations

import argparse
import json
import math
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def _normalize_2d(pts: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    mean = pts.mean(axis=0)
    shifted = pts - mean
    rms = float(np.sqrt(np.mean(np.sum(shifted**2, axis=1))))
    scale = math.sqrt(2.0) / rms if rms > 1e-12 else 1.0
    T = np.array(
        [[scale, 0.0, -scale * mean[0]], [0.0, scale, -scale * mean[1]], [0.0, 0.0, 1.0]],
        dtype=np.float64,
    )
    hom = np.column_stack([pts, np.ones(len(pts), dtype=np.float64)])
    norm = (T @ hom.T).T
    return norm[:, :2], T


def fit_similarity(pairs: Sequence[Sequence[float]], mirror: bool = False) -> np.ndarray:
    """Fit 3x3 matrix mapping plane (u, v, 1) -> photo (x, y, 1) from 2 point pairs."""
    arr = np.asarray(pairs, dtype=np.float64)
    if arr.shape != (2, 4):
        raise ValueError(f"fit_similarity requires exactly 2 pairs of [x, y, u, v], got {arr.shape}")
    (x0, y0, u0, v0), (x1, y1, u1, v1) = arr
    du, dv = u1 - u0, v1 - v0
    if mirror:
        du = -du
    denom = complex(du, dv)
    if abs(denom) < 1e-12:
        raise ValueError("The two plane points coincide; cannot fit similarity transform")
    k = complex(x1 - x0, -(y1 - y0)) / denom
    sign = -1.0 if mirror else 1.0
    a, b = k.real, k.imag
    return np.array(
        [
            [a * sign, -b, x0 - a * sign * u0 + b * v0],
            [-b * sign, -a, y0 + b * sign * u0 + a * v0],
            [0.0, 0.0, 1.0],
        ],
        dtype=np.float64,
    )


def fit_transform(pairs: Sequence[Sequence[float]], *, mirror: bool = False) -> np.ndarray:
    """Fit 3x3 matrix ``H`` mapping plane ``(u, v, 1)`` -> photo ``(x, y, 1)``.

    2 pairs -> similarity, 3 pairs -> affine, >=4 pairs -> least-squares homography.
    """
    arr = np.asarray(pairs, dtype=np.float64)
    if arr.ndim != 2 or arr.shape[1] != 4:
        raise ValueError(f"pairs must have shape (N, 4) of [x, y, u, v], got {arr.shape}")
    n = len(arr)
    if n < 2:
        raise ValueError(f"At least 2 point pairs are required, got {n}")
    if n == 2:
        return fit_similarity(arr, mirror=mirror)
    src = arr[:, 2:4]  # plane (u, v)
    dst = arr[:, 0:2]  # photo (x, y)
    if n == 3:
        A = np.column_stack([src, np.ones(3, dtype=np.float64)])
        if abs(np.linalg.det(A)) < 1e-12:
            raise ValueError("The 3 plane points are collinear; cannot fit affine transform")
        rx = np.linalg.solve(A, dst[:, 0])
        ry = np.linalg.solve(A, dst[:, 1])
        return np.vstack([rx, ry, [0.0, 0.0, 1.0]])

    # >= 4 pairs: normalized DLT least-squares homography
    src_n, Ts = _normalize_2d(src)
    dst_n, Td = _normalize_2d(dst)
    rows = []
    for (u, v), (x, y) in zip(src_n, dst_n):
        rows.append([u, v, 1.0, 0.0, 0.0, 0.0, -x * u, -x * v, -x])
        rows.append([0.0, 0.0, 0.0, u, v, 1.0, -y * u, -y * v, -y])
    _, _, vt = np.linalg.svd(np.asarray(rows, dtype=np.float64))
    Hn = vt[-1].reshape(3, 3)
    H = np.linalg.inv(Td) @ Hn @ Ts
    if abs(H[2, 2]) > 1e-12:
        H = H / H[2, 2]
    return H


def plane_to_photo(H: np.ndarray, uv: np.ndarray | Sequence[Sequence[float]]) -> np.ndarray:
    """Apply 3x3 matrix H: plane (u, v) -> photo (x, y)."""
    pts = np.asarray(uv, dtype=np.float64)
    single = pts.ndim == 1
    if single:
        pts = pts[None, :]
    hom = np.column_stack([pts, np.ones(len(pts), dtype=np.float64)])
    q = (H @ hom.T).T
    out = q[:, :2] / q[:, 2:3]
    return out[0] if single else out


def photo_to_plane(H: np.ndarray, xy: np.ndarray | Sequence[Sequence[float]]) -> np.ndarray:
    """Apply inverse of H: photo (x, y) -> plane (u, v)."""
    return plane_to_photo(np.linalg.inv(H), xy)


def reprojection_errors(H: np.ndarray, pairs: Sequence[Sequence[float]]) -> np.ndarray:
    """Per-pair Euclidean error (in photo pixels) between predicted and observed photo coordinates."""
    arr = np.asarray(pairs, dtype=np.float64)
    pred = plane_to_photo(H, arr[:, 2:4])
    return np.linalg.norm(pred - arr[:, 0:2], axis=1)


def draw_grid(
    image: Image.Image,
    window: Sequence[float],
    px_per_unit: float,
    *,
    unit: str = "%",
    step: float = 5.0,
    label_step: float = 10.0,
) -> Image.Image:
    """Overlay a coordinate grid on a rectified image (default unit: '%' of reference length)."""
    u0, u1, v0, v1 = [float(v) for v in window]
    out = image.copy()
    draw = ImageDraw.Draw(out, "RGBA")
    try:
        font = ImageFont.truetype("arial.ttf", 13)
    except OSError:
        font = ImageFont.load_default()
    suffix = "%" if unit == "%" else (f" {unit}" if unit else "")

    u_start = math.ceil(u0 / step) * step
    k = 0
    while True:
        u = u_start + k * step
        if u > u1 + 1e-9:
            break
        k += 1
        x = (u - u0) * px_per_unit
        major = abs((u / label_step) - round(u / label_step)) < 1e-6
        draw.line([x, 0, x, out.height], fill=(0, 255, 255, 160 if major else 65), width=1)
        if major:
            lbl = f"{u:g}{suffix}"
            draw.text((x + 2, 2), lbl, fill=(0, 255, 255, 255), font=font)
            draw.text((x + 2, max(2, out.height - 16)), lbl, fill=(0, 255, 255, 255), font=font)

    v_start = math.ceil(v0 / step) * step
    k = 0
    while True:
        v = v_start + k * step
        if v > v1 + 1e-9:
            break
        k += 1
        y = (v1 - v) * px_per_unit
        major = abs((v / label_step) - round(v / label_step)) < 1e-6
        draw.line([0, y, out.width, y], fill=(0, 255, 255, 160 if major else 65), width=1)
        if major:
            lbl = f"{v:g}{suffix}"
            draw.text((2, y + 1), lbl, fill=(0, 255, 255, 255), font=font)
            draw.text((max(2, out.width - 42), y + 1), lbl, fill=(0, 255, 255, 255), font=font)

    return out


def rectify(
    photo: str | Path | Image.Image | np.ndarray,
    pairs: Sequence[Sequence[float]],
    window: Sequence[float] | None = None,
    *,
    px_per_unit: float = 10.0,
    mirror: bool = False,
    rot90: int = 0,
    real_mm: float | None = None,
    unit: str | None = None,
    grid: bool = True,
    step: float | None = None,
    label_step: float | None = None,
    out: str | Path | None = None,
) -> tuple[Image.Image, dict[str, Any]]:
    """Rectify ``photo`` onto the plane defined by ``pairs`` and optionally overlay a grid.

    Default grid unit is ``"%"`` (percentage of a reference length, e.g. 100% = height).
    If ``real_mm`` is given (millimetres corresponding to 100% reference length), plane
    coordinates are scaled to millimetres and the grid switches to ``"mm"``. Passing
    ``unit="mm"`` directly uses the input plane coordinates as millimetres.
    """
    if isinstance(photo, Image.Image):
        img = photo.convert("RGB")
    elif isinstance(photo, np.ndarray):
        img = Image.fromarray(np.clip(photo, 0, 255).astype(np.uint8)).convert("RGB")
    else:
        img = Image.open(photo).convert("RGB")

    if rot90:
        img = img.rotate(90 * int(rot90), expand=True)

    arr = np.asarray(pairs, dtype=np.float64).copy()
    if real_mm is not None:
        if float(real_mm) <= 0:
            raise ValueError(f"real_mm must be > 0, got {real_mm}")
        scale_mm = float(real_mm) / 100.0
        arr[:, 2:4] *= scale_mm
        resolved_unit = "mm"
        if window is not None:
            window = [float(v) * scale_mm for v in window]
    else:
        resolved_unit = unit if unit is not None else "%"

    H = fit_transform(arr, mirror=mirror)
    errs = reprojection_errors(H, arr)

    if window is None:
        u_min, u_max = float(arr[:, 2].min()), float(arr[:, 2].max())
        v_min, v_max = float(arr[:, 3].min()), float(arr[:, 3].max())
        pad_u = max(1.0, 0.1 * (u_max - u_min))
        pad_v = max(1.0, 0.1 * (v_max - v_min))
        win = (u_min - pad_u, u_max + pad_u, v_min - pad_v, v_max + pad_v)
    else:
        win = tuple(float(v) for v in window)  # type: ignore[assignment]

    u0, u1, v0, v1 = win
    if u1 <= u0 or v1 <= v0:
        raise ValueError(f"Invalid window {win}: must satisfy u1 > u0 and v1 > v0")

    width = max(1, int(round((u1 - u0) * float(px_per_unit))))
    height = max(1, int(round((v1 - v0) * float(px_per_unit))))

    # Output pixel (i, j) -> plane (u0 + i/scale, v1 - j/scale) -> photo (x, y)
    to_plane = np.array(
        [[1.0 / float(px_per_unit), 0.0, u0], [0.0, -1.0 / float(px_per_unit), v1], [0.0, 0.0, 1.0]],
        dtype=np.float64,
    )
    M = H @ to_plane
    M = M / M[2, 2]
    rectified = img.transform(
        (width, height),
        Image.Transform.PERSPECTIVE,
        tuple(M.reshape(-1)[:8]),
        Image.Resampling.BICUBIC,
    )

    if grid:
        span = max(u1 - u0, v1 - v0)
        default_step = 5.0 if span <= 200 else 10.0
        st = float(step) if step is not None else default_step
        lb = float(label_step) if label_step is not None else st * 2.0
        result_img = draw_grid(rectified, win, float(px_per_unit), unit=resolved_unit, step=st, label_step=lb)
    else:
        result_img = rectified

    if out is not None:
        out_path = Path(out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        save_kwargs: dict[str, Any] = {}
        if out_path.suffix.lower() in (".jpg", ".jpeg"):
            save_kwargs["quality"] = 92
        result_img.save(out_path, **save_kwargs)

    mode = "similarity" if len(arr) == 2 else ("affine" if len(arr) == 3 else "homography")
    info = {
        "mode": mode,
        "unit": resolved_unit,
        "window": list(win),
        "px_per_unit": float(px_per_unit),
        "size": [width, height],
        "H": H.tolist(),
        "reproj_error_px": [round(float(e), 4) for e in errs],
        "max_error_px": round(float(errs.max()), 4),
    }
    return result_img, info


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="mechharness.vision rectify",
        description="Rectify a photo onto an orthographic plane (default grid unit: %)",
    )
    parser.add_argument("photo")
    parser.add_argument("spec_json", help="JSON with {'pairs': [[x,y,u,v],...], 'window': [u0,u1,v0,v1]}")
    parser.add_argument("out")
    parser.add_argument("--scale", type=float, default=10.0, help="Pixels per plane unit")
    parser.add_argument("--real-mm", type=float, default=None, help="Real mm for 100% reference length (enables mm grid)")
    parser.add_argument("--unit", default=None, help="Explicit unit label (default '%', or 'mm' with --real-mm)")
    parser.add_argument("--no-grid", action="store_true")
    parser.add_argument("--step", type=float, default=None)
    parser.add_argument("--label-step", type=float, default=None)
    args = parser.parse_args(argv)

    spec = json.loads(Path(args.spec_json).read_text(encoding="utf-8"))
    _, info = rectify(
        args.photo,
        spec["pairs"],
        window=spec.get("window"),
        px_per_unit=args.scale,
        mirror=bool(spec.get("mirror", False)),
        rot90=int(spec.get("rot90", 0)),
        real_mm=args.real_mm if args.real_mm is not None else spec.get("real_mm"),
        unit=args.unit or spec.get("unit"),
        grid=not args.no_grid,
        step=args.step,
        label_step=args.label_step,
        out=args.out,
    )
    print(f"RECTIFY {info['mode']} ({info['unit']}) max_err={info['max_error_px']}px -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
