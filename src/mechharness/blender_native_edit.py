"""Blender-native edit operations and short multi-view feedback (runs in bpy).

These operations edit an existing asset. They never invoke a model generator.
Lattice controls remain editable in the saved candidate, like the GUI modifier.
"""
from pathlib import Path
import hashlib
import json
import math
import time
import bpy
import bmesh
from mathutils import Matrix, Vector
from blender_worker import _fin, _vec3, _sha256, _open_blend, _save_blend, _group, _weight, _load_camera, _setup_camera


def mesh_signature(obj):
    h = hashlib.sha256()
    h.update(repr([tuple(v.co) for v in obj.data.vertices]).encode())
    h.update(repr([tuple(p.vertices) for p in obj.data.polygons]).encode())
    h.update(repr([tuple(r) for r in obj.matrix_world]).encode())
    return h.hexdigest()


def evaluated_points(obj):
    bpy.context.view_layer.update()
    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    data = ev.to_mesh()
    points = [v.co.copy() for v in data.vertices]
    ev.to_mesh_clear()
    return points


def selection(obj, spec):
    """Explicit existing group, local bounds, indices, or nearest local point."""
    modes = set(spec) & {"group", "bounds", "indices", "nearest"}
    if len(modes) != 1:
        raise ValueError("selection needs exactly one of group/bounds/indices/nearest")
    if "group" in spec:
        group = _group(obj, spec["group"])
        return {v.index for v in obj.data.vertices if _weight(group, v.index) > 0}
    if "bounds" in spec:
        lo, hi = [_vec3(p, "selection bounds") for p in spec["bounds"]]
        if any(a > b for a, b in zip(lo, hi)):
            raise ValueError("reversed selection bounds")
        return {v.index for v in obj.data.vertices if all(lo[k] <= v.co[k] <= hi[k] for k in range(3))}
    if "nearest" in spec:
        p = Vector(_vec3(spec["nearest"], "nearest"))
        return {min(obj.data.vertices, key=lambda v: (v.co-p).length_squared).index}
    ids = spec["indices"]
    if not ids or any(type(i) is not int or i < 0 or i >= len(obj.data.vertices) for i in ids):
        raise ValueError("invalid vertex indices")
    return set(ids)


