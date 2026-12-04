"""Photo-reference registration, camera fitting and image comparison.

This module is intentionally small and self-contained.  It only reads source
images; every artifact is written under the caller-supplied ``output_dir``.
The public entry point is :func:`reference_action`.  Coordinate conventions
follow OpenCV/CV: image ``x`` points right, image ``y`` points down, camera
``z`` points forward.  Pixels are square and no lens distortion is modelled.

Nothing here claims to be a physical calibration.  The fitted camera is a
registration hypothesis whose quality is reported through reprojection
residuals on the supplied landmarks and, when supplied, held-out landmarks.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

REFERENCE_SCHEMA = "mechharness.reference/v1"
CAMERA_SCHEMA = "mechharness.camera/v1"
FIT_PAIRS_SCHEMA = "mechharness.reference.fit_pairs/v1"
COMPARE_SCHEMA = "mechharness.reference.compare/v1"

_EPS = 1e-12
_MIN_POINTS = 6


class ReferenceError(ValueError):
    """Invalid input or a failed reference operation."""


# ---------------------------------------------------------------------------
# Small file/JSON helpers
# ---------------------------------------------------------------------------


def _out_dir(output_dir: str | Path) -> Path:
    path = Path(output_dir).resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


def _abs(path: str | Path) -> Path:
    return Path(path).resolve()


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(Path(path).read_bytes())


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ReferenceError(f"cannot read JSON {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ReferenceError(f"{path} does not contain a JSON object")
    return data


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, allow_nan=False)


def _open_image(path: Path, normalize_exif: bool = True) -> Image.Image:
    try:
        image = Image.open(path)
        image.load()
    except Exception as exc:
        raise ReferenceError(f"cannot open image {path}: {exc}") from exc
    if normalize_exif:
        image = ImageOps.exif_transpose(image)
    return image


def _to_rgb(image: Image.Image) -> Image.Image:
    if image.mode == "RGBA":
        background = Image.new("RGBA", image.size, (255, 255, 255, 255))
        return Image.alpha_composite(background, image).convert("RGB")
    return image.convert("RGB")


def _overlay(reference: Image.Image, render: Image.Image) -> Image.Image:
    """Composite ``render`` over ``reference`` at half of its own alpha.

    Unlike :func:`Image.blend`, this leaves the reference pixel unchanged where
    the render pixel is transparent and mixes an opaque render pixel 50/50 with
    the reference.
    """
    base = reference.convert("RGBA")
    r, g, b, a = render.convert("RGBA").split()
    half = a.point(lambda value: int(round(value * 0.5)))
    foreground = Image.merge("RGBA", (r, g, b, half))
    return Image.alpha_composite(base, foreground)


def _verify_reference_lock(data: Optional[dict], image_path: Path) -> Tuple[Image.Image, str]:
    """Open a reference image and return it with its current SHA-256.

    When ``data`` is register() metadata the file is checked against the stored
    ``sha256``, ``width`` and ``height`` so a modified registered reference is
    rejected instead of silently reprocessed.
    """
    if not image_path.is_file():
        raise ReferenceError(f"reference image is not a file: {image_path}")
    current_sha = _sha256_file(image_path)
    image = _open_image(image_path, normalize_exif=True)
    if data is not None:
        stored_sha = data.get("sha256")
        if not isinstance(stored_sha, str) or stored_sha != current_sha:
            raise ReferenceError(
                f"registered reference image was modified: sha256 {current_sha} != stored {stored_sha}"
            )
        stored_width = _as_int(data.get("width"), "reference.width", minimum=1)
        stored_height = _as_int(data.get("height"), "reference.height", minimum=1)
        if (image.width, image.height) != (stored_width, stored_height):
            raise ReferenceError(
                f"registered reference image was modified: dimensions {image.width}x{image.height} "
                f"!= stored {stored_width}x{stored_height}"
            )
    return image, current_sha


def _reproducible_request(action: str, spec: dict) -> dict:
    """Keep a minimal, re-runnable description of what was requested."""
    request: dict[str, Any] = {"action": action}
    keys = {
        "register": ("image_path", "scale_note"),
        "fit": (
            "reference_path",
            "world_points",
            "image_points",
            "principal_px",
            "focal_px",
            "initial_camera",
            "holdout_world_points",
            "holdout_image_points",
        ),
        "compare": (
            "reference_path",
            "render_path",
            "reference_mask_path",
            "render_mask_path",
            "crop",
            "camera_path",
            "world_points",
            "image_points",
        ),
    }[action]
    path_keys = {
        "image_path",
        "reference_path",
        "render_path",
        "reference_mask_path",
        "render_mask_path",
        "camera_path",
    }
    for key in keys:
        if key in spec:
            value = spec[key]
            if key.endswith("_points"):
                value = _as_points(value, required=False)
                request[key] = None if value is None else value.tolist()
            elif key in path_keys:
                request[key] = str(_abs(value))
            else:
                request[key] = value
    return request


def _as_points(value: Any, required: bool = True, dim: Optional[int] = None) -> Optional[np.ndarray]:
    if value is None:
        if required:
            raise ReferenceError("point data is required")
        return None
    arr = np.asarray(value, dtype=float)
    if arr.ndim != 2 or (dim is not None and arr.shape[1] != dim):
        expected = "NxD" if dim is None else f"Nx{dim}"
        raise ReferenceError(f"points must be a {expected} array, got shape {arr.shape}")
    if arr.shape[0] == 0:
        raise ReferenceError("points must not be empty")
    if not np.all(np.isfinite(arr)):
        raise ReferenceError("points must be finite")
    return arr


def _as_vector(value: Any, size: int, where: str) -> np.ndarray:
    arr = np.asarray(value, dtype=float)
    if arr.shape != (size,):
        raise ReferenceError(f"{where} must be a {size}-vector, got {arr.shape!r}")
    if not np.all(np.isfinite(arr)):
        raise ReferenceError(f"{where} must be finite")
    return arr


def _as_int(value: Any, where: str, minimum: Optional[int] = None) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, np.integer)):
        raise ReferenceError(f"{where} must be an integer")
    result = int(value)
    if minimum is not None and result < minimum:
        raise ReferenceError(f"{where} must be >= {minimum}")
    return result


# ---------------------------------------------------------------------------
# register
# ---------------------------------------------------------------------------


def _register(spec: dict, out: Path) -> dict:
    if "image_path" not in spec:
        raise ReferenceError("register requires spec.image_path")
    source = _abs(spec["image_path"])
    if not source.is_file():
        raise ReferenceError(f"image_path is not a file: {source}")

    original_bytes = source.read_bytes()
    original_sha = _sha256_bytes(original_bytes)

    image = _open_image(source, normalize_exif=True)
    width, height = image.size
    if width <= 0 or height <= 0:
        raise ReferenceError(f"image has invalid dimensions {width}x{height}")

    reference_png = out / "reference.png"
    image.save(reference_png, format="PNG")
    normalized_sha = _sha256_file(reference_png)

    scale_note = spec.get("scale_note")
    if scale_note is not None and not isinstance(scale_note, str):
        raise ReferenceError("scale_note must be a string")
    scale_status = "unknown"
    if scale_note:
        scale_status = "noted"

    request = _reproducible_request("register", spec)
    reference_json = out / "reference.json"
    reference: dict[str, Any] = {
        "kind": "reference",
        "schema": REFERENCE_SCHEMA,
        "source_image_path": str(source),
        "reference_png": str(reference_png),
        "normalized_path": str(reference_png),
        "source_sha256": original_sha,
        "sha256": normalized_sha,
        "width": int(width),
        "height": int(height),
        "scale_status": scale_status,
        "scale_note": scale_note,
        "request": request,
    }
    _write_json(reference_json, reference)

    return {
        "action": "register",
        "status": "ok",
        "reference_path": str(reference_json),
        "reference_png": str(reference_png),
        "image_path": str(source),
        "source_sha256": original_sha,
        "sha256": normalized_sha,
        "width": int(width),
        "height": int(height),
        "scale_status": scale_status,
        "scale_note": scale_note,
        "request": request,
    }


# ---------------------------------------------------------------------------
# Camera model helpers
# ---------------------------------------------------------------------------


def _project(world: np.ndarray, R: np.ndarray, t: np.ndarray, focal: float, cx: float, cy: float) -> np.ndarray:
    """Project world points with a pinhole camera (square pixels)."""
    camera_points = world @ R.T + t
    depth = camera_points[:, 2]
    safe_depth = np.where(np.abs(depth) > _EPS, depth, np.copysign(_EPS, depth))
    proj = focal * camera_points[:, :2] / safe_depth[:, None] + np.array([cx, cy])
    return proj


def _rotation_vector_from_matrix(R: np.ndarray) -> np.ndarray:
    try:
        return Rotation.from_matrix(R).as_rotvec()
    except ValueError as exc:
        raise ReferenceError(f"invalid rotation matrix: {exc}") from exc


def _initial_vector(R: np.ndarray, t: np.ndarray, focal: float, focal_fixed: Optional[float]) -> np.ndarray:
    rv = _rotation_vector_from_matrix(R)
    if focal_fixed is None:
        return np.concatenate([rv, t, np.asarray([focal], dtype=float)])
    return np.concatenate([rv, t])


def _decompose_projection(P: np.ndarray, cx: float, cy: float) -> Tuple[np.ndarray, np.ndarray, float]:
    """Split a 3x4 DLT camera matrix into square-pixel ``R``, ``t``, focal."""

    def attempt(matrix: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray, float, float]:
        block = matrix[:, :3]
        scale = float(np.linalg.norm(block[2]))
        if scale <= _EPS:
            raise ReferenceError("degenerate DLT projection matrix")
        q = matrix / scale
        r3 = q[2, :3]
        r1_raw = q[0, :3] - cx * r3
        r2_raw = q[1, :3] - cy * r3
        focal = (float(np.linalg.norm(r1_raw)) + float(np.linalg.norm(r2_raw))) / 2.0
        if focal <= _EPS:
            raise ReferenceError("degenerate DLT focal length")
        r1 = r1_raw / focal
        r2 = r2_raw / focal
        r1 = r1 - np.dot(r1, r3) * r3
        n1 = float(np.linalg.norm(r1))
        if n1 <= _EPS:
            raise ReferenceError("degenerate DLT rotation")
        r1 /= n1
        r2 = r2 - np.dot(r2, r3) * r3 - np.dot(r2, r1) * r1
        n2 = float(np.linalg.norm(r2))
        if n2 <= _EPS:
            raise ReferenceError("degenerate DLT rotation")
        r2 /= n2
        det = float(np.linalg.det(np.stack([r1, r2, r3])))
        return q, r1, r2, r3, det, focal

    q, r1, r2, r3, det, focal = attempt(P)
    if det < 0.0:
        q, r1, r2, r3, det, focal = attempt(-P)
    r3 = np.cross(r1, r2)
    if float(np.linalg.norm(r3)) <= _EPS:
        raise ReferenceError("degenerate DLT rotation")
    R = np.stack([r1, r2, r3])
    K = np.array([[focal, 0.0, cx], [0.0, focal, cy], [0.0, 0.0, 1.0]], dtype=float)
    t = np.linalg.solve(K, q[:, 3])
    return R, t, focal


def _dlt_init(world: np.ndarray, image: np.ndarray, cx: float, cy: float) -> Tuple[np.ndarray, np.ndarray, float]:
    """Normalised DLT initialisation for an unknown square-pixel camera."""
    n = world.shape[0]

    world_centroid = world.mean(axis=0)
    world_centered = world - world_centroid
    world_mean_dist = float(np.mean(np.linalg.norm(world_centered, axis=1)))
    if world_mean_dist <= _EPS:
        raise ReferenceError("world points are degenerate")
    world_scale = np.sqrt(3.0) / world_mean_dist
    Tw = np.array(
        [
            [world_scale, 0.0, 0.0, -world_scale * world_centroid[0]],
            [0.0, world_scale, 0.0, -world_scale * world_centroid[1]],
            [0.0, 0.0, world_scale, -world_scale * world_centroid[2]],
            [0.0, 0.0, 0.0, 1.0],
        ]
    )

    image_centroid = image.mean(axis=0)
    image_centered = image - image_centroid
    image_mean_dist = float(np.mean(np.linalg.norm(image_centered, axis=1)))
    if image_mean_dist <= _EPS:
        raise ReferenceError("image points are degenerate")
    image_scale = np.sqrt(2.0) / image_mean_dist
    Ti = np.array(
        [
            [image_scale, 0.0, -image_scale * image_centroid[0]],
            [0.0, image_scale, -image_scale * image_centroid[1]],
            [0.0, 0.0, 1.0],
        ]
    )

    world_h = np.hstack([world, np.ones((n, 1))])
    image_h = np.hstack([image, np.ones((n, 1))])
    world_n = (Tw @ world_h.T).T
    image_n = (Ti @ image_h.T).T

    A = np.zeros((2 * n, 12), dtype=float)
    for i in range(n):
        X = world_n[i]
        u = float(image_n[i, 0])
        v = float(image_n[i, 1])
        A[2 * i] = [0, 0, 0, 0, -X[0], -X[1], -X[2], -X[3], v * X[0], v * X[1], v * X[2], v * X[3]]
        A[2 * i + 1] = [X[0], X[1], X[2], X[3], 0, 0, 0, 0, -u * X[0], -u * X[1], -u * X[2], -u * X[3]]

    _, _, Vt = np.linalg.svd(A)
    Pn = Vt[-1].reshape(3, 4)
    Ti_inv = np.linalg.inv(Ti)
    P = Ti_inv @ Pn @ Tw
    return _decompose_projection(P, cx, cy)


def _init_for_rotation(
    R: np.ndarray,
    world: np.ndarray,
    image: np.ndarray,
    cx: float,
    cy: float,
    focal_fixed: Optional[float],
) -> Tuple[np.ndarray, np.ndarray, float]:
    """Estimate ``t`` (and focal when unknown) for a fixed rotation guess."""
    n = world.shape[0]
    rotated = world @ R.T
    u = image[:, 0]
    v = image[:, 1]

    if focal_fixed is None:
        A = np.zeros((2 * n, 4), dtype=float)
        b = np.zeros(2 * n, dtype=float)
        A[0::2, 0] = rotated[:, 0]
        A[0::2, 1] = 1.0
        A[0::2, 3] = -(u - cx)
        b[0::2] = (u - cx) * rotated[:, 2]
        A[1::2, 0] = rotated[:, 1]
        A[1::2, 2] = 1.0
        A[1::2, 3] = -(v - cy)
        b[1::2] = (v - cy) * rotated[:, 2]
        sol, _, _, _ = np.linalg.lstsq(A, b, rcond=None)
        focal = float(sol[0])
        if focal <= _EPS or not np.isfinite(focal):
            raise ReferenceError("rotation initialiser produced a non-positive focal length")
        tx = float(sol[1]) / focal
        ty = float(sol[2]) / focal
        t = np.array([tx, ty, float(sol[3])], dtype=float)
    else:
        A = np.zeros((2 * n, 3), dtype=float)
        b = np.zeros(2 * n, dtype=float)
        A[0::2, 0] = focal_fixed
        A[0::2, 2] = -(u - cx)
        b[0::2] = (u - cx) * rotated[:, 2] - focal_fixed * rotated[:, 0]
        A[1::2, 1] = focal_fixed
        A[1::2, 2] = -(v - cy)
        b[1::2] = (v - cy) * rotated[:, 2] - focal_fixed * rotated[:, 1]
        t, _, _, _ = np.linalg.lstsq(A, b, rcond=None)
        focal = focal_fixed

    if not np.all(np.isfinite(t)):
        raise ReferenceError("rotation initialiser produced non-finite translation")
    return R, t, focal


def _fallback_rotations() -> List[np.ndarray]:
    euler = [(0.0, 0.0, 0.0), (30.0, 0.0, 0.0), (0.0, 30.0, 0.0), (0.0, 0.0, 30.0), (60.0, -20.0, 10.0)]
    return [Rotation.from_euler("xyz", angles, degrees=True).as_matrix() for angles in euler]


def _guess_focal(image: np.ndarray, width: float) -> float:
    spread = float(np.max(np.linalg.norm(image - image.mean(axis=0), axis=1)))
    return max(width, float(np.max(np.abs(image))) / 2.0, spread + 1.0)


# ---------------------------------------------------------------------------
# fit
# ---------------------------------------------------------------------------


def _load_reference_json(reference_path: str | Path) -> Tuple[dict, Path]:
    path = _abs(reference_path)
    data = _read_json(path)
    if data.get("kind") != "reference":
        raise ReferenceError(f"{path} is not a register() reference.json")
    image_path = data.get("reference_png") or data.get("normalized_path") or data.get("image_path")
    if not image_path:
        raise ReferenceError(f"{path} has no reference image path")
    return data, _abs(image_path)


def _validate_world_and_image(world: np.ndarray, image: np.ndarray) -> None:
    if world.shape[0] != image.shape[0]:
        raise ReferenceError(
            f"world_points and image_points must have the same length, got {world.shape[0]} and {image.shape[0]}"
        )
    if world.shape[0] < _MIN_POINTS:
        raise ReferenceError(f"at least {_MIN_POINTS} paired landmarks are required")
    if np.linalg.matrix_rank(world - world.mean(axis=0)) < 3:
        raise ReferenceError("world_points are coplanar or collinear; a unique camera fit requires non-coplanar points")
    if np.linalg.matrix_rank(image - image.mean(axis=0)) < 2:
        raise ReferenceError("image_points are collinear or identical")


def _parse_initial_camera(
    value: Any,
    focal_fixed: Optional[float],
    fallback_focal: float,
) -> np.ndarray:
    if not isinstance(value, dict):
        raise ReferenceError("initial_camera must be a dict")
    if "rotation_vector" not in value or "translation" not in value:
        raise ReferenceError("initial_camera requires rotation_vector and translation")
    rv = _as_vector(value["rotation_vector"], 3, "initial_camera.rotation_vector")
    t = _as_vector(value["translation"], 3, "initial_camera.translation")
    focal = value.get("focal_px")
    if focal_fixed is not None:
        focal_eff = float(focal_fixed)
    elif focal is not None:
        focal_eff = float(focal)
        if focal_eff <= 0 or not np.isfinite(focal_eff):
            raise ReferenceError("initial_camera.focal_px must be positive and finite")
    else:
        focal_eff = fallback_focal
    return np.concatenate([rv, t]) if focal_fixed is not None else np.concatenate([rv, t, [focal_eff]])


def _make_residual(
    world: np.ndarray,
    image: np.ndarray,
    cx: float,
    cy: float,
    focal_fixed: Optional[float],
):
    def residual(params: np.ndarray) -> np.ndarray:
        rv = params[:3]
        t = params[3:6]
        focal = focal_fixed if focal_fixed is not None else params[6]
        R = Rotation.from_rotvec(rv).as_matrix()
        projected = _project(world, R, t, float(focal), cx, cy)
        return (projected - image).ravel()

    return residual


def _optimize_camera(
    world: np.ndarray,
    image: np.ndarray,
    cx: float,
    cy: float,
    x0: np.ndarray,
    focal_fixed: Optional[float],
    max_nfev: int,
):
    residual = _make_residual(world, image, cx, cy, focal_fixed)
    lower = np.full(x0.shape, -np.inf, dtype=float)
    upper = np.full(x0.shape, np.inf, dtype=float)
    if focal_fixed is None:
        lower[6] = 1e-6
        upper[6] = np.inf
    return least_squares(
        residual,
        x0,
        method="trf",
        max_nfev=max_nfev,
        x_scale="jac",
        bounds=(lower, upper),
        xtol=1e-12,
        ftol=1e-12,
        gtol=1e-12,
    )


def _result_camera(result, focal_fixed: Optional[float]) -> Tuple[np.ndarray, np.ndarray, float]:
    rv = result.x[:3]
    t = result.x[3:6]
    focal = focal_fixed if focal_fixed is not None else float(result.x[6])
    R = Rotation.from_rotvec(rv).as_matrix()
    return R, t, focal


def _residual_stats(projected: np.ndarray, image: np.ndarray) -> Tuple[float, float, np.ndarray, np.ndarray]:
    delta = projected - image
    per_point = np.linalg.norm(delta, axis=1)
    rms = float(np.sqrt(np.mean(per_point ** 2)))
    max_res = float(np.max(per_point)) if per_point.size else 0.0
    return rms, max_res, per_point, delta


def _valid_camera(R: np.ndarray, t: np.ndarray, focal: float, world: np.ndarray) -> str | None:
    if not np.all(np.isfinite(R)) or not np.all(np.isfinite(t)) or not np.isfinite(focal):
        return "non-finite camera parameters"
    if focal <= 0:
        return "non-positive focal length"
    if abs(float(np.linalg.det(R)) - 1.0) > 1e-4:
        return "world_to_camera_R is not a proper rotation"
    depth = (world @ R.T + t)[:, 2]
    if np.any(depth <= 1e-9):
        return "camera places one or more landmarks behind the image plane"
    return None


def _fit_camera(
    world: np.ndarray,
    image: np.ndarray,
    cx: float,
    cy: float,
    width: float,
    focal_fixed: Optional[float],
    initial_camera: Any,
) -> Tuple[np.ndarray, np.ndarray, float, str, dict]:
    """Fit a pinhole camera from landmark pairs with DLT + fallback starts."""
    _validate_world_and_image(world, image)

    dlt = None
    dlt_error: Optional[str] = None
    try:
        dlt = _dlt_init(world, image, cx, cy)
    except ReferenceError as exc:
        dlt_error = str(exc)

    fallback_focal: float
    if focal_fixed is not None:
        fallback_focal = float(focal_fixed)
    elif dlt is not None:
        fallback_focal = float(dlt[2])
    else:
        fallback_focal = _guess_focal(image, width)

    candidates: List[Tuple[np.ndarray, str]] = []
    if initial_camera is not None:
        candidates.append((_parse_initial_camera(initial_camera, focal_fixed, fallback_focal), "initial_camera"))
    if dlt is not None:
        R, t, focal = dlt
        candidates.append((_initial_vector(R, t, focal, focal_fixed), "dlt"))
    for index, R in enumerate(_fallback_rotations()):
        try:
            Rf, t, focal = _init_for_rotation(R, world, image, cx, cy, focal_fixed)
            candidates.append((_initial_vector(Rf, t, focal, focal_fixed), f"rotation-{index}"))
        except ReferenceError:
            continue

    best: Optional[Tuple[np.ndarray, np.ndarray, float, str, float, dict]] = None
    errors: List[str] = []
    for x0, label in candidates:
        try:
            result = _optimize_camera(world, image, cx, cy, x0, focal_fixed, max_nfev=2000)
            R, t, focal = _result_camera(result, focal_fixed)
            invalid = _valid_camera(R, t, focal, world)
            if invalid is not None:
                errors.append(f"{label}: {invalid}")
                continue
            projected = _project(world, R, t, focal, cx, cy)
            if not np.all(np.isfinite(projected)):
                errors.append(f"{label}: non-finite projection")
                continue
            rms, max_res, _, _ = _residual_stats(projected, image)
            if not np.isfinite(rms):
                errors.append(f"{label}: non-finite residual")
                continue
            if best is None or rms < best[4]:
                stats = {
                    "rms_residual_px": rms,
                    "max_residual_px": max_res,
                    "optimizer_success": bool(result.success),
                    "optimizer_message": str(result.message),
                    "n_function_evals": int(result.nfev),
                }
                best = (R, t, focal, label, rms, stats)
        except (ReferenceError, ValueError, np.linalg.LinAlgError):
            errors.append(f"{label}: optimisation failed")

    if best is None:
        detail = "; ".join(errors) if errors else (dlt_error or "no usable initialisation")
        raise ReferenceError(f"camera fit failed: {detail}")

    R, t, focal, label, rms, stats = best
    if not stats["optimizer_success"]:
        # A converged, in-front solution may still be reported as unsuccessful
        # only when max_nfev was hit; keep that fact visible to the caller.
        stats["optimizer_warning"] = "least_squares did not report convergence"
    return R, t, focal, label, stats


def _draw_landmarks(
    image_path: Path,
    output_path: Path,
    fit_image: Optional[np.ndarray],
    fit_projected: Optional[np.ndarray],
    holdout_image: Optional[np.ndarray] = None,
    holdout_projected: Optional[np.ndarray] = None,
) -> None:
    image = _to_rgb(_open_image(image_path, normalize_exif=True))
    draw = ImageDraw.Draw(image)
    radius = max(2, int(round(min(image.size) / 120.0)))
    font = ImageFont.load_default()

    def mark(points, projected, image_color, proj_color):
        if points is None:
            return
        for index, (obs, proj) in enumerate(zip(points, projected)):
            ox, oy = int(round(float(obs[0]))), int(round(float(obs[1])))
            px, py = int(round(float(proj[0]))), int(round(float(proj[1])))
            draw.line([(ox, oy), (px, py)], fill=proj_color, width=max(1, radius // 3))
            draw.ellipse([ox - radius, oy - radius, ox + radius, oy + radius], outline=image_color, width=max(1, radius // 3))
            draw.ellipse([px - radius, py - radius, px + radius, py + radius], outline=proj_color, width=max(1, radius // 3))
            draw.text((ox + radius, oy + radius), str(index), fill=image_color, font=font)

    mark(fit_image, fit_projected, (30, 90, 220), (20, 180, 80))
    mark(holdout_image, holdout_projected, (240, 140, 20), (180, 60, 200))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(output_path, format="PNG")


def _fit(spec: dict, out: Path) -> dict:
    if "reference_path" not in spec:
        raise ReferenceError("fit requires spec.reference_path")
    reference, reference_image = _load_reference_json(spec["reference_path"])
    reference_im, reference_sha256 = _verify_reference_lock(reference, reference_image)
    width, height = reference_im.size

    world = _as_points(spec.get("world_points"), required=True, dim=3)
    image = _as_points(spec.get("image_points"), required=True, dim=2)

    principal = spec.get("principal_px")
    if principal is None:
        cx, cy = float(width / 2.0), float(height / 2.0)
    else:
        principal_vec = _as_vector(principal, 2, "principal_px")
        cx, cy = float(principal_vec[0]), float(principal_vec[1])

    focal_fixed = spec.get("focal_px")
    if focal_fixed is not None:
        focal_fixed = float(focal_fixed)
        if focal_fixed <= 0 or not np.isfinite(focal_fixed):
            raise ReferenceError("focal_px must be positive and finite")

    R, t, focal, init_label, stats = _fit_camera(
        world, image, cx, cy, float(width), focal_fixed, spec.get("initial_camera")
    )

    projected = _project(world, R, t, focal, cx, cy)
    rms, max_res, per_point, delta = _residual_stats(projected, image)

    holdout_world = _as_points(spec.get("holdout_world_points"), required=False, dim=3)
    holdout_image = _as_points(spec.get("holdout_image_points"), required=False, dim=2)
    if (holdout_world is None) != (holdout_image is None):
        raise ReferenceError("holdout_world_points and holdout_image_points must be supplied together")
    holdout: Optional[dict] = None
    holdout_projected = None
    if holdout_world is not None:
        if holdout_world.shape[0] != holdout_image.shape[0]:
            raise ReferenceError("holdout point counts do not match")
        holdout_projected = _project(holdout_world, R, t, focal, cx, cy)
        holdout_rms, holdout_max, holdout_per_point, holdout_delta = _residual_stats(
            holdout_projected, holdout_image
        )
        holdout = {
            "n_points": int(holdout_world.shape[0]),
            "rms_residual_px": holdout_rms,
            "max_residual_px": holdout_max,
            "per_point_residuals_px": holdout_per_point.tolist(),
        }

    camera_json = out / "camera.json"
    fit_pairs_path = out / "fit_pairs.json"
    landmarks_path = out / "landmarks.png"

    fit_pairs: dict[str, Any] = {
        "schema": FIT_PAIRS_SCHEMA,
        "world_points": world.tolist(),
        "image_points": image.tolist(),
        "projected_points": projected.tolist(),
        "per_point_residuals_px": per_point.tolist(),
        "residuals_xy": delta.tolist(),
    }
    if holdout is not None:
        holdout_pairs_path = out / "holdout_pairs.json"
        fit_pairs["holdout"] = {
            "world_points": holdout_world.tolist(),
            "image_points": holdout_image.tolist(),
            "projected_points": holdout_projected.tolist(),
            "per_point_residuals_px": holdout["per_point_residuals_px"],
            "residuals_xy": holdout_delta.tolist(),
        }
        _write_json(holdout_pairs_path, fit_pairs["holdout"])
    _write_json(fit_pairs_path, fit_pairs)

    _draw_landmarks(
        reference_image,
        landmarks_path,
        image,
        projected,
        holdout_image,
        holdout_projected,
    )

    camera: dict[str, Any] = {
        "kind": "pinhole",
        "schema": CAMERA_SCHEMA,
        "width": width,
        "height": height,
        "focal_px": float(focal),
        "principal_px": [cx, cy],
        "world_to_camera_R": R.tolist(),
        "world_to_camera_t": t.tolist(),
        "coordinate_convention": {
            "image_x": "right",
            "image_y": "down",
            "camera_z": "forward",
            "pixels": "square",
            "lens_distortion": "none",
        },
        "scale_status": "unknown",
        "scale_note": "camera pose and world coordinates are determined only up to an unknown scene scale",
        "provenance": {
            "reference_path": str(_abs(spec["reference_path"])),
            "reference_sha256": reference_sha256,
            "initialized_by": init_label,
        },
        "fit": {
            "method": "scipy.optimize.least_squares",
            "n_points": int(world.shape[0]),
            "rms_residual_px": rms,
            "max_residual_px": max_res,
            "optimizer_success": stats["optimizer_success"],
            "optimizer_message": stats.get("optimizer_message", ""),
            "optimizer_warning": stats.get("optimizer_warning"),
            "focal_optimized": focal_fixed is None,
            "fixed_focal_px": focal_fixed,
            "holdout": holdout,
        },
        "landmarks_png": str(landmarks_path),
        "fit_pairs_path": str(fit_pairs_path),
        "request": _reproducible_request("fit", spec),
    }
    _write_json(camera_json, camera)

    compact_request: dict[str, Any] = {
        "action": "fit",
        "reference_path": str(_abs(spec["reference_path"])),
        "n_world_points": int(world.shape[0]),
        "n_image_points": int(image.shape[0]),
    }
    for key in ("principal_px", "focal_px", "initial_camera"):
        if key in spec:
            compact_request[key] = spec[key]
    if holdout_world is not None:
        compact_request["n_holdout_world_points"] = int(holdout_world.shape[0])
        compact_request["n_holdout_image_points"] = int(holdout_image.shape[0])

    result: dict[str, Any] = {
        "action": "fit",
        "status": "ok",
        "camera_path": str(camera_json),
        "reference_path": str(_abs(spec["reference_path"])),
        "reference_sha256": reference_sha256,
        "landmarks_png": str(landmarks_path),
        "fit_pairs_path": str(fit_pairs_path),
        "width": width,
        "height": height,
        "focal_px": float(focal),
        "principal_px": [cx, cy],
        "world_to_camera_R": R.tolist(),
        "world_to_camera_t": t.tolist(),
        "n_points": int(world.shape[0]),
        "rms_residual_px": rms,
        "max_residual_px": max_res,
        "optimizer_success": bool(stats["optimizer_success"]),
        "initialized_by": init_label,
        "scale_status": "unknown",
        "holdout": holdout,
        "request": compact_request,
    }
    return result


# ---------------------------------------------------------------------------
# compare
# ---------------------------------------------------------------------------


def _resolve_reference_image(path: str | Path) -> Tuple[Optional[dict], Path]:
    p = _abs(path)
    if not p.is_file():
        raise ReferenceError(f"image path is not a file: {p}")
    if p.suffix.lower() == ".json":
        data = _read_json(p)
        if data.get("kind") == "reference":
            image_path = data.get("reference_png") or data.get("normalized_path") or data.get("image_path")
            if not image_path:
                raise ReferenceError(f"{p} has no reference image path")
            return data, _abs(image_path)
    return None, p


def _parse_crop(value: Any, width: int, height: int) -> Optional[Tuple[int, int, int, int]]:
    if value is None:
        return None
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        raise ReferenceError("crop must be [x, y, width, height]")
    x = _as_int(value[0], "crop.x", minimum=0)
    y = _as_int(value[1], "crop.y", minimum=0)
    w = _as_int(value[2], "crop.width", minimum=1)
    h = _as_int(value[3], "crop.height", minimum=1)
    if x + w > width or y + h > height:
        raise ReferenceError(
            f"crop region ({x},{y},{w},{h}) exceeds image dimensions {width}x{height}"
        )
    return x, y, w, h


def _projection_camera(camera: dict, width: int, height: int) -> Tuple[np.ndarray, np.ndarray, float, float, float]:
    """Validate a saved pinhole camera for landmark projection in compare."""
    for field in ("width", "height"):
        if field not in camera:
            raise ReferenceError(f"camera_path is missing required field {field}")
    cam_width = _as_int(camera["width"], "camera.width", minimum=1)
    cam_height = _as_int(camera["height"], "camera.height", minimum=1)
    if (cam_width, cam_height) != (width, height):
        raise ReferenceError(
            f"camera dimensions {cam_width}x{cam_height} do not match reference image {width}x{height}"
        )
    try:
        R = np.asarray(camera["world_to_camera_R"], dtype=float)
        t = np.asarray(camera["world_to_camera_t"], dtype=float)
        focal = float(camera["focal_px"])
        principal = np.asarray(camera["principal_px"], dtype=float)
    except (KeyError, TypeError, ValueError) as exc:
        raise ReferenceError(f"camera_path is missing camera fields: {exc}") from exc
    if R.shape != (3, 3):
        raise ReferenceError(f"camera.world_to_camera_R must be a 3x3 matrix, got shape {R.shape}")
    if t.shape != (3,):
        raise ReferenceError(f"camera.world_to_camera_t must be a 3-vector, got shape {t.shape}")
    if principal.shape != (2,):
        raise ReferenceError(f"camera.principal_px must be a 2-vector, got shape {principal.shape}")
    if not np.all(np.isfinite(R)) or not np.all(np.isfinite(t)):
        raise ReferenceError("camera.world_to_camera_R/t must be finite")
    if not np.isfinite(focal) or focal <= 0.0:
        raise ReferenceError("camera.focal_px must be positive and finite")
    if not np.all(np.isfinite(principal)):
        raise ReferenceError("camera.principal_px must be finite")
    return R, t, focal, float(principal[0]), float(principal[1])


def _mask_foreground(path: Path, width: int, height: int) -> np.ndarray:
    mask = _open_image(path, normalize_exif=True).convert("L")
    if (mask.width, mask.height) != (width, height):
        raise ReferenceError(
            f"mask {path} has dimensions {mask.width}x{mask.height}, expected {width}x{height}"
        )
    foreground = np.asarray(mask) > 127
    if not np.any(foreground):
        raise ReferenceError(f"mask {path} is empty")
    return foreground


def _mask_iou(reference_mask: np.ndarray, render_mask: np.ndarray) -> float:
    intersection = np.logical_and(reference_mask, render_mask)
    union = np.logical_or(reference_mask, render_mask)
    union_count = int(np.count_nonzero(union))
    if union_count == 0:
        return 0.0
    return float(np.count_nonzero(intersection)) / float(union_count)


def _compare(spec: dict, out: Path) -> dict:
    for key in ("reference_path", "render_path"):
        if key not in spec:
            raise ReferenceError(f"compare requires spec.{key}")

    reference_data, reference_image_path = _resolve_reference_image(spec["reference_path"])
    render_path = _abs(spec["render_path"])
    if not render_path.is_file():
        raise ReferenceError(f"render_path is not a file: {render_path}")

    reference, reference_sha256 = _verify_reference_lock(reference_data, reference_image_path)
    render = _open_image(render_path, normalize_exif=True)
    width, height = reference.size
    if (render.width, render.height) != (width, height):
        raise ReferenceError(
            f"reference and render dimensions differ: {width}x{height} vs {render.width}x{render.height}"
        )

    reference_rgb = _to_rgb(reference)
    render_rgb = _to_rgb(render)

    side_by_side = Image.new("RGB", (width * 2, height), (255, 255, 255))
    side_by_side.paste(reference_rgb, (0, 0))
    side_by_side.paste(render_rgb, (width, 0))
    side_by_side_path = out / "side_by_side.png"
    side_by_side.save(side_by_side_path, format="PNG")

    overlay = _overlay(reference, render)
    overlay_path = out / "overlay.png"
    overlay.save(overlay_path, format="PNG")

    crop = _parse_crop(spec.get("crop"), width, height)
    crop_side_by_side_path: Optional[Path] = None
    crop_overlay_path: Optional[Path] = None
    if crop is not None:
        x, y, cw, ch = crop
        box = (x, y, x + cw, y + ch)
        crop_side = Image.new("RGB", (cw * 2, ch), (255, 255, 255))
        crop_side.paste(reference_rgb.crop(box), (0, 0))
        crop_side.paste(render_rgb.crop(box), (cw, 0))
        crop_side_by_side_path = out / "crop_side_by_side.png"
        crop_side.save(crop_side_by_side_path, format="PNG")

        crop_overlay = _overlay(reference.crop(box), render.crop(box))
        crop_overlay_path = out / "crop_overlay.png"
        crop_overlay.save(crop_overlay_path, format="PNG")

    mask_iou: Optional[float] = None
    reference_mask_path = spec.get("reference_mask_path")
    render_mask_path = spec.get("render_mask_path")
    if (reference_mask_path is None) != (render_mask_path is None):
        raise ReferenceError("reference_mask_path and render_mask_path must be supplied together")
    if reference_mask_path is not None and render_mask_path is not None:
        ref_mask = _mask_foreground(_abs(reference_mask_path), width, height)
        ren_mask = _mask_foreground(_abs(render_mask_path), width, height)
        mask_iou = _mask_iou(ref_mask, ren_mask)

    camera_path = spec.get("camera_path")
    camera_sha256: Optional[str] = None
    if camera_path is not None:
        camera_file = _abs(camera_path)
        if not camera_file.is_file():
            raise ReferenceError(f"camera_path is not a file: {camera_file}")
        camera_sha256 = _sha256_file(camera_file)

    landmark_projection: Optional[dict] = None
    landmarks_png: Optional[Path] = None
    world = _as_points(spec.get("world_points"), required=False, dim=3)
    image = _as_points(spec.get("image_points"), required=False, dim=2)
    if (world is None) != (image is None):
        raise ReferenceError("world_points and image_points must be supplied together")
    if world is not None:
        if camera_path is None:
            raise ReferenceError("landmark projection in compare requires spec.camera_path")
        camera = _read_json(_abs(camera_path))
        R, t, focal, cam_cx, cam_cy = _projection_camera(camera, width, height)
        if world.shape[0] != image.shape[0]:
            raise ReferenceError("world_points and image_points must have the same length")
        depth = (world @ R.T + t)[:, 2]
        if np.any(depth <= 1e-9):
            raise ReferenceError("camera places one or more landmarks behind the image plane")
        projected = _project(world, R, t, focal, cam_cx, cam_cy)
        rms, max_res, per_point, delta = _residual_stats(projected, image)
        landmark_projection = {
            "n_points": int(world.shape[0]),
            "rms_residual_px": rms,
            "max_residual_px": max_res,
            "per_point_residuals_px": per_point.tolist(),
        }
        landmarks_png = out / "compare_landmarks.png"
        _draw_landmarks(reference_image_path, landmarks_png, image, projected)
        _write_json(
            out / "compare_landmarks.json",
            {
                "schema": FIT_PAIRS_SCHEMA,
                "world_points": world.tolist(),
                "image_points": image.tolist(),
                "projected_points": projected.tolist(),
                "per_point_residuals_px": per_point.tolist(),
                "residuals_xy": delta.tolist(),
            },
        )

    pixel_mae = float(np.mean(np.abs(np.asarray(reference_rgb, dtype=float) - np.asarray(render_rgb, dtype=float))))

    compact_request: dict[str, Any] = {
        "action": "compare",
        "reference_path": str(_abs(spec["reference_path"])),
        "render_path": str(render_path),
    }
    for key in ("reference_mask_path", "render_mask_path", "crop", "camera_path"):
        if key in spec:
            compact_request[key] = spec[key]
    if world is not None:
        compact_request["n_world_points"] = int(world.shape[0])
        compact_request["n_image_points"] = int(image.shape[0])

    report: dict[str, Any] = {
        "action": "compare",
        "status": "ok",
        "reference_path": str(_abs(spec["reference_path"])),
        "render_path": str(render_path),
        "reference_sha256": reference_sha256,
        "render_sha256": _sha256_file(render_path),
        "width": width,
        "height": height,
        "side_by_side_path": str(side_by_side_path),
        "overlay_path": str(overlay_path),
        "crop": list(crop) if crop else None,
        "crop_side_by_side_path": str(crop_side_by_side_path) if crop_side_by_side_path else None,
        "crop_overlay_path": str(crop_overlay_path) if crop_overlay_path else None,
        "mask_iou": mask_iou,
        "photometric": {
            "pixel_mae": pixel_mae,
            "shape_accuracy": "not_established" if mask_iou is None else "silhouette_iou_only",
        },
        "camera_path": str(_abs(camera_path)) if camera_path else None,
        "camera_sha256": camera_sha256,
        "landmarks": landmark_projection,
        "compare_landmarks_png": str(landmarks_png) if landmarks_png else None,
        "compare_landmarks_json": str(out / "compare_landmarks.json") if landmark_projection else None,
        "request": compact_request,
    }
    # The on-disk report keeps the full, re-runnable request (including point
    # arrays); the returned report stays compact and path-oriented.
    _write_json(out / "compare.json", {**report, "request": _reproducible_request("compare", spec)})
    return report


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def reference_action(action: str, spec: dict, output_dir: str | Path) -> dict:
    """Run a photo-reference action and return a compact JSON-serialisable report.

    Actions:
      * ``register`` -- normalise EXIF orientation into ``reference.png`` and
        record the original/normalised SHA-256 and pixel dimensions.
      * ``fit`` -- fit a square-pixel pinhole camera to paired world/image
        landmarks using ``scipy.optimize.least_squares`` with a DLT or
        multi-start initialisation.
      * ``compare`` -- produce side-by-side and overlay frames, optional
        silhouette IoU and optional landmark projection under a saved camera.

    All artifacts and complete data are written to ``output_dir``; source
    images are never modified.
    """
    if not isinstance(spec, dict):
        raise ReferenceError("spec must be a dict")
    if not isinstance(action, str):
        raise ReferenceError("action must be a string")
    out = _out_dir(output_dir)
    if action == "register":
        return _register(spec, out)
    if action == "fit":
        return _fit(spec, out)
    if action == "compare":
        return _compare(spec, out)
    raise ReferenceError(f"unknown action {action!r}; expected register, fit or compare")
