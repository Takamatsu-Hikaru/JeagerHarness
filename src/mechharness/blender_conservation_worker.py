"""Read evaluated mesh geometry and poses from a Blender scene."""

import hashlib
import json
import struct
import sys
from array import array
from pathlib import Path

import bpy


def matrix(obj, graph):
    return [list(row) for row in obj.evaluated_get(graph).matrix_world]


def mesh_record(obj, graph, view_layer, renderable_collections, resolution):
    evaluated = obj.evaluated_get(graph)
    mesh = evaluated.to_mesh()
    try:
        coordinates = array("f", [0]) * (3 * len(mesh.vertices))
        indices = array("i", [0]) * len(mesh.loops)
        sizes = array("i", [0]) * len(mesh.polygons)
        mesh.vertices.foreach_get("co", coordinates)
        mesh.loops.foreach_get("vertex_index", indices)
        mesh.polygons.foreach_get("loop_total", sizes)
        fingerprint = hashlib.sha256()
        fingerprint.update(struct.pack("<3I", len(mesh.vertices), len(indices), len(sizes)))
        fingerprint.update(struct.pack(f"<{len(coordinates)}q", *(round(c / resolution) for c in coordinates)))
        fingerprint.update(struct.pack(f"<{len(indices)}i", *indices))
        fingerprint.update(struct.pack(f"<{len(sizes)}i", *sizes))
        # Local-space vertex bounds give the audit a unit-free scale for the root step limit.
        bounds = None
        if len(coordinates):
            axes = [coordinates[i::3] for i in range(3)]
            bounds = [[min(axis) for axis in axes], [max(axis) for axis in axes]]
        return {
            "name": obj.name,
            "matrix": [list(row) for row in evaluated.matrix_world],
            "geometry_hash": fingerprint.hexdigest(),
            "vertices": len(mesh.vertices),
            "faces": len(mesh.polygons),
            "bounds": bounds,
            "viewport_visible": obj.visible_get(view_layer=view_layer),
            "render_enabled": (
                not evaluated.hide_render
                and any(collection.name in renderable_collections for collection in obj.users_collection)
            ),
        }
    finally:
        evaluated.to_mesh_clear()


def render_collections(layer_collection):
    if layer_collection.exclude or layer_collection.collection.hide_render:
        return
    yield layer_collection.collection.name
    for child in layer_collection.children:
        yield from render_collections(child)


def export(blend_path, roots, anchors, frames, resolution, exclude_if_property, audit_scene_meshes):
    bpy.ops.wm.open_mainfile(filepath=blend_path, use_scripts=False)
    scene = bpy.context.scene
    view_layer = bpy.context.view_layer
    records = []
    for frame in frames:
        scene.frame_set(frame)
        graph = bpy.context.evaluated_depsgraph_get()
        renderable_collections = set(render_collections(view_layer.layer_collection))
        poles = {
            name: matrix(obj, graph) for name in anchors
            if (obj := scene.objects.get(name)) is not None
        }
        groups = {}
        for name in roots:
            obj = scene.objects.get(name)
            if obj is None:
                continue
            meshes = sorted(
                (item for item in [obj, *obj.children_recursive]
                 if item.type == "MESH" and item.name in scene.objects
                 and not (exclude_if_property and item.get(exclude_if_property))),
                key=lambda item: item.name,
            )
            groups[name] = {
                "matrix": matrix(obj, graph),
                "meshes": [
                    mesh_record(item, graph, view_layer, renderable_collections, resolution) for item in meshes
                ],
            }
        excluded = []
        inventory = []
        if audit_scene_meshes:
            for item in scene.objects:
                if item.type != "MESH":
                    continue
                if exclude_if_property and item.get(exclude_if_property):
                    excluded.append(item.name)
                else:
                    inventory.append(item.name)
        records.append({"frame": frame, "groups": groups, "anchors": poles,
                        "scene_mesh_inventory": sorted(inventory), "excluded_scene_meshes": sorted(excluded)})
    return {"source": blend_path, "scene": scene.name, "view_layer": view_layer.name, "frames": records}


def main():
    [request_path] = sys.argv[sys.argv.index("--") + 1:]
    request = json.loads(Path(request_path).read_text(encoding="utf-8"))
    frames = request["frames"]
    candidate = export(
        request["blend_path"], request["roots"], request["anchors"],
        frames, request["coordinate_resolution"], request["exclude_if_property"], request["audit_scene_meshes"],
    )
    reference_path = request["reference_blend_path"]
    reference = candidate if reference_path == request["blend_path"] else export(
        reference_path, request["roots"], request["anchors"], frames[:1],
        request["coordinate_resolution"], request["exclude_if_property"], request["audit_scene_meshes"],
    )
    payload = {"blender": bpy.app.version_string, "candidate": candidate,
               "reference_source": reference_path, "reference": reference["frames"][0]}
    Path(request["export_path"]).write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
