"""Unified entry point to export a mesh (STL/OBJ/GLB/PLY) or ``.blend`` as a workbench scene package.

For ``.blend`` files this delegates directly to the repository's ``scripts/blend_to_scene.py``
inside Blender without duplicating its conversion logic. For standalone meshes it writes the
same ``scene.json`` + ``animation.json`` + ``meshes/*.stl`` package format.

CLI::

    python -m mechharness.vision scene_export <source> <out_dir> [--skip NAME ...] [--unit mm]
"""

from __future__ import annotations

import argparse
import json
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
import trimesh

from . import render_views

MESH_EXTENSIONS = {".stl", ".obj", ".glb", ".gltf", ".ply"}
SUPPORTED_EXTENSIONS = MESH_EXTENSIONS | {".blend"}


def find_blend_to_scene_script(explicit: str | Path | None = None) -> Path:
    """Locate the repository's ``scripts/blend_to_scene.py``."""
    if explicit is not None:
        p = Path(explicit).resolve()
        if p.is_file():
            return p
        raise FileNotFoundError(f"blend_to_scene.py not found at {p}")
    for parent in Path(__file__).resolve().parents:
        candidate = parent / "scripts" / "blend_to_scene.py"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("Could not locate scripts/blend_to_scene.py in repository tree")


