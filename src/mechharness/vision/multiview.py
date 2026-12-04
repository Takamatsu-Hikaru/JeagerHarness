"""Multi-view geometry: pinhole camera model, triangulation, and pycolmap SfM wrapper.

CLI::

    python -m mechharness.vision multiview triangulate <cameras.json> <obs.json> [out.json]
    python -m mechharness.vision multiview sfm <images_dir> <out_dir> [--sequential]
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from scipy.optimize import least_squares


@dataclass(frozen=True)
class PinholeCamera:
    """Standard pinhole camera: ``X_cam = R @ X_world + t``, ``[u, v, 1] ~ K @ X_cam``."""

    K: np.ndarray
    R: np.ndarray
    t: np.ndarray
    size: tuple[int, int] | None = None
    name: str = ""

    def __post_init__(self) -> None:
        K = np.asarray(self.K, dtype=np.float64)
        R = np.asarray(self.R, dtype=np.float64)
        t = np.asarray(self.t, dtype=np.float64).reshape(3)
        if K.shape != (3, 3):
            raise ValueError(f"K must have shape (3, 3), got {K.shape}")
        if R.shape != (3, 3):
            raise ValueError(f"R must have shape (3, 3), got {R.shape}")
        object.__setattr__(self, "K", K)
        object.__setattr__(self, "R", R)
        object.__setattr__(self, "t", t)
        if self.size is not None:
            object.__setattr__(self, "size", (int(self.size[0]), int(self.size[1])))

    @property
    def center(self) -> np.ndarray:
        """Camera optical centre in world coordinates: ``-R^T @ t``."""
        return -(self.R.T @ self.t)

    @property
    def P(self) -> np.ndarray:
        """3x4 projection matrix ``K @ [R | t]``."""
        return self.K @ np.hstack([self.R, self.t.reshape(3, 1)])

    def project(self, pts: np.ndarray | Sequence[float]) -> tuple[np.ndarray, np.ndarray]:
        """Project 3D world point(s) ``(..., 3)`` -> ``(pixels (..., 2), depth (...))``."""
        arr = np.asarray(pts, dtype=np.float64)
        single = arr.ndim == 1
        if single:
            arr = arr[None, :]
        if arr.shape[-1] != 3:
            raise ValueError(f"Expected points of shape (..., 3), got {arr.shape}")
        flat = arr.reshape(-1, 3)
        cam = flat @ self.R.T + self.t[None, :]
        depth = cam[:, 2]
        proj = cam @ self.K.T
        denom = np.where(np.abs(proj[:, 2:3]) > 1e-12, proj[:, 2:3], 1e-12)
        uv = proj[:, :2] / denom
        out_uv = uv.reshape(*arr.shape[:-1], 2)
        out_d = depth.reshape(arr.shape[:-1])
        if single:
            return out_uv[0], float(out_d[0])  # type: ignore[return-value]
        return out_uv, out_d

    def unproject(self, pixels: np.ndarray | Sequence[float], depth: float | np.ndarray) -> np.ndarray:
        """Unproject pixel(s) ``(..., 2)`` at camera-Z ``depth`` (> 0) to 3D world point(s)."""
        px = np.asarray(pixels, dtype=np.float64)
        single = px.ndim == 1
        if single:
            px = px[None, :]
        d = np.asarray(depth, dtype=np.float64)
        if np.any(d <= 0):
            raise ValueError("unproject depth must be > 0")
        flat_px = px.reshape(-1, 2)
        d_flat = np.broadcast_to(d, (len(flat_px),)).reshape(-1, 1)
        hom = np.column_stack([flat_px, np.ones(len(flat_px), dtype=np.float64)])
        rays_cam = (np.linalg.inv(self.K) @ hom.T).T
        pts_cam = rays_cam * d_flat
        pts_world = (pts_cam - self.t[None, :]) @ self.R
        out = pts_world.reshape(*px.shape[:-1], 3)
        return out[0] if single else out

    def ray(self, pixel: Sequence[float]) -> tuple[np.ndarray, np.ndarray]:
        """Return ``(origin, unit_direction)`` in world coordinates for a single image pixel."""
        p1 = self.unproject(pixel, 1.0)
        origin = self.center
        direction = p1 - origin
        return origin, direction / (np.linalg.norm(direction) + 1e-12)

    @classmethod
    def from_look_at(
        cls,
        position: Sequence[float],
        target: Sequence[float],
        focal_px: float,
        size: tuple[int, int],
        *,
        up: Sequence[float] = (0.0, 0.0, 1.0),
        name: str = "",
    ) -> PinholeCamera:
        """Construct a pinhole camera at ``position`` looking at ``target`` (+Z forward, +X right, +Y down)."""
        pos = np.asarray(position, dtype=np.float64).reshape(3)
        tgt = np.asarray(target, dtype=np.float64).reshape(3)
        up_v = np.asarray(up, dtype=np.float64).reshape(3)
        z_cam = tgt - pos
        zn = float(np.linalg.norm(z_cam))
        if zn < 1e-12:
            raise ValueError("Camera position and target coincide")
        z_cam /= zn
        x_cam = np.cross(z_cam, up_v)
        xn = float(np.linalg.norm(x_cam))
        if xn < 1e-9:
            # Looking along up vector: pick fallback
            fallback = np.array([1.0, 0.0, 0.0]) if abs(z_cam[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
            x_cam = np.cross(z_cam, fallback)
            xn = float(np.linalg.norm(x_cam))
        x_cam /= xn
        y_cam = np.cross(z_cam, x_cam)  # points down in image space
        R = np.vstack([x_cam, y_cam, z_cam])
        t = -(R @ pos)
        w, h = int(size[0]), int(size[1])
        f = float(focal_px)
        K = np.array([[f, 0.0, w / 2.0], [0.0, f, h / 2.0], [0.0, 0.0, 1.0]], dtype=np.float64)
        return cls(K=K, R=R, t=t, size=(w, h), name=name)

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "K": self.K.tolist(),
            "R": self.R.tolist(),
            "t": self.t.tolist(),
            "center": self.center.tolist(),
        }
        if self.size is not None:
            out["size"] = list(self.size)
        if self.name:
            out["name"] = self.name
        return out

    @classmethod
    def from_dict(cls, data: dict[str, Any], name: str = "") -> PinholeCamera:
        return cls(
            K=np.asarray(data["K"], dtype=np.float64),
            R=np.asarray(data["R"], dtype=np.float64),
            t=np.asarray(data["t"], dtype=np.float64),
            size=tuple(data["size"]) if data.get("size") else None,
            name=str(data.get("name") or name),
        )


def triangulate(
    observations: Sequence[tuple[PinholeCamera, Sequence[float]]],
    *,
    refine: bool = True,
) -> dict[str, Any]:
    """Triangulate one 3D point seen in >= 2 calibrated cameras.

    Uses linear DLT for initialization followed by nonlinear reprojection-error refinement.
    Returns ``{"point": [x, y, z], "reproj_errors_px": [...], "mean_error_px": ..., "max_error_px": ...}``.
    """
    if len(observations) < 2:
        raise ValueError(f"Triangulation requires at least 2 views, got {len(observations)}")

    rows = []
    obs_list: list[tuple[PinholeCamera, np.ndarray]] = []
    for cam, px in observations:
        uv = np.asarray(px, dtype=np.float64).reshape(2)
        obs_list.append((cam, uv))
        P = cam.P
        rows.append(uv[0] * P[2] - P[0])
        rows.append(uv[1] * P[2] - P[1])

    _, _, vt = np.linalg.svd(np.asarray(rows, dtype=np.float64))
    X_h = vt[-1]
    if abs(X_h[3]) < 1e-12:
        raise ValueError("Degenerate triangulation (point at infinity)")
    X0 = X_h[:3] / X_h[3]

    if refine:
        def residuals(X: np.ndarray) -> np.ndarray:
            out = []
            for cam, uv in obs_list:
                pred, _ = cam.project(X)
                out.append(pred - uv)
            return np.concatenate(out)

        sol = least_squares(residuals, X0, method="lm")
        X = sol.x
    else:
        X = X0

    errors: list[float] = []
    depths: list[float] = []
    for cam, uv in obs_list:
        pred, d = cam.project(X)
        errors.append(float(np.linalg.norm(pred - uv)))
        depths.append(float(d))

    return {
        "point": X.tolist(),
        "reproj_errors_px": errors,
        "depths": depths,
        "mean_error_px": float(np.mean(errors)),
        "max_error_px": float(np.max(errors)),
    }


def _write_ply(path: Path, xyz: np.ndarray, rgb: np.ndarray) -> None:
    n = len(xyz)
    header = (
        "ply\n"
        "format binary_little_endian 1.0\n"
        f"element vertex {n}\n"
        "property float x\n"
        "property float y\n"
        "property float z\n"
        "property uchar red\n"
        "property uchar green\n"
        "property uchar blue\n"
        "end_header\n"
    ).encode("ascii")
    rec = np.zeros(n, dtype=[("xyz", "<f4", (3,)), ("rgb", "u1", (3,))])
    if n:
        rec["xyz"] = xyz.astype(np.float32)
        rec["rgb"] = np.clip(rgb, 0, 255).astype(np.uint8)
    with path.open("wb") as fh:
        fh.write(header)
        fh.write(rec.tobytes())


def sfm(
    images_dir: str | Path,
    out_dir: str | Path,
    *,
    camera_mode: str = "AUTO",
    sequential: bool = False,
) -> dict[str, Any]:
    """Thin wrapper over pycolmap SIFT extraction + matching + incremental reconstruction.

    Writes ``cameras.json``, ``points.json``, and ``points.ply`` inside ``out_dir``.
    """
    try:
        import pycolmap
    except Exception as exc:
        raise RuntimeError(f"pycolmap is required for sfm(): {exc}") from exc

    img_dir = Path(images_dir)
    if not img_dir.is_dir():
        raise FileNotFoundError(f"images_dir not found: {img_dir}")
    img_files = [
        p for p in sorted(img_dir.iterdir())
        if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff")
    ]
    if len(img_files) < 2:
        raise ValueError(f"SfM requires at least 2 images in {img_dir}, found {len(img_files)}")

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    db_path = out / "database.db"
    if db_path.exists():
        db_path.unlink()
    sparse_dir = out / "sparse"
    sparse_dir.mkdir(parents=True, exist_ok=True)

    mode = getattr(pycolmap.CameraMode, camera_mode.upper(), pycolmap.CameraMode.AUTO)
    pycolmap.extract_features(str(db_path), str(img_dir), camera_mode=mode)
    if sequential:
        pycolmap.match_sequential(str(db_path))
    else:
        pycolmap.match_exhaustive(str(db_path))
    reconstructions = pycolmap.incremental_mapping(str(db_path), str(img_dir), str(sparse_dir))
    if not reconstructions:
        return {"status": "failed", "reason": "pycolmap produced no reconstruction", "out_dir": str(out)}

    # Pick largest registered reconstruction
    best_id = max(reconstructions, key=lambda idx: len(reconstructions[idx].images))
    rec = reconstructions[best_id]

    cameras_out: dict[str, Any] = {}
    for img in rec.images.values():
        if not img.has_pose:
            continue
        cam = rec.cameras[img.camera_id]
        K = np.asarray(cam.calibration_matrix(), dtype=np.float64)
        cfw = img.cam_from_world() if callable(img.cam_from_world) else img.cam_from_world
        R = np.asarray(cfw.rotation.matrix(), dtype=np.float64)
        t = np.asarray(cfw.translation, dtype=np.float64).reshape(3)
        pcam = PinholeCamera(K=K, R=R, t=t, size=(cam.width, cam.height), name=img.name)
        cameras_out[img.name] = pcam.to_dict()

    pts_xyz = []
    pts_rgb = []
    for pt in rec.points3D.values():
        pts_xyz.append([float(v) for v in pt.xyz])
        pts_rgb.append([int(v) for v in pt.color])
    xyz_arr = np.asarray(pts_xyz, dtype=np.float64).reshape(-1, 3)
    rgb_arr = np.asarray(pts_rgb, dtype=np.uint8).reshape(-1, 3)

    cam_json = out / "cameras.json"
    pts_json = out / "points.json"
    pts_ply = out / "points.ply"
    cam_json.write_text(json.dumps({"cameras": cameras_out}, indent=2), encoding="utf-8")
    pts_json.write_text(json.dumps({"xyz": pts_xyz, "rgb": pts_rgb}, indent=1), encoding="utf-8")
    _write_ply(pts_ply, xyz_arr, rgb_arr)

    return {
        "status": "ok",
        "model_id": int(best_id),
        "num_cameras": len(cameras_out),
        "num_points": len(pts_xyz),
        "cameras_json": str(cam_json),
        "points_json": str(pts_json),
        "points_ply": str(pts_ply),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mechharness.vision multiview", description="Multi-view geometry & SfM")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_tri = sub.add_parser("triangulate", help="Triangulate named 2D observations into 3D points")
    p_tri.add_argument("cameras_json", help="JSON with {'cameras': {name: {K, R, t, size}}}")
    p_tri.add_argument("obs_json", help="JSON with {point_name: [[cam_name, [u, v]], ...]}")
    p_tri.add_argument("out_json", nargs="?", default=None)

    p_sfm = sub.add_parser("sfm", help="Run pycolmap SIFT matching + incremental SfM")
    p_sfm.add_argument("images_dir")
    p_sfm.add_argument("out_dir")
    p_sfm.add_argument("--camera-mode", default="AUTO")
    p_sfm.add_argument("--sequential", action="store_true")

    args = parser.parse_args(argv)
    if args.cmd == "triangulate":
        cam_raw = json.loads(Path(args.cameras_json).read_text(encoding="utf-8"))
        cam_map = cam_raw.get("cameras", cam_raw)
        cams = {k: PinholeCamera.from_dict(v, name=k) for k, v in cam_map.items()}
        obs_raw = json.loads(Path(args.obs_json).read_text(encoding="utf-8"))
        results = {}
        for pt_name, entries in obs_raw.items():
            obs = [(cams[c], xy) for c, xy in entries]
            results[pt_name] = triangulate(obs)
        if args.out_json:
            out_p = Path(args.out_json)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(json.dumps(results, indent=2), encoding="utf-8")
            print(f"MULTIVIEW triangulate ({len(results)} pts) -> {out_p}")
        else:
            print(json.dumps(results, indent=2))
    elif args.cmd == "sfm":
        res = sfm(args.images_dir, args.out_dir, camera_mode=args.camera_mode, sequential=args.sequential)
        print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
