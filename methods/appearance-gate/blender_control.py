"""Executed by Blender to import the released tessellation and edit a copy."""

import hashlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector


def material(name, color, metal=0, roughness=.36):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Metallic"].default_value = metal
    shader.inputs["Roughness"].default_value = roughness
    return mat


def create_blends(folder, names):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    palette = {
        "red": material("Red molded shell", (.51, .011, .02)),
        "silver": material("Silver trim", (.52, .55, .60), .48),
        "visor": material("Smoked visor", (.019, .021, .028), .2, .22),
        "black": material("Black inset", (.028, .023, .022)),
        "gold": material("Gold stripe", (.66, .32, .034), .38),
    }
    with np.load(folder / "step-tessellation.npz") as data:
        for index, (name, color) in enumerate(names):
            mesh = bpy.data.meshes.new(name)
            mesh.from_pydata(data[f"v{index}"].tolist(), [], data[f"f{index}"].tolist())
            mesh.update()
            mesh.materials.append(palette[color])
            obj = bpy.data.objects.new(name, mesh)
            bpy.context.collection.objects.link(obj)
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("Studio")
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (.46, .48, .53, 1)
    background.inputs["Strength"].default_value = .45
    for name, location, power, size in (
        ("Key", (-26, -37, 72), 19000, 24),
        ("Fill", (22, -17, 45), 7000, 22),
        ("Rim light", (0, 22, 63), 11000, 20),
    ):
        light = bpy.data.lights.new(name, "AREA")
        light.energy, light.shape, light.size = power, "DISK", size
        obj = bpy.data.objects.new(name, light)
        bpy.context.collection.objects.link(obj)
        obj.location = location
        obj.rotation_euler = (Vector((0, 0, 44)) - obj.location).to_track_quat("-Z", "Y").to_euler()
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / "v1.blend"))

    # Edit just the three meshes. The taper fixes each rear attachment and
    # leaves X and Z intact. Both pieces of the guard share the same deformation.
    for name in ("visor", "mouth_guard", "mouth_trim"):
        mesh = bpy.data.objects[name].data
        coords = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
        mesh.vertices.foreach_get("co", coords)
        y = coords[1::3]
        if name == "visor":
            y += .82 * np.clip((1.2 - y) / 4.5, 0, 1)
        else:
            y -= 1.04 * np.clip((-1 - y) / 2, 0, 1)
        mesh.vertices.foreach_set("co", coords)
        mesh.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / "positive.blend"))


def export_evaluated(folder, names, variant):
    path = folder / f"{variant}.blend"
    bpy.ops.wm.open_mainfile(filepath=str(path))
    graph = bpy.context.evaluated_depsgraph_get()
    data = {}
    for index, (name, _) in enumerate(names):
        obj = bpy.data.objects[name].evaluated_get(graph)
        mesh = obj.to_mesh()
        mesh.calc_loop_triangles()
        coord = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
        mesh.vertices.foreach_get("co", coord)
        triangles = np.empty(len(mesh.loop_triangles) * 3, dtype=np.int32)
        mesh.loop_triangles.foreach_get("vertices", triangles)
        world = np.asarray(obj.matrix_world)
        data[f"v{index}"] = coord.reshape(-1, 3) @ world[:3, :3].T + world[:3, 3]
        data[f"f{index}"] = triangles.reshape(-1, 3)
        obj.to_mesh_clear()
    data["blend_sha256"] = np.array(hashlib.sha256(path.read_bytes()).hexdigest())
    np.savez(folder / f"{variant}-evaluated.npz", **data)


folder = Path(sys.argv[-1])
names = json.loads((folder / "solids.json").read_text(encoding="utf-8"))
create_blends(folder, names)
for variant in ("v1", "positive"):
    export_evaluated(folder, names, variant)
