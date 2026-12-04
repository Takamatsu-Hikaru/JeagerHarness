"""Orthographic triangle rasterization with a per-pixel depth buffer."""
from numbers import Real
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw


def orthographic_basis(view_dir, up_world=None):
    direction = np.asarray(view_dir, dtype=float)
    if direction.shape != (3,) or not np.all(np.isfinite(direction)) or np.linalg.norm(direction) < 1e-8:
        raise ValueError("view direction must be a finite nonzero 3D vector")
    direction = direction / np.linalg.norm(direction)
    # Any horizontal direction is valid for a camera exactly at a pole.
    up = np.asarray([0., 0., 1.] if up_world is None else up_world, dtype=float)
    if up.shape != (3,) or not np.all(np.isfinite(up)):
        raise ValueError("up_world must be a finite 3D vector")
    right = np.cross(up, direction)
    if np.linalg.norm(right) < 1e-8:
        if up_world is not None:
            raise ValueError("up_world must not be parallel to the view direction")
        right = np.array([0., 1., 0.])
    right /= np.linalg.norm(right)
    return np.stack([right, np.cross(direction, right), direction])


def _fixed_frame(frame):
    if set(frame) != {"center_mm", "size_px", "mm_per_px"}:
        raise ValueError("fixed framing needs center_mm, size_px and mm_per_px")
    center = np.asarray(frame["center_mm"], dtype=float)
    if center.shape != (3,) or not np.all(np.isfinite(center)):
        raise ValueError("center_mm must be a finite world-space 3D point")
    size = frame["size_px"]
    if not isinstance(size, (tuple, list)) or len(size) != 2 or any(
        type(dim) is not int or not 1 <= dim <= 4096 for dim in size
    ):
        raise ValueError("size_px must be [width, height] with integer dimensions in 1..4096")
    mm_per_px = frame["mm_per_px"]
    if isinstance(mm_per_px, bool) or not isinstance(mm_per_px, Real) or not np.isfinite(mm_per_px) or mm_per_px <= 0:
        raise ValueError("mm_per_px must be a positive finite scale")
    return center, size, float(mm_per_px)


def _project(polys, view_dir, size, supersample, frame, up_world):
    triangles = np.asarray(polys, dtype=float)
    basis = orthographic_basis(view_dir, up_world)
    projected = triangles @ basis.T
    flat = projected.reshape(-1, 3)
    lo, hi = flat[:, :2].min(axis=0), flat[:, :2].max(axis=0)
    if frame is None:
        center = (lo + hi) / 2
        size_px = [size, size]
        scale = size * .88 / max(float(max(hi - lo)), 1e-9)
        framing = {"mode": "auto"}
    else:
        center_mm, size_px, mm_per_px = _fixed_frame(frame)
        center = (basis @ center_mm)[:2]
        scale = 1 / mm_per_px
        half_extent = np.asarray(size_px) / (2 * scale)
        if np.any(lo < center - half_extent - 1e-9) or np.any(hi > center + half_extent + 1e-9):
            raise ValueError("projected geometry exceeds the declared fixed frame")
        framing = {"mode": "fixed", "center_mm": center_mm.tolist(), "mm_per_px": mm_per_px}
    framing.update(size_px=list(size_px), basis_world=basis.tolist())
    width, height = (dim * supersample for dim in size_px)
    scale *= supersample
    projected[:, :, 0] = (projected[:, :, 0] - center[0]) * scale + width / 2
    projected[:, :, 1] = height / 2 - (projected[:, :, 1] - center[1]) * scale
    return projected, width, height, framing


def rasterize_silhouette(polys, view_dir, output_path, *, frame, up_world=None):
    """Save a binary foreground mask of projected tessellation in a fixed frame."""
    projected, width, height, framing = _project(polys, view_dir, None, 1, frame, up_world)
    image = Image.new("L", (width, height))
    xy = projected[:, :, :2]
    a, b = xy[:, 1] - xy[:, 0], xy[:, 2] - xy[:, 0]
    nondegenerate = abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) > 1e-9
    draw = ImageDraw.Draw(image)
    for polygon in xy[nondegenerate].reshape(-1, 6).tolist():
        draw.polygon(polygon, fill=255)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    image.save(output_path, format='PNG')
    return framing


def rasterize(polys, colors, view_dir, output_path, size=640, supersample=2, *, frame=None, up_world=None):
    projected, width, height, framing = _project(polys, view_dir, size, supersample, frame, up_world)
    pixels = np.full((height, width, 3), 255, dtype=np.uint8)
    depth = np.full((height, width), -np.inf, dtype=float)
    for tri, color in zip(projected, colors):
        xmin = max(0, int(np.floor(tri[:, 0].min())))
        xmax = min(width - 1, int(np.ceil(tri[:, 0].max())))
        ymin = max(0, int(np.floor(tri[:, 1].min())))
        ymax = min(height - 1, int(np.ceil(tri[:, 1].max())))
        if xmin > xmax or ymin > ymax:
            continue
        x0, y0, z0 = tri[0]
        x1, y1, z1 = tri[1]
        x2, y2, z2 = tri[2]
        denominator = (y1-y2)*(x0-x2) + (x2-x1)*(y0-y2)
        if abs(denominator) < 1e-12:
            continue
        x, y = np.meshgrid(np.arange(xmin, xmax+1)+.5, np.arange(ymin, ymax+1)+.5)
        a = ((y1-y2)*(x-x2) + (x2-x1)*(y-y2)) / denominator
        b = ((y2-y0)*(x-x2) + (x0-x2)*(y-y2)) / denominator
        c = 1-a-b
        z = a*z0 + b*z1 + c*z2
        old = depth[ymin:ymax+1, xmin:xmax+1]
        mask = (a >= -1e-9) & (b >= -1e-9) & (c >= -1e-9) & (z > old)
        old[mask] = z[mask]
        rgb = np.clip(np.asarray(color[:3])*255, 0, 255).astype(np.uint8)
        pixels[ymin:ymax+1, xmin:xmax+1][mask] = rgb
    image = Image.fromarray(pixels)
    if supersample > 1:
        image = image.resize(tuple(framing["size_px"]), Image.Resampling.LANCZOS)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    image.save(output_path, format='PNG')
    return framing
