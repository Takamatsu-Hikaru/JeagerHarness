"""Export the evaluated visible meshes of a Blender scene without editing it."""

import argparse
import json
from pathlib import Path
import sys

import bpy
import numpy as np


def render_collections(layer):
    if not layer.exclude and not layer.collection.hide_render:
        yield layer.collection
        for child in layer.children:
            yield from render_collections(child)


def part_id(obj, property_name):
    while obj is not None:
        value = obj.get(property_name)
        if isinstance(value, str) and value:
            return value
        obj = obj.parent
    return "unassigned"


def mesh_snapshot(frame, visible, property_name):
    scene = bpy.context.scene
    scene.frame_set(frame)
    graph = bpy.context.evaluated_depsgraph_get()
    triangles, groups, records = [], [], []
    for obj in sorted(visible, key=lambda obj: obj.name):
        evaluated = obj.evaluated_get(graph)
        if evaluated.hide_render or evaluated.type != "MESH":
            continue
        mesh = evaluated.to_mesh()
        try:
            mesh.calc_loop_triangles()
            if not mesh.loop_triangles:
                continue
            points = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
            mesh.vertices.foreach_get("co", points)
            indices = np.empty(len(mesh.loop_triangles) * 3, dtype=np.int32)
            mesh.loop_triangles.foreach_get("vertices", indices)
            transform = np.asarray(evaluated.matrix_world, dtype=float)
            world = points.reshape(-1, 3) @ transform[:3, :3].T + transform[:3, 3]
            group = part_id(obj, property_name)
            triangles.append(world[indices].reshape(-1, 3, 3).astype(np.float32))
            if group not in groups:
                groups.append(group)
            records.append({"object": obj.name, "group": group, "triangles": len(triangles[-1]),
                            "min_world": world.min(axis=0).tolist(), "max_world": world.max(axis=0).tolist()})
        finally:
            evaluated.to_mesh_clear()
    if not triangles:
        raise ValueError(f"no visible render meshes at frame {frame}")
    group_indices = np.repeat([groups.index(row["group"]) for row in records], [row["triangles"] for row in records])
    return np.concatenate(triangles), group_indices, groups, records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--frames", type=int, nargs="+", required=True)
    parser.add_argument("--group-property", default="CAD part ID")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if not bpy.data.filepath:
        raise ValueError("open a saved Blender scene")
    args.output.mkdir(parents=True, exist_ok=True)
    visible = {obj for coll in render_collections(bpy.context.view_layer.layer_collection) for obj in coll.objects}
    result = {"model": bpy.data.filepath, "blender": bpy.app.version_string,
              "group_property": args.group_property, "frames": {}}
    for frame in args.frames:
        triangles, group_indices, groups, records = mesh_snapshot(frame, visible, args.group_property)
        file = f"frame-{frame}.npz"
        np.savez_compressed(args.output / file, triangles=triangles, group_indices=group_indices)
        result["frames"][frame] = {"file": file, "groups": groups, "objects": records, "triangles": len(triangles)}
    (args.output / "meshes.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
