"""Blender-side worker for the native local refinement tools.

This file is *only* ever run by Blender::

    blender --background --factory-startup --python blender_worker.py -- REQUEST.json

``bpy`` is imported here, never in :mod:`mechharness.refine`.  The worker reads
a JSON request, performs one action (``inspect``, ``move`` or ``render``) and
writes ``result.json`` next to the request.  On any caught failure it writes a
``status == "error"`` result and exits non-zero so the wrapper can surface it.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
import traceback
from pathlib import Path

import bpy  # noqa: F401  (available only inside Blender)
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _png_size(path: Path) -> tuple[int, int]:
    """Return the PNG IHDR pixel dimensions without needing PIL."""
    with open(path, "rb") as handle:
        data = handle.read(33)
    if len(data) < 33 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise RuntimeError(f"render output is not a valid PNG: {str(path)!r}")
    return (int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big"))


def _fin(value, what: str = "value") -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{what} is not a number: {value!r}") from exc
    if not math.isfinite(number):
        raise ValueError(f"{what} must be finite: {value!r}")
    return number


def _vec3(value, what: str) -> list[float]:
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise ValueError(f"{what} must be a 3-vector; got {value!r}")
    return [_fin(component, f"{what}[{i}]") for i, component in enumerate(value)]


def _vec2(value, what: str) -> list[float]:
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f"{what} must be a 2-vector; got {value!r}")
    return [_fin(component, f"{what}[{i}]") for i, component in enumerate(value)]


def _request_path() -> Path:
    argv = list(sys.argv)
    if "--" in argv:
        tail = argv[argv.index("--") + 1 :]
        if tail:
            return Path(tail[-1])
    for arg in reversed(argv):
        if arg.lower().endswith(".json"):
            return Path(arg)
    raise RuntimeError("no request JSON path found in Blender sys.argv")


def _open_blend(blend_path: Path) -> None:
    result = bpy.ops.wm.open_mainfile(filepath=str(blend_path))
    if result != {"FINISHED"}:
        raise RuntimeError(f"failed to open blend {str(blend_path)!r}: {result!r}")


def _save_blend(path: Path) -> None:
    result = bpy.ops.wm.save_as_mainfile(filepath=str(path))
    if result != {"FINISHED"}:
        raise RuntimeError(f"failed to save blend {str(path)!r}: {result!r}")


# ---------------------------------------------------------------------------
# inspect
# ---------------------------------------------------------------------------


def _inspect(spec: dict) -> dict:
    blend_path = Path(spec["blend_path"])
    _open_blend(blend_path)

    object_name = spec.get("object_name")
    if object_name is None:
        objects = [obj for obj in bpy.data.objects if obj.type == "MESH"]
    else:
        obj = bpy.data.objects.get(object_name)
        if obj is None:
            raise ValueError(f"object {object_name!r} not found")
        if obj.type != "MESH":
            raise ValueError(f"object {object_name!r} is {obj.type!r}, not a MESH")
        objects = [obj]

    rows: list[dict] = []
    for obj in objects:
        mesh = obj.data
        vertices = mesh.vertices
        polygons = mesh.polygons
        low = [
            min((v.co[i] for v in vertices), default=0.0) for i in range(3)
        ]
        high = [
            max((v.co[i] for v in vertices), default=0.0) for i in range(3)
        ]
        rows.append(
            {
                "name": obj.name,
                "type": obj.type,
                "vertices": len(vertices),
                "faces": len(polygons),
                "local_bounds": [low, high],
                "vertex_groups": [group.name for group in obj.vertex_groups],
            }
        )

    return {
        "status": "ok",
        "action": "inspect",
        "blend_path": str(blend_path),
        "blend_sha256": _sha256(blend_path),
        "object_name": object_name,
        "objects": rows,
        "object_count": len(rows),
    }


# ---------------------------------------------------------------------------
# move
# ---------------------------------------------------------------------------


def _group(obj, name):
    if not name:
        return None
    group = obj.vertex_groups.get(name)
    if group is None:
        raise ValueError(f"vertex group {name!r} not found on object {obj.name!r}")
    return group


def _weight(group, index: int) -> float:
    """Return a vertex group weight, treating unassigned vertices as zero."""
    try:
        return float(group.weight(index))
    except RuntimeError:
        # Blender raises "Error: Vertex not in group" for unassigned vertices.
        return 0.0


def _smoothstep(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def _matrix_rows(matrix) -> list[list[float]]:
    return [[float(component) for component in row] for row in matrix]


def _move(spec: dict) -> dict:
    blend_path = Path(spec["blend_path"])
    _open_blend(blend_path)
    input_sha = _sha256(blend_path)

    object_name = spec.get("object_name")
    if not object_name:
        raise ValueError("move requires an 'object_name'")
    obj = bpy.data.objects.get(object_name)
    if obj is None:
        raise ValueError(f"object {object_name!r} not found")
    if obj.type != "MESH":
        raise ValueError(f"object {object_name!r} is {obj.type!r}, not a MESH")

    mesh = obj.data
    if mesh.shape_keys is not None:
        shape_key_count = len(mesh.shape_keys.key_blocks)
        raise ValueError(
            f"unsupported: object {object_name!r} has {shape_key_count} shape key(s); "
            "refusing to modify a mesh with shape keys"
        )
    shape_key_count = 0

    # Detach from shared mesh data so only the target object changes.
    if mesh.users > 1:
        obj.data = mesh.copy()
        mesh = obj.data

    center = _vec3(spec.get("center"), "center")
    delta = _vec3(spec.get("delta"), "delta")
    radius = _fin(spec.get("radius", 0.0), "radius")
    if not radius > 0:
        raise ValueError("radius must be > 0")

    region_group = _group(obj, spec.get("region_group"))
    protect_group = _group(obj, spec.get("protect_group"))

    vertex_count_before = len(mesh.vertices)
    face_count_before = len(mesh.polygons)
    matrix_before = _matrix_rows(obj.matrix_world)

    non_target_before: dict[str, dict] = {}
    for other in bpy.data.objects:
        if other.type == "MESH" and other != obj:
            non_target_before[other.name] = {
                "vertices": len(other.data.vertices),
                "faces": len(other.data.polygons),
                "matrix": _matrix_rows(other.matrix_world),
            }

    protected_before: dict[int, tuple[float, float, float]] = {}
    if protect_group is not None:
        for vertex in mesh.vertices:
            if _weight(protect_group, vertex.index) > 0.0:
                protected_before[vertex.index] = tuple(vertex.co)

    affected = 0
    max_displacement = 0.0

    for vertex in mesh.vertices:
        index = vertex.index
        distance = math.sqrt(sum((vertex.co[i] - center[i]) ** 2 for i in range(3)))
        t = distance / radius
        if t >= 1.0:
            continue
        weight = 1.0 - _smoothstep(t)
        if region_group is not None:
            weight *= _weight(region_group, index)
        if weight <= 0.0:
            continue
        if protect_group is not None and _weight(protect_group, index) > 0.0:
            continue
        displacement = [delta[i] * weight for i in range(3)]
        magnitude = math.sqrt(sum(component * component for component in displacement))
        if magnitude <= 0.0:
            continue
        affected += 1
        max_displacement = max(max_displacement, magnitude)
        for i in range(3):
            vertex.co[i] += displacement[i]

    mesh.update()

    protected_drift = 0.0
    if protected_before:
        for index, before in protected_before.items():
            after = tuple(mesh.vertices[index].co)
            drift = math.sqrt(sum((after[i] - before[i]) ** 2 for i in range(3)))
            protected_drift = max(protected_drift, drift)

    zero_delta = all(abs(component) < 1e-12 for component in delta)
    no_change = affected == 0 or zero_delta
    status = "no_change" if no_change else "ok"

    output_dir = Path(spec["output_dir"])
    candidate_path = output_dir / "candidate.blend"
    _save_blend(candidate_path)

    vertex_count_after = len(mesh.vertices)
    face_count_after = len(mesh.polygons)
    matrix_preserved = matrix_before == _matrix_rows(obj.matrix_world)

    non_target_preserved = True
    for other in bpy.data.objects:
        if other.type == "MESH" and other != obj:
            before = non_target_before.get(other.name)
            if before is None:
                continue
            if (
                len(other.data.vertices),
                len(other.data.polygons),
            ) != (before["vertices"], before["faces"]) or _matrix_rows(other.matrix_world) != before["matrix"]:
                non_target_preserved = False

    result = {
        "status": status,
        "action": "move",
        "blend_path": str(blend_path),
        "input_sha256": input_sha,
        "object_name": object_name,
        "center": center,
        "radius": radius,
        "delta": delta,
        "region_group": spec.get("region_group"),
        "protect_group": spec.get("protect_group"),
        "affected_vertices": affected,
        "total_vertices": vertex_count_after,
        "max_displacement": max_displacement,
        "protected_drift": protected_drift,
        "vertex_count_before": vertex_count_before,
        "vertex_count_after": vertex_count_after,
        "face_count_before": face_count_before,
        "face_count_after": face_count_after,
        "object_matrix_preserved": matrix_preserved,
        "non_target_mesh_objects_preserved": non_target_preserved,
        "shape_keys": shape_key_count,
        "candidate_path": str(candidate_path),
        "candidate_sha256": _sha256(candidate_path),
        "edit_json_path": str(output_dir / "edit.json"),
        "candidate": True,
        "promoted": False,
        "cad_representation_modified": False,
    }

    edit = dict(result)
    edit["selection_intent"] = {
        "object_name": object_name,
        "center": center,
        "radius": radius,
        "delta": delta,
        "region_group": spec.get("region_group"),
        "protect_group": spec.get("protect_group"),
    }
    edit["note"] = (
        "Local smooth proportional displacement w = 1 - smoothstep(d/radius), "
        "weighted by region_group and zeroed for protect_group vertices. "
        "Protection is measured on the base mesh vertex positions; object "
        "modifiers are not applied or evaluated, so any deforming modifiers are "
        "preserved as-is. The source blend was not modified; this candidate is "
        "not auto-promoted and does not claim any CAD-representation modification."
    )
    Path(result["edit_json_path"]).write_text(
        json.dumps(edit, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return result


# ---------------------------------------------------------------------------
# render
# ---------------------------------------------------------------------------


def _load_camera(spec: dict):
    camera_path = Path(spec["camera_path"])
    if not camera_path.is_file():
        raise ValueError(f"camera_path is not a readable file: {str(camera_path)!r}")
    camera = json.loads(camera_path.read_text(encoding="utf-8"))

    if camera.get("kind") != "pinhole":
        raise ValueError("camera kind must be 'pinhole'")

    width = camera.get("width")
    height = camera.get("height")
    if not isinstance(width, int) or not isinstance(height, int):
        raise ValueError("camera width/height must be integers")
    if width <= 0 or height <= 0:
        raise ValueError("camera width/height must be positive")

    focal = _fin(camera.get("focal_px"), "focal_px")
    if focal <= 0:
        raise ValueError("focal_px must be > 0")
    principal = _vec2(camera.get("principal_px"), "principal_px")

    raw_r = camera.get("world_to_camera_R")
    if not (isinstance(raw_r, list) and len(raw_r) == 3 and all(isinstance(row, list) and len(row) == 3 for row in raw_r)):
        raise ValueError("world_to_camera_R must be a 3x3 matrix")
    rotation = [[_fin(component, "world_to_camera_R") for component in row] for row in raw_r]
    translation = _vec3(camera.get("world_to_camera_t"), "world_to_camera_t")

    matrix = Matrix(rotation)
    error = max(
        abs((matrix.transposed() @ matrix)[i][j] - (1.0 if i == j else 0.0))
        for i in range(3)
        for j in range(3)
    )
    if error > 1e-4:
        raise ValueError("world_to_camera_R is not orthonormal")
    if abs(matrix.determinant() - 1.0) > 1e-4:
        raise ValueError("world_to_camera_R determinant must be +1")

    return camera_path, width, height, focal, principal, rotation, translation


def _setup_camera(width, height, focal, principal, rotation, translation):
    scene = bpy.context.scene

    old = bpy.data.objects.get("ref_camera")
    if old is not None:
        old_data = old.data
        bpy.data.objects.remove(old, do_unlink=True)
        if old_data is not None and old_data.users == 0:
            bpy.data.cameras.remove(old_data)

    camera_data = bpy.data.cameras.new("ref_camera")
    camera_object = bpy.data.objects.new("ref_camera", camera_data)
    scene.collection.objects.link(camera_object)
    scene.camera = camera_object

    # Blender camera intrinsics that reproduce the CV pinhole model
    #   u = f*X/Z + cx,  v = f*Y/Z + cy  (square pixels).
    # With sensor_fit HORIZONTAL, sensor_width = width makes focal_px == lens,
    # and shift_x/shift_y (in sensor-width units) place the principal point.
    camera_data.sensor_fit = "HORIZONTAL"
    camera_data.sensor_width = float(width)
    camera_data.sensor_height = float(height)
    camera_data.lens = float(focal)
    camera_data.shift_x = (width / 2.0 - principal[0]) / width
    camera_data.shift_y = (principal[1] - height / 2.0) / width

    # CV axes: right (image x), down (image y), forward (image z).
    # Blender camera local axes: +X right, +Y up, +Z back (forward is -Z).
    right = Vector(rotation[0])
    down = Vector(rotation[1])
    forward = Vector(rotation[2])
    up = -down
    back = -forward
    rotation_matrix = Matrix(
        (
            (right.x, up.x, back.x),
            (right.y, up.y, back.y),
            (right.z, up.z, back.z),
        )
    )
    center = -(Matrix(rotation).transposed() @ Vector(translation))
    camera_object.matrix_world = Matrix.Translation(center) @ rotation_matrix.to_4x4()
    return camera_object


def _render(spec: dict) -> dict:
    blend_path = Path(spec["blend_path"])
    _open_blend(blend_path)
    blend_sha = _sha256(blend_path)

    camera_path, width, height, focal, principal, rotation, translation = _load_camera(spec)
    camera_sha = _sha256(camera_path)
    camera_object = _setup_camera(width, height, focal, principal, rotation, translation)

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.pixel_aspect_x = 1.0
    scene.render.pixel_aspect_y = 1.0
    scene.render.use_border = False
    scene.render.use_crop_to_border = False
    scene.render.use_compositing = False
    scene.render.use_sequencer = False
    scene.render.use_multiview = False
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.use_overwrite = True

    light_fallback = not any(obj.type == "LIGHT" for obj in scene.objects)
    if light_fallback:
        light_data = bpy.data.lights.new("ref_sun", type="SUN")
        sun = bpy.data.objects.new("ref_sun", light_data)
        scene.collection.objects.link(sun)
        sun.rotation_euler = (math.radians(-35.0), 0.0, math.radians(45.0))
        light_data.energy = 3.0

    material_fallback = False
    for obj in scene.objects:
        if obj.type == "MESH" and not obj.data.materials:
            material = bpy.data.materials.new("ref_neutral")
            material.use_nodes = True
            bsdf = material.node_tree.nodes.get("Principled BSDF")
            if bsdf is not None:
                bsdf.inputs["Base Color"].default_value = (0.62, 0.64, 0.68, 1.0)
                bsdf.inputs["Roughness"].default_value = 0.7
            obj.data.materials.append(material)
            material_fallback = True

    bpy.context.view_layer.update()

    probe_out: list[dict] = []
    for point in spec.get("projection_probe") or []:
        world = _vec3(point, "projection_probe point")
        view = world_to_camera_view(scene, camera_object, Vector(world))
        probe_out.append(
            {
                "world": world,
                "pixel": [view.x * width, (1.0 - view.y) * height],
                "normalized": [view.x, view.y],
            }
        )

    output_dir = Path(spec["output_dir"])
    render_path = output_dir / "render.png"
    scene.render.filepath = str(render_path)
    bpy.ops.render.render(write_still=True)
    if not render_path.is_file():
        raise RuntimeError(f"render did not produce {str(render_path)!r}")

    actual_size = _png_size(render_path)
    if actual_size != (width, height):
        raise RuntimeError(
            f"render produced {actual_size[0]}x{actual_size[1]} pixels but "
            f"{width}x{height} were requested; scene render settings "
            "(resolution_percentage, border/crop, pixel aspect, multiview, "
            "compositor or sequencer) may have post-transformed the image"
        )

    return {
        "status": "ok",
        "action": "render",
        "blend_path": str(blend_path),
        "blend_sha256": blend_sha,
        "camera_path": str(camera_path),
        "camera_sha256": camera_sha,
        "render_path": str(render_path),
        "render_sha256": _sha256(render_path),
        "width": width,
        "height": height,
        "camera": {
            "kind": "pinhole",
            "width": width,
            "height": height,
            "focal_px": focal,
            "principal_px": principal,
            "world_to_camera_R": rotation,
            "world_to_camera_t": translation,
        },
        "camera_object": camera_object.name,
        "engine": scene.render.engine,
        "light_fallback": light_fallback,
        "material_fallback": material_fallback,
        "projection_probe": probe_out,
    }


# ---------------------------------------------------------------------------
# entry point
# ---------------------------------------------------------------------------


def _run(request: dict) -> dict:
    action = request.get("action")
    spec = dict(request.get("spec") or {})
    spec.setdefault("output_dir", request.get("output_dir"))
    if action == "inspect":
        return _inspect(spec)
    if action == "move":
        return _move(spec)
    if action == "render":
        return _render(spec)
    if action in ("edit", "preview"):
        sys.path.insert(0, str(Path(__file__).parent))
        from blender_native_edit import edit, preview
        return edit(spec) if action == "edit" else preview(spec)
    raise ValueError(f"unknown action {action!r}")


def main() -> int:
    request_path = _request_path()
    request = json.loads(request_path.read_text(encoding="utf-8"))
    output_dir = Path(request["output_dir"])
    output_dir.mkdir(parents=True, exist_ok=True)

    try:
        result = _run(request)
    except Exception as exc:  # noqa: BLE001 - surface every failure to the wrapper
        result = {
            "status": "error",
            "action": request.get("action"),
            "error": {"type": type(exc).__name__, "message": str(exc)},
        }
        traceback.print_exc()

    result_path = output_dir / "result.json"
    result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"wrote": str(result_path), "status": result.get("status")}))
    return 1 if result.get("status") == "error" else 0


if __name__ == "__main__":
    sys.exit(main())
