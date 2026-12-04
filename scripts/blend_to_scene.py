"""Export a rigidly animated .blend as a scene package the workbench can show.

Run inside Blender:

    blender -b model.blend --python scripts/blend_to_scene.py -- --out <project>/export/scene [--skip NAME ...]

``--skip`` leaves out objects whose name contains NAME (a studio floor, a backdrop); they are listed in scene.json.

What is written: ``scene.json`` (parts, materials), ``meshes/*.stl`` (one per part and material) and
``animation.json`` (one world matrix per part and frame, timeline markers as events, hidden frame ranges).

How objects become parts: every renderable geometry object rides on a carrier, its parent, unless it moves
or hides on its own, in which case it is its own carrier. Objects that share a carrier are merged. The
package holds rigid motion only: an object that deforms, or drifts against its carrier, is listed under
``warnings`` in scene.json. Objects in collections that are switched off for rendering are exported as
parts that start hidden, with the collection name as their group.
"""
import json
import sys
from pathlib import Path

import bpy
import numpy as np

GEOMETRY = {"MESH", "CURVE", "SURFACE", "FONT", "META"}
MOTION_PATHS = ("location", "rotation_euler", "rotation_quaternion", "rotation_axis_angle", "scale")
DRIFT = 1e-3            # allowed change of an object's placement on its carrier, in scene units


def arguments():
    extra = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = Path(extra[extra.index("--out") + 1]).resolve() if "--out" in extra else None
    if out is None:
        raise SystemExit("usage: blender -b model.blend --python blend_to_scene.py -- --out DIR [--skip NAME ...]")
    skip = [extra[index + 1] for index, word in enumerate(extra[:-1]) if word == "--skip"]
    return out, skip


def fcurves(obj):
    action = obj.animation_data.action if obj.animation_data else None
    return list(action.fcurves) if action else []


def switched_off(layer, inherited=False, found=None):
    """Object name -> collection name, for objects that only live in collections excluded from rendering."""
    found = {} if found is None else found
    off = inherited or layer.exclude or layer.collection.hide_render
    for obj in layer.collection.objects:
        found.setdefault(obj.name, []).append((off, layer.collection.name))
    for child in layer.children:
        switched_off(child, off, found)
    return found


def material_record(material):
    if material is None:
        return {"color": [0.6, 0.6, 0.62], "metallic": 0.0, "roughness": 0.5}
    color, metallic, roughness = list(material.diffuse_color[:3]), material.metallic, material.roughness
    if material.use_nodes and material.node_tree:
        shader = next((node for node in material.node_tree.nodes if node.type == "BSDF_PRINCIPLED"), None)
        if shader is not None:
            base = shader.inputs.get("Base Color")
            if base is not None and not base.is_linked:
                color = list(base.default_value[:3])
            for name in ("Metallic", "Roughness"):
                socket = shader.inputs.get(name)
                if socket is not None and not socket.is_linked:
                    if name == "Metallic":
                        metallic = socket.default_value
                    else:
                        roughness = socket.default_value
    return {"color": [round(float(value), 5) for value in color], "metallic": round(float(metallic), 4),
            "roughness": round(float(roughness), 4)}


def triangles(obj, depsgraph):
    """Evaluated triangles of an object in its own frame: positions (n, 3, 3) and a material index per triangle."""
    evaluated = obj.evaluated_get(depsgraph)
    try:
        mesh = evaluated.to_mesh()
    except RuntimeError:
        return None
    if mesh is None or not len(mesh.polygons):
        if mesh is not None:
            evaluated.to_mesh_clear()
        return None
    mesh.calc_loop_triangles()
    coordinates = np.empty(len(mesh.vertices) * 3, np.float32)
    mesh.vertices.foreach_get("co", coordinates)
    corners = np.empty(len(mesh.loop_triangles) * 3, np.int32)
    mesh.loop_triangles.foreach_get("vertices", corners)
    indices = np.empty(len(mesh.loop_triangles), np.int32)
    mesh.loop_triangles.foreach_get("material_index", indices)
    positions = coordinates.reshape(-1, 3)[corners].reshape(-1, 3, 3)
    slots = [slot.material for slot in evaluated.material_slots]
    evaluated.to_mesh_clear()
    return positions, indices, slots


def write_stl(path, positions):
    normal = np.cross(positions[:, 1] - positions[:, 0], positions[:, 2] - positions[:, 0])
    length = np.linalg.norm(normal, axis=1, keepdims=True)
    normal = np.divide(normal, length, out=np.zeros_like(normal), where=length > 0)
    records = np.zeros(len(positions), dtype=[("normal", "<f4", 3), ("corners", "<f4", 9), ("extra", "<u2")])
    records["normal"] = normal
    records["corners"] = positions.reshape(-1, 9)
    with path.open("wb") as stream:
        stream.write(b"mechharness scene package".ljust(80, b"\0"))
        stream.write(np.uint32(len(positions)).tobytes())
        stream.write(records.tobytes())