def export_blend(
    blend_path: str | Path,
    out_dir: str | Path,
    *,
    skip: Sequence[str] = (),
    blender: str | Path | None = None,
    script: str | Path | None = None,
    timeout: int = 300,
) -> dict[str, Any]:
    """Export a ``.blend`` file into a workbench scene package using ``scripts/blend_to_scene.py``."""
    src = Path(blend_path).resolve()
    if not src.is_file():
        raise FileNotFoundError(f"Blend file not found: {src}")
    if src.suffix.lower() != ".blend":
        raise ValueError(f"Expected a .blend file, got {src.suffix!r}")

    exe = render_views.find_blender(blender)
    if exe is None:
        raise FileNotFoundError("Blender executable not found (set BLENDER_EXE or install Blender 4.5)")
    converter = find_blend_to_scene_script(script)

    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    extra = ["--out", str(out)]
    for name in skip:
        extra.extend(["--skip", str(name)])

    cmd = [
        str(exe),
        "-b",
        str(src),
        "--python-exit-code",
        "1",
        "--python",
        str(converter),
        "--",
        *extra,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if res.returncode != 0 or "SCENE-PACKAGE" not in res.stdout:
        raise RuntimeError(
            f"blend_to_scene.py failed (rc={res.returncode}):\n"
            f"STDOUT: {res.stdout[-1200:]}\nSTDERR: {res.stderr[-1200:]}"
        )

    scene_json = out / "scene.json"
    anim_json = out / "animation.json"
    scene = json.loads(scene_json.read_text(encoding="utf-8"))
    return {
        "out_dir": str(out),
        "scene_json": str(scene_json),
        "animation_json": str(anim_json),
        "parts": len(scene.get("parts", [])),
        "scene": scene,
    }


def export_mesh(
    mesh_path: str | Path,
    out_dir: str | Path,
    *,
    part_id: str | None = None,
    material_name: str = "clay",
    color: Sequence[float] = (0.62, 0.62, 0.62),
    metallic: float = 0.0,
    roughness: float = 0.5,
    unit: str = "mm",
    split_components: bool = False,
) -> dict[str, Any]:
    """Package a standalone mesh (STL/OBJ/GLB/PLY) into a static workbench scene package."""
    src = Path(mesh_path).resolve()
    if not src.is_file():
        raise FileNotFoundError(f"Mesh file not found: {src}")
    if src.suffix.lower() not in MESH_EXTENSIONS:
        raise ValueError(f"Unsupported mesh extension {src.suffix!r}; expected one of {sorted(MESH_EXTENSIONS)}")

    loaded = trimesh.load(str(src), process=False)
    if isinstance(loaded, trimesh.Scene):
        geoms = [g for g in loaded.geometry.values() if isinstance(g, trimesh.Trimesh) and len(g.faces) > 0]
        if not geoms:
            raise ValueError(f"Scene {src} contains no triangle meshes")
        mesh = trimesh.util.concatenate(geoms)
    elif isinstance(loaded, trimesh.Trimesh):
        if len(loaded.faces) == 0:
            raise ValueError(f"Mesh {src} has zero faces")
        mesh = loaded
    else:
        raise ValueError(f"Unsupported trimesh object {type(loaded).__name__} loaded from {src}")

    out = Path(out_dir).resolve()
    meshes_dir = out / "meshes"
    meshes_dir.mkdir(parents=True, exist_ok=True)
    for stale in meshes_dir.glob("*.stl"):
        stale.unlink()

    pid = part_id or src.stem
    components = (
        sorted(mesh.split(only_watertight=False), key=lambda m: float(m.bounds[0][0]))
        if split_components
        else [mesh]
    )
    pieces = []
    for idx, comp in enumerate(components):
        piece_name = pid if len(components) == 1 else f"{pid}_{idx:02d}"
        rel = f"meshes/{piece_name}__{material_name}.stl"
        comp.export(str(out / rel))
        pieces.append({"name": piece_name, "material": material_name, "mesh": rel})

    materials = {
        material_name: {
            "color": [round(float(c), 5) for c in color[:3]],
            "metallic": round(float(metallic), 4),
            "roughness": round(float(roughness), 4),
        }
    }
    scene = {
        "unit": unit,
        "up": "+Z",
        "front": "-Y",
        "materials": materials,
        "parts": [{"id": pid, "pieces": pieces}],
        "joints": [],
        "source": {"mesh": src.as_posix()},
        "warnings": [],
    }
    anim = {
        "fps": 30,
        "frame_count": 1,
        "events": [{"name": "Static", "frame": 0}],
        "tracks": {pid: [np.eye(4).ravel().tolist()]},
        "hidden": {},
    }
    scene_json = out / "scene.json"
    anim_json = out / "animation.json"
    scene_json.write_text(json.dumps(scene, indent=2, ensure_ascii=False), encoding="utf-8")
    anim_json.write_text(json.dumps(anim, ensure_ascii=False), encoding="utf-8")
    return {
        "out_dir": str(out),
        "scene_json": str(scene_json),
        "animation_json": str(anim_json),
        "parts": 1,
        "pieces": len(pieces),
        "scene": scene,
    }


def export_scene(source: str | Path, out_dir: str | Path, **kwargs: Any) -> dict[str, Any]:
    """Unified entry point: dispatch ``.blend`` to ``export_blend`` and meshes to ``export_mesh``."""
    src = Path(source)
    ext = src.suffix.lower()
    if ext == ".blend":
        return export_blend(src, out_dir, **kwargs)
    if ext in MESH_EXTENSIONS:
        return export_mesh(src, out_dir, **kwargs)
    if not src.exists():
        raise FileNotFoundError(f"Source file not found: {src}")
    raise ValueError(f"Unsupported source extension {ext!r}; expected one of {sorted(SUPPORTED_EXTENSIONS)}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="mechharness.vision scene_export",
        description="Export a mesh or .blend to a workbench scene package",
    )
    parser.add_argument("source", help="Input .blend or mesh (.stl/.obj/.glb/.ply)")
    parser.add_argument("out_dir", help="Output scene package directory")
    parser.add_argument("--skip", action="append", default=[], help="Object name substring to skip (.blend only)")
    parser.add_argument("--part-id", default=None, help="Part id (mesh input only)")
    parser.add_argument("--unit", default="mm", help="Unit label (mesh input only)")
    parser.add_argument("--split", action="store_true", help="Split disconnected components (mesh input only)")
    parser.add_argument("--blender", default=None, help="Explicit Blender executable path (.blend only)")
    args = parser.parse_args(argv)

    src = Path(args.source)
    if src.suffix.lower() == ".blend":
        res = export_blend(src, args.out_dir, skip=args.skip, blender=args.blender)
    else:
        res = export_mesh(src, args.out_dir, part_id=args.part_id, unit=args.unit, split_components=args.split)
    print(f"SCENE_EXPORT parts={res['parts']} -> {res['out_dir']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
