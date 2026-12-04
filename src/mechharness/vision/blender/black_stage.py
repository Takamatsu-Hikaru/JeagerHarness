"""Runs inside Blender: render black-background, lights-only hero shots (no sky, no stage).

Usage::

    blender -b --factory-startup --python black_stage.py -- <job.json>
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

DEFAULT_DIRECTIONS = {
    "three_quarter": (-0.62, -1.0, 0.42),
    "side": (0.0, -1.0, 0.08),
    "front": (-1.0, 0.0, 0.08),
    "top": (0.0, -0.05, 1.0),
    "three_quarter_back": (0.70, -1.0, 0.45),
}


def load_model(path: Path) -> list[bpy.types.Object]:
    ext = path.suffix.lower()
    if ext == ".blend":
        bpy.ops.wm.open_mainfile(filepath=str(path))
        for ob in list(bpy.data.objects):
            if ob.type in {"CAMERA", "LIGHT"}:
                bpy.data.objects.remove(ob, do_unlink=True)
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        if ext == ".stl":
            bpy.ops.wm.stl_import(filepath=str(path))
        elif ext == ".obj":
            bpy.ops.wm.obj_import(filepath=str(path))
        elif ext in {".glb", ".gltf"}:
            bpy.ops.import_scene.gltf(filepath=str(path))
        else:
            raise ValueError(f"Unsupported model extension: {ext}")
    bpy.context.view_layer.update()
    meshes = [ob for ob in bpy.context.scene.objects if ob.type == "MESH" and not ob.hide_render]
    if not meshes:
        raise RuntimeError(f"No renderable mesh objects found in {path}")
    return meshes


def scene_bounds(objects: list[bpy.types.Object]) -> tuple[Vector, Vector]:
    lo = Vector((1e18, 1e18, 1e18))
    hi = Vector((-1e18, -1e18, -1e18))
    for ob in objects:
        for corner in ob.bound_box:
            w = ob.matrix_world @ Vector(corner)
            lo = Vector((min(lo.x, w.x), min(lo.y, w.y), min(lo.z, w.z)))
            hi = Vector((max(hi.x, w.x), max(hi.y, w.y), max(hi.z, w.z)))
    return lo, hi


def add_area_light(scene, name: str, location: Vector, target: Vector, energy: float, size: float, color=(1.0, 1.0, 1.0)):
    light_data = bpy.data.lights.new(name, "AREA")
    light_data.energy = float(energy)
    light_data.size = float(size)
    light_data.color = color
    ob = bpy.data.objects.new(name, light_data)
    scene.collection.objects.link(ob)
    ob.location = location
    ob.rotation_euler = (target - location).to_track_quat("-Z", "Y").to_euler()
    return ob


def main() -> None:
    job_path = sys.argv[sys.argv.index("--") + 1]
    job = json.loads(Path(job_path).read_text(encoding="utf-8"))

    model_path = Path(job["model"]).resolve()
    out_dir = Path(job["out_dir"]).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    views = list(job.get("views", ["three_quarter", "side", "front", "top"]))
    res_x, res_y = int(job["size"][0]), int(job["size"][1])
    lens = float(job.get("lens", 85.0))
    samples = int(job.get("samples", 24))
    use_cpu = bool(job.get("cpu", True))

    meshes = load_model(model_path)
    scene = bpy.context.scene

    # Keep existing materials; assign a clean satin studio material only to meshes with no material
    fallback_mat = None
    for ob in meshes:
        if not ob.data.materials:
            if fallback_mat is None:
                fallback_mat = bpy.data.materials.new("black_stage_default")
                fallback_mat.use_nodes = True
                bsdf = fallback_mat.node_tree.nodes["Principled BSDF"]
                bsdf.inputs["Base Color"].default_value = (0.72, 0.72, 0.74, 1.0)
                bsdf.inputs["Roughness"].default_value = 0.35
                if "Coat Weight" in bsdf.inputs:
                    bsdf.inputs["Coat Weight"].default_value = 0.25
            ob.data.materials.append(fallback_mat)
        for poly in ob.data.polygons:
            poly.use_smooth = True
        try:
            ob.data.set_sharp_from_angle(angle=math.radians(32))
        except Exception:
            pass

    lo, hi = scene_bounds(meshes)
    center = (lo + hi) * 0.5
    diag = max(float((hi - lo).length), 1e-3)

    # Pure black background, no sky, no floor/stage geometry
    world = bpy.data.worlds.new("black_stage_world")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    bg.inputs["Strength"].default_value = 0.0

    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False
    scene.cycles.device = "CPU" if use_cpu else "GPU"
    if not use_cpu:
        try:
            prefs = bpy.context.preferences.addons["cycles"].preferences
            prefs.compute_device_type = "OPTIX"
            prefs.get_devices()
            for dev in prefs.devices:
                dev.use = True
        except Exception:
            scene.cycles.device = "CPU"

    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"

    cam_data = bpy.data.cameras.new("stage_cam")
    cam_data.type = "PERSP"
    cam_data.lens = lens
    cam_data.clip_start = max(1e-4, diag * 0.005)
    cam_data.clip_end = diag * 80.0
    cam = bpy.data.objects.new("stage_cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    aspect = res_x / max(1, res_y)
    half_fov_x = 18.0 / lens
    half_fov_y = half_fov_x / aspect if aspect >= 1.0 else half_fov_x
    if aspect < 1.0:
        half_fov_x = half_fov_y * aspect

    light_dist = diag * 2.5
    base_power = 42.0 * (light_dist ** 2)
    corners = [
        Vector((x, y, z)) - center
        for x in (lo.x, hi.x)
        for y in (lo.y, hi.y)
        for z in (lo.z, hi.z)
    ]

    rendered = {}
    for view_name in views:
        if view_name not in DEFAULT_DIRECTIONS:
            raise ValueError(f"Unknown view {view_name!r}; expected one of {sorted(DEFAULT_DIRECTIONS)}")
        d = Vector(DEFAULT_DIRECTIONS[view_name]).normalized()
        up_hint = Vector((0.0, 1.0, 0.0)) if abs(d.z) > 0.99 else Vector((0.0, 0.0, 1.0))
        right = up_hint.cross(d).normalized()
        cam_up = d.cross(right).normalized()

        for ob in [o for o in scene.objects if o.type == "LIGHT"]:
            bpy.data.objects.remove(ob, do_unlink=True)
        add_area_light(
            scene,
            "key",
            center + (d * 0.55 + right * 0.75 + cam_up * 0.90).normalized() * light_dist,
            center,
            base_power * 1.5,
            diag * 1.1,
        )
        add_area_light(
            scene,
            "fill",
            center + (d * 0.80 - right * 0.90 + cam_up * 0.25).normalized() * (light_dist * 1.2),
            center,
            base_power * 0.9,
            diag * 1.7,
            (0.90, 0.94, 1.0),
        )
        add_area_light(
            scene,
            "rim",
            center + (-d * 0.90 + cam_up * 0.80).normalized() * (light_dist * 1.1),
            center,
            base_power * 1.1,
            diag * 0.85,
            (1.0, 0.95, 0.88),
        )
        add_area_light(
            scene,
            "low",
            center + (d * 1.0 + right * 0.20 - cam_up * 0.15).normalized() * (light_dist * 1.2),
            center,
            base_power * 0.45,
            diag * 1.5,
        )

        span_r = max(abs(c.dot(right)) for c in corners) * 2.0
        span_u = max(abs(c.dot(cam_up)) for c in corners) * 2.0
        need = max((span_r * 0.5 * 1.25) / half_fov_x, (span_u * 0.5 * 1.25) / half_fov_y)
        cam_dist = need + max(abs(c.dot(d)) for c in corners)

        cam.matrix_world = Matrix((right, cam_up, d)).transposed().to_4x4()
        cam.location = center + d * cam_dist

        out_file = out_dir / f"{view_name}.png"
        scene.render.filepath = str(out_file)
        bpy.ops.render.render(write_still=True)
        rendered[view_name] = str(out_file)

    manifest = out_dir / "black_stage.json"
    manifest.write_text(json.dumps({"views": rendered, "size": [res_x, res_y], "lens": lens}, indent=2), encoding="utf-8")
    print("BLACK_STAGE_OK", len(rendered))


if __name__ == "__main__":
    main()