def main():
    out, skip = arguments()
    skipped = []
    scene = bpy.context.scene
    start, end = scene.frame_start, scene.frame_end
    off = switched_off(bpy.context.view_layer.layer_collection)
    objects = []
    for obj in scene.objects:
        memberships = off.get(obj.name, [])
        if obj.type not in GEOMETRY or not memberships:
            continue
        if any(word in obj.name for word in skip):
            skipped.append(obj.name)
            continue
        hides = any(curve.data_path == "hide_render" for curve in fcurves(obj))
        if obj.hide_render and not hides:
            continue
        group = "" if any(not flag for flag, _ in memberships) else memberships[0][1]
        moves = any(curve.data_path in MOTION_PATHS for curve in fcurves(obj)) or len(obj.constraints) > 0
        objects.append({"object": obj, "group": group, "own": hides or moves or obj.parent is None})

    def matrix(obj):
        return np.array(obj.evaluated_get(depsgraph).matrix_world, dtype=np.float64)

    # Does each object keep its place on its parent? Sampled at five frames.
    samples = sorted({start, end, *(start + (end - start) * step // 4 for step in range(1, 4))})
    placements = {}
    for frame in samples:
        scene.frame_set(frame)
        depsgraph = bpy.context.evaluated_depsgraph_get()
        for item in objects:
            obj = item["object"]
            if not item["own"]:
                placements.setdefault(obj.name, []).append(np.linalg.inv(matrix(obj.parent)) @ matrix(obj))
    warnings = []
    for item in objects:
        seen = placements.get(item["object"].name)
        if seen and max(np.abs(other - seen[0]).max() for other in seen) > DRIFT:
            item["own"] = True          # it moves against its parent without keys of its own (a driver, a parent chain)

    scene.frame_set(start)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    parts, materials = {}, {}
    for item in objects:
        obj = item["object"]
        carrier = obj if item["own"] else obj.parent
        name = carrier.name.replace(",", " ") + (" · " + item["group"] if item["group"] else "")
        part = parts.setdefault(name, {"carrier": carrier, "group": item["group"], "pieces": {}, "members": 0})
        result = triangles(obj, depsgraph)
        if result is None:
            continue
        positions, indices, slots = result
        placement = np.linalg.inv(matrix(carrier)) @ matrix(obj)
        positions = positions.astype(np.float64) @ placement[:3, :3].T + placement[:3, 3]
        part["members"] += 1
        for index in np.unique(indices):
            material = slots[index] if index < len(slots) else None
            label = material.name if material is not None else "default"
            materials.setdefault(label, material_record(material))
            part["pieces"].setdefault(label, []).append(positions[indices == index].astype(np.float32))
        if obj.data is not None and getattr(obj.data, "shape_keys", None):
            warnings.append(f"{obj.name}: has shape keys; exported in its start-frame shape")
        if any(modifier.type == "ARMATURE" for modifier in getattr(obj, "modifiers", [])):
            warnings.append(f"{obj.name}: deformed by an armature; exported in its start-frame shape")
    parts = {name: part for name, part in parts.items() if part["pieces"]}

    meshes = out / "meshes"
    meshes.mkdir(parents=True, exist_ok=True)
    for stale in meshes.glob("*.stl"):
        stale.unlink()
    listed = []
    triangle_count = 0
    for number, (name, part) in enumerate(parts.items()):
        pieces = []
        for piece, (label, chunks) in enumerate(part["pieces"].items()):
            positions = np.concatenate(chunks)
            file = f"meshes/p{number:03d}_{piece:02d}.stl"
            write_stl(out / file, positions)
            triangle_count += len(positions)
            pieces.append({"name": f"{name} / {label}", "material": label, "mesh": file})
        record = {"id": name, "pieces": pieces, "objects": part["members"]}
        if part["group"]:
            record.update(group=part["group"], hidden=True)
        listed.append(record)

    tracks = {name: [] for name in parts}
    hidden = {}
    hide_curves = {name: next((curve for curve in fcurves(part["carrier"]) if curve.data_path == "hide_render"), None)
                   for name, part in parts.items()}
    for frame in range(start, end + 1):
        scene.frame_set(frame)
        depsgraph = bpy.context.evaluated_depsgraph_get()
        for name, part in parts.items():
            tracks[name].append([round(float(value), 6) for value in matrix(part["carrier"]).reshape(-1)])
            curve = hide_curves[name]
            if curve is not None and curve.evaluate(frame) > 0.5:
                spans = hidden.setdefault(name, [])
                index = frame - start
                if spans and spans[-1][1] == index - 1:
                    spans[-1][1] = index
                else:
                    spans.append([index, index])
    units = scene.unit_settings
    (out / "scene.json").write_text(json.dumps({
        "unit": f"{units.scale_length:g} m per unit", "up": "+Z", "front": "-Y", "materials": materials, "parts": listed,
        "source": {"blend": bpy.data.filepath.replace("\\", "/"), "frames": [start, end]}, "skipped": skipped, "warnings": warnings,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "animation.json").write_text(json.dumps({
        "fps": scene.render.fps, "frame_count": end - start + 1, "tracks": tracks, "hidden": hidden,
        "events": [{"frame": marker.frame - start, "name": marker.name}
                   for marker in sorted(scene.timeline_markers, key=lambda marker: marker.frame)
                   if start <= marker.frame <= end],
    }, ensure_ascii=False), encoding="utf-8")
    print(f"SCENE-PACKAGE parts={len(listed)} pieces={sum(len(part['pieces']) for part in listed)} "
          f"triangles={triangle_count} frames={end - start + 1} hidden_tracks={len(hidden)} warnings={len(warnings)} out={out}")


main()