def edit(spec):
    started = time.monotonic()
    path = Path(spec["blend_path"])
    source_sha = _sha256(path)
    _open_blend(path)
    obj = bpy.data.objects.get(spec.get("object_name", ""))
    if obj is None or obj.type != "MESH":
        raise ValueError("edit requires an existing mesh object_name")
    if obj.data.shape_keys:
        raise ValueError("shape-key editing is not supported")
    if obj.data.users > 1:
        obj.data = obj.data.copy()
    operation = spec.get("operation")
    if operation not in ("proportional_translate", "smooth_vertices", "lattice"):
        raise ValueError("operation must be proportional_translate, smooth_vertices, or lattice")
    before = [v.co.copy() for v in obj.data.vertices]
    before_eval = evaluated_points(obj)
    if len(before_eval) != len(before):
        raise ValueError("native edit requires stable evaluated vertex correspondence; topology-changing modifiers must be resolved first")
    protected_group = _group(obj, spec.get("protect_group"))
    protected = {v.index for v in obj.data.vertices if protected_group and _weight(protected_group, v.index) > 0}
    allowed = selection(obj, spec["region"]) if spec.get("region") else set(range(len(before)))
    allowed -= protected
    picked = selection(obj, spec["selection"]) & allowed if operation != "lattice" else allowed
    if not picked:
        raise ValueError("selection is empty after protection/region filtering")
    topology = [tuple(p.vertices) for p in obj.data.polygons]
    matrix_before = obj.matrix_world.copy()
    others = {o.name: mesh_signature(o) for o in bpy.data.objects if o.type == "MESH" and o != obj}
    for o in bpy.context.selected_objects:
        o.select_set(False)
    obj.hide_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    native_call = ""
    cage_record = None
    if operation == "lattice":
        lo, hi = [_vec3(p, "cage bounds") for p in spec["bounds"]]
        size = Vector(hi)-Vector(lo)
        if min(size) <= 0:
            raise ValueError("cage bounds must have positive extent")
        resolution = spec.get("resolution", [3, 3, 3])
        if len(resolution) != 3 or any(type(n) is not int or n < 2 or n > 16 for n in resolution):
            raise ValueError("lattice resolution needs three integers in [2,16]")
        lat = bpy.data.lattices.new("refine control cage")
        lat.points_u, lat.points_v, lat.points_w = resolution
        lat.interpolation_type_u = lat.interpolation_type_v = lat.interpolation_type_w = "KEY_BSPLINE"
        cage = bpy.data.objects.new("refine control cage", lat)
        bpy.context.scene.collection.objects.link(cage)
        cage.parent = obj.parent
        cage.matrix_world = obj.matrix_world @ Matrix.Translation((Vector(lo)+Vector(hi))/2) @ Matrix.Diagonal((*size, 1))
        cage.hide_render = True
        cage.display_type = "WIRE"
        group = obj.vertex_groups.new(name="refine allowed region")
        group.add(sorted(allowed), 1.0, "REPLACE")
        controls = spec.get("controls")
        if not controls:
            raise ValueError("lattice requires control-point edits")
        for control in controls:
            uvw = control["index"]
            if len(uvw) != 3 or any(type(v) is not int or not 0 <= v < n for v, n in zip(uvw, resolution)):
                raise ValueError("invalid lattice control index")
            u, v, w = uvw
            point = lat.points[(w*resolution[1]+v)*resolution[0]+u]
            delta = _vec3(control["delta"], "control delta")
            point.co_deform += Vector([delta[k]/size[k] for k in range(3)])
        modifier = obj.modifiers.new("reference local control cage", "LATTICE")
        modifier.object = cage
        modifier.vertex_group = group.name
        cage_record = {"object": cage.name, "modifier": modifier.name, "bounds": [lo, hi], "resolution": resolution, "controls": controls}
        native_call = "bpy.types.Lattice + LATTICE modifier (retained editable)"
    else:
        hidden_before = [v.hide for v in obj.data.vertices]
        selected_before = [v.select for v in obj.data.vertices]
        for v in obj.data.vertices:
            v.hide = v.index not in allowed
            v.select = v.index in picked
        bpy.context.scene.tool_settings.mesh_select_mode = (True, False, False)
        bpy.ops.object.mode_set(mode="EDIT")
        try:
            # A loaded mesh may retain selected faces/edges. Setting only
            # MeshVertex.select before edit-mode entry can reselect their
            # vertices during Blender's selection flush. Clear all levels.
            bm = bmesh.from_edit_mesh(obj.data)
            bm.verts.ensure_lookup_table()
            for domain in (bm.faces, bm.edges, bm.verts):
                for element in domain: element.select_set(False)
            for vertex in bm.verts:
                vertex.hide_set(vertex.index not in allowed)
            for index in picked: bm.verts[index].select_set(True)
            bmesh.update_edit_mesh(obj.data)
            if operation == "proportional_translate":
                scale = [obj.matrix_world.to_3x3().col[k].length for k in range(3)]
                if max(scale)-min(scale) > max(scale)*1e-5:
                    raise ValueError("apply non-uniform object scale before proportional editing")
                radius = _fin(spec["radius"], "radius")
                if radius <= 0:
                    raise ValueError("radius must be positive")
                delta = obj.matrix_world.to_3x3() @ Vector(_vec3(spec["delta"], "delta"))
                result = bpy.ops.transform.translate(value=delta, orient_type="GLOBAL", use_proportional_edit=True,
                    proportional_edit_falloff=spec.get("falloff", "SMOOTH"), proportional_size=radius*scale[0],
                    use_proportional_connected=bool(spec.get("connected", True)), use_proportional_projected=False)
                native_call = "bpy.ops.transform.translate(use_proportional_edit=True)"
            else:
                factor = _fin(spec.get("factor", .25), "factor")
                iterations = spec.get("iterations", 2)
                if not 0 <= factor <= 1 or type(iterations) is not int or not 1 <= iterations <= 100:
                    raise ValueError("smooth factor [0,1], iterations integer [1,100]")
                axes = spec.get("axes", [True, True, True])
                if len(axes) != 3 or any(type(v) is not bool for v in axes):
                    raise ValueError("axes must contain three booleans")
                result = bpy.ops.mesh.vertices_smooth(factor=factor, repeat=iterations,
                    xaxis=axes[0], yaxis=axes[1], zaxis=axes[2])
                native_call = "bpy.ops.mesh.vertices_smooth"
            if result != {"FINISHED"}:
                raise RuntimeError(f"native operator did not finish: {result}")
        finally:
            bpy.ops.object.mode_set(mode="OBJECT")
            for i, v in enumerate(obj.data.vertices):
                v.hide, v.select = hidden_before[i], selected_before[i]
    obj.data.update()
    after_eval = evaluated_points(obj)
    unchanged_topology = topology == [tuple(p.vertices) for p in obj.data.polygons] and len(before_eval) == len(after_eval)
    if not unchanged_topology:
        raise RuntimeError("native edit unexpectedly changed topology")
    distances = [(a-b).length for a, b in zip(after_eval, before_eval)]
    protected_drift = max((distances[i] for i in protected), default=0.)
    region_drift = max((distances[i] for i in set(range(len(before)))-allowed), default=0.)
    others_preserved = all(name in bpy.data.objects and mesh_signature(bpy.data.objects[name]) == value for name, value in others.items())
    if protected_drift > 1e-5 or region_drift > 1e-5 or not others_preserved or obj.matrix_world != matrix_before:
        raise RuntimeError("edit failed evaluated protection / non-target preservation")
    bm = bmesh.new(); bm.from_mesh(obj.data)
    mesh_check = {"non_manifold_edges": sum(not e.is_manifold for e in bm.edges),
                  "zero_area_faces": sum(f.calc_area() < 1e-12 for f in bm.faces)}
    bm.free()
    out = Path(spec["output_dir"])
    candidate = out/"candidate.blend"
    _save_blend(candidate)
    if _sha256(path) != source_sha:
        raise RuntimeError("source asset changed during editing")
    report = {"status": "ok" if max(distances, default=0) > 1e-7 else "no_change", "action": "edit",
        "operation": operation, "native_call": native_call, "object_name": obj.name,
        "input_path": str(path), "input_sha256": source_sha,
        "candidate_path": str(candidate), "candidate_sha256": _sha256(candidate),
        "selected_vertices": len(picked), "affected_evaluated_vertices": sum(d > 1e-7 for d in distances),
        "maximum_displacement_local": max(distances, default=0), "protected_drift_local": protected_drift,
        "outside_region_drift_local": region_drift, "non_target_meshes_unchanged": others_preserved,
        "topology_unchanged": unchanged_topology, "base_mesh_check": mesh_check,
        "protection_pass": True, "cage": cage_record, "elapsed_seconds": time.monotonic()-started,
        "accepted": False, "request": {k: v for k, v in spec.items() if k != "output_dir"},
        "scope": "evaluated vertex displacement/preservation; not a likeness or self-intersection certificate"}
    (out/"edit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def preview(spec):
    """One process, saved lighting and fixed reference camera; optional clay/side."""
    started = time.monotonic()
    path = Path(spec["blend_path"])
    _open_blend(path)
    scene = bpy.context.scene
    _, width, height, focal, principal, rotation, translation = _load_camera(spec)
    camera = _setup_camera(width, height, focal, principal, rotation, translation)
    scene.camera = camera
    scene.render.engine = "CYCLES"
    # Short feedback runs need reproducible geometry visibility. OIDN can fail
    # even after Cycles succeeds on memory-constrained desktop configurations.
    scene.cycles.use_denoising = bool(spec.get("denoise", False))
    scene.cycles.samples = max(int(spec.get("samples", 16)), 48 if not scene.cycles.use_denoising else 1)
    scene.render.threads_mode = 'FIXED'
    scene.render.threads = int(spec.get('threads', 4))
    scene.cycles.denoising_use_gpu = False
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.resolution_percentage = 100
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1
    scene.render.use_border = scene.render.use_crop_to_border = False
    scene.render.use_compositing = scene.render.use_sequencer = scene.render.use_multiview = False
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    out = Path(spec["output_dir"])
    images = {}
    def render(name):
        image = out/(name+".png")
        scene.render.filepath = str(image)
        bpy.ops.render.render(write_still=True)
        images[name] = {"path": str(image), "sha256": _sha256(image)}
    render("reference_view")
    if spec.get("clay", True):
        clay = bpy.data.materials.new("feedback neutral clay"); clay.use_nodes = True
        bsdf = clay.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs['Base Color'].default_value = (.42,.44,.47,1)
        bsdf.inputs['Roughness'].default_value = .65
        scene.view_layers[0].material_override = clay
        for name in spec.get("hide_in_clay", []):
            obj = bpy.data.objects.get(name)
            if obj is None: raise ValueError(f"hide_in_clay object missing: {name}")
            obj.hide_render = True
        render("clay_reference")
    for view in spec.get("auxiliary_views", []):
        name = view["name"]
        if not isinstance(name, str) or not name.replace('_','').replace('-','').isalnum() or name in images:
            raise ValueError("auxiliary view name must be a unique simple filename")
        # Explicit world camera/target, saved in preview.json and reused for A/B.
        camera.location = _vec3(view["position"], "view position")
        camera.rotation_euler = (Vector(_vec3(view["target"], "view target"))-camera.location).to_track_quat('-Z','Y').to_euler()
        camera.data.lens = float(view.get("lens", 70))
        camera.data.sensor_width = 36
        camera.data.sensor_fit = 'HORIZONTAL'
        camera.data.shift_x = camera.data.shift_y = 0
        scene.render.resolution_x = scene.render.resolution_y = int(view.get("size", 640))
        render(view["name"])
    report = {"status":"ok", "action":"preview", "blend_path":str(path), "blend_sha256":_sha256(path),
        "camera_sha256":_sha256(Path(spec["camera_path"])), "images":images,
        "preview_implementation_sha256":_sha256(Path(__file__)),
        "elapsed_seconds":time.monotonic()-started, "request":{k:v for k,v in spec.items() if k!='output_dir'}}
    (out/"preview.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
