"""Export named manifold parts to STL, Blender clay views, and workbench scene packages."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import manifold3d as md
import trimesh

from mechharness.vision import render_views, scene_export

from .body import SectionBody, manifold_to_trimesh


def save_parts(
    parts: Mapping[str, md.Manifold | SectionBody],
    out_dir: str | Path,
    *,
    views: Sequence[str] = ("side", "front", "top", "three_quarter"),
    size: tuple[int, int] = (512, 512),
    samples: int = 16,
    perspective: bool = False,
    render: bool = True,
    export_scene: bool = True,
    unit: str = "mm",
    part_id: str | None = None,
    views_dir: str | Path | None = None,
    scene_dir: str | Path | None = None,
    blender: str | Path | None = None,
) -> dict[str, Any]:
    """Save named manifolds as STLs, render clay views via Blender, and export a workbench scene.

    Args:
        parts: Mapping ``{name: manifold}`` (``SectionBody`` instances are also accepted).
        out_dir: Destination directory for STLs, ``views/`` clay PNGs, and ``scene/`` package.
        views: Camera views passed to ``mechharness.vision.render_views.render_clay``.
        size: Output image size ``(width, height)`` in pixels.
        samples: Cycles sample count for clay rendering.
        perspective: Use perspective camera instead of orthographic.
        render: Whether to run ``mechharness.vision.render_views.render_clay``.
        export_scene: Whether to run ``mechharness.vision.scene_export.export_mesh``.
        unit: Unit label written into ``scene.json``.
        part_id: Optional scene part id (defaults to ``out_dir.name``).
        views_dir: Optional override directory for rendered PNGs (defaults to ``out_dir / "views"``).
        scene_dir: Optional override directory for scene package (defaults to ``out_dir / "scene"``).
        blender: Optional explicit path to ``blender.exe``.

    Returns:
        Dictionary with ``stls``, ``combined_stl``, ``bounds``, ``views``, and ``scene``.
    """
    if not parts:
        raise ValueError("parts mapping must not be empty")

    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)

    stls: dict[str, str] = {}
    meshes: list[trimesh.Trimesh] = []
    for name, obj in parts.items():
        solid = obj.to_manifold() if isinstance(obj, SectionBody) else obj
        mesh = manifold_to_trimesh(solid)
        if len(mesh.faces) == 0:
            raise ValueError(f"Part {name!r} has zero triangles")
        stl_path = out / f"{name}.stl"
        mesh.export(str(stl_path))
        stls[str(name)] = str(stl_path)
        meshes.append(mesh)

    combined = meshes[0] if len(meshes) == 1 else trimesh.util.concatenate(meshes)
    combined_stl = out / "combined.stl"
    combined.export(str(combined_stl))
    bounds = [combined.bounds[0].tolist(), combined.bounds[1].tolist()]

    rendered_views: dict[str, str] = {}
    if render:
        vdir = Path(views_dir).resolve() if views_dir is not None else out / "views"
        clay_res = render_views.render_clay(
            combined_stl,
            vdir,
            views=views,
            size=size,
            perspective=perspective,
            samples=samples,
            cpu=True,
            blender=blender,
        )
        rendered_views = dict(clay_res.get("views", {}))

    scene_res: dict[str, Any] | None = None
    if export_scene:
        sdir = Path(scene_dir).resolve() if scene_dir is not None else out / "scene"
        scene_res = scene_export.export_mesh(
            combined_stl,
            sdir,
            part_id=part_id or out.name,
            unit=unit,
        )

    return {
        "out_dir": str(out),
        "stls": stls,
        "combined_stl": str(combined_stl),
        "bounds": bounds,
        "views": rendered_views,
        "scene": scene_res,
    }
