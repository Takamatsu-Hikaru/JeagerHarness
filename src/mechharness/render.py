"""Headless PNG rendering of the actual native geometry tessellation.

Rendering uses a CPU depth buffer (no GUI) and the real triangle mesh
returned by build123d/OCP for every definition, transformed into world space
with the kinematics result.  No symbolic/placeholder geometry is ever drawn.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .kinematics import evaluate


_VIEWS: Dict[str, Tuple[float, float]] = {
    "iso": (35.264, -45.0),
    "top": (90.0, 0.0),
    "bottom": (-90.0, 0.0),
    "front": (0.0, 0.0),
    "back": (0.0, 180.0),
    "right": (0.0, -90.0),
    "left": (0.0, 90.0),
}


def _resolve_view(view: Any) -> Tuple[float, float]:
    if view is None:
        view = "iso"
    if isinstance(view, str):
        if view in _VIEWS:
            return _VIEWS[view]
        raise ValueError(f"unknown view {view!r}; expected one of {sorted(_VIEWS)}")
    if isinstance(view, (tuple, list)) and len(view) == 2:
        return float(view[0]), float(view[1])
    if isinstance(view, dict):
        if "name" in view and not ({"elev", "azim"} & view.keys()):
            return _resolve_view(view["name"])
        if "name" not in view and "elev" in view and "azim" in view:
            return float(view["elev"]), float(view["azim"])
        raise ValueError("view dict needs a 'name' or both 'elev' and 'azim'")
    raise ValueError(f"invalid view specification {view!r}")


def _load_shapes(manifest: Dict[str, Any]) -> Dict[str, Any]:
    import build123d  # type: ignore

    shapes: Dict[str, Any] = {}
    for definition in manifest.get("definitions", []):
        step = definition.get("step")
        if not step or not Path(step).is_file():
            raise FileNotFoundError(
                f"definition {definition.get('id')!r} has no readable STEP file: {step!r}"
            )
        shapes[definition["id"]] = build123d.import_step(str(step))
    return shapes


def _vector_to_list(v: Any) -> List[float]:
    if hasattr(v, "X"):
        return [float(v.X), float(v.Y), float(v.Z)]
    return [float(v[0]), float(v[1]), float(v[2])]


def _tessellate(shape: Any, tolerance: float = 0.05):
    try:
        vertices, triangles = shape.tessellate(tolerance)
    except TypeError:
        # Some build123d versions expose an extra angular_tolerance argument.
        vertices, triangles = shape.tessellate(tolerance, 0.1)
    return vertices, triangles


def render_scene(
    manifest: Dict[str, Any],
    output_path: Any,
    drivers: Optional[Dict[str, float]] = None,
    view: Any = "iso",
    highlight: Any = None,
) -> Dict[str, Any]:
    """Render ``manifest``'s posed native tessellation to a PNG at ``output_path``.

    ``highlight`` may be an instance id or a list of instance ids; those are
    drawn in a contrasting colour.  Returns the absolute output path plus
    metadata about the produced image.
    """
    import numpy as np
    from .raster import rasterize

    output_path = Path(output_path).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    evaluated = evaluate(manifest, drivers)
    transforms = evaluated["transforms"]
    shapes = _load_shapes(manifest)

    highlight_ids: set = set()
    if isinstance(highlight, str):
        highlight_ids = {highlight}
    elif highlight is not None:
        highlight_ids = set(highlight)

    instances = {inst["id"]: inst for inst in manifest.get("instances", [])}
    base_color = (0.62, 0.68, 0.76, 1.0)
    highlight_color = (0.86, 0.28, 0.24, 1.0)

    # Tessellate once per definition, then transform the real vertices.
    tessellations: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
    for iid, inst in instances.items():
        did = inst.get("definition_id")
        if did in tessellations:
            continue
        vertices, triangles = _tessellate(shapes[did])
        if len(triangles) == 0:
            continue
        points = np.asarray([_vector_to_list(v) for v in vertices], dtype=float)
        triangles = np.asarray(
            [[int(t[0]), int(t[1]), int(t[2])] for t in triangles], dtype=np.int64
        )
        tessellations[did] = (points, triangles)

    elevation, azimuth = _resolve_view(view)
    frame_keys = {"center_mm", "mm_per_px", "size_px"}
    frame = {key: view[key] for key in frame_keys & view.keys()} if isinstance(view, dict) else {}
    up_world = view.get("up_world") if isinstance(view, dict) else None
    # Orthographic camera direction; larger projected depth is nearer.
    elev = np.deg2rad(elevation)
    azim = np.deg2rad(azimuth)
    view_dir = np.array(
        [np.cos(elev) * np.cos(azim), np.cos(elev) * np.sin(azim), np.sin(elev)]
    )

    all_polys: List[np.ndarray] = []
    all_base_colors: List[Tuple[float, float, float, float]] = []
    total_triangles = 0
    world_points: List[np.ndarray] = []

    for iid, inst in instances.items():
        did = inst.get("definition_id")
        if did not in tessellations:
            continue
        points, triangles = tessellations[did]
        matrix = np.asarray(transforms[iid], dtype=float)
        ones = np.ones((points.shape[0], 1), dtype=float)
        posed = (matrix @ np.hstack([points, ones]).T).T[:, :3]
        world_points.append(posed)

        color = highlight_color if iid in highlight_ids else base_color
        for tri in triangles:
            tri_points = posed[tri]
            all_polys.append(tri_points)
            all_base_colors.append(color)
            total_triangles += 1

    if not all_polys:
        raise ValueError("nothing to render: the scene has no tessellatable geometry")

    world_points = np.vstack(world_points)

    order = range(len(all_polys))

    # Simple Lambert shading from the real triangle normals (world-space light).
    light_dir = np.array([0.45, -0.35, 0.82])
    light_dir = light_dir / np.linalg.norm(light_dir)
    ambient = 0.35
    colors: List[Tuple[float, float, float, float]] = []
    for idx in order:
        tri_points = all_polys[idx]
        normal = np.cross(tri_points[1] - tri_points[0], tri_points[2] - tri_points[0])
        norm = np.linalg.norm(normal)
        normal = normal / norm if norm > 0 else np.array([0.0, 0.0, 1.0])
        intensity = float(max(0.0, np.dot(normal, light_dir)))
        shade = ambient + (1.0 - ambient) * intensity
        base = np.asarray(all_base_colors[idx][:3])
        rgb = np.clip(base * shade, 0.0, 1.0)
        colors.append((float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0))

    # Triangle-centroid painter sorting produces false flaps and raised hole
    # walls on CAD parts. Per-pixel depth gives the actual surface visibility.
    framing = rasterize(all_polys, colors, view_dir, output_path, frame=frame or None, up_world=up_world)

    return {
        "output_path": str(output_path),
        "status": "ok",
        "renderer": "cpu_zbuffer",
        "projection": "orthographic",
        "view": {"elev": elevation, "azim": azimuth},
        "framing": framing,
        "instances": list(instances.keys()),
        "triangles": total_triangles,
        "highlighted": sorted(highlight_ids),
        "issues": evaluated["issues"],
    }
