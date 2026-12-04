"""Contract tests for the native Blender local refinement tools.

The geometry, camera and render tests exercise the real Blender binary (no
mock): they build small native .blend fixtures in ``--background``, run the
wrapper, and then independently re-open the produced blends or renders to
verify the actual geometry, camera projection and preservation guarantees.
One wrapper-only test monkeypatches the subprocess runner to assert that a
non-zero Blender exit fails even when a result file was written.
"""

from __future__ import annotations

import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np
import pytest
from PIL import Image

from mechharness.refine import find_blender_executable, refinement_action

BLENDER = str(find_blender_executable())

_script_counter = 0


def _next_script(tmp_path: Path) -> Path:
    global _script_counter
    _script_counter += 1
    return tmp_path / f"blender_fixture_{_script_counter}.py"


def _run_blender(tmp_path: Path, script_text: str, *args: object, timeout: int = 180) -> subprocess.CompletedProcess:
    script = _next_script(tmp_path)
    script.write_text(script_text, encoding="utf-8")
    command = [
        BLENDER,
        "--background",
        "--factory-startup",
        "--python",
        str(script),
        "--",
        *[str(arg) for arg in args],
    ]
    proc = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0:
        raise RuntimeError(
            f"Blender fixture failed (rc={proc.returncode})\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
        )
    return proc


def _printed_json(proc: subprocess.CompletedProcess) -> dict:
    for line in reversed(proc.stdout.splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                return json.loads(line)
            except ValueError:
                continue
    raise RuntimeError(f"no JSON line printed by Blender fixture\n{proc.stdout}")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _rot_x(angle: float) -> np.ndarray:
    c, s = math.cos(angle), math.sin(angle)
    return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]])


def _rot_z(angle: float) -> np.ndarray:
    c, s = math.cos(angle), math.sin(angle)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


def _camera_spec() -> dict:
    rotation = _rot_z(math.radians(25.0)) @ _rot_x(math.radians(-15.0))
    center = np.array([0.2, -0.1, -2.8])
    translation = (-(rotation @ center)).tolist()
    return {
        "kind": "pinhole",
        "width": 321,
        "height": 181,
        "focal_px": 210.0,
        "principal_px": [187.0, 101.0],
        "world_to_camera_R": rotation.tolist(),
        "world_to_camera_t": translation,
    }


# ---------------------------------------------------------------------------
# Fixture scripts (run inside the real Blender)
# ---------------------------------------------------------------------------

FIXTURE_SCRIPT = r'''
import bpy, sys, json, math
from pathlib import Path

out = Path(sys.argv[sys.argv.index("--") + 1])

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

# Local grid surface: 22x22 vertices in XY, centred on the origin.
bpy.ops.mesh.primitive_grid_add(x_subdivisions=21, y_subdivisions=21, size=2.0, location=(0, 0, 0))
grid = bpy.context.object
grid.name = "Grid"
mesh = grid.data

# Untouched non-target object.
bpy.ops.mesh.primitive_cube_add(size=0.4, location=(1.5, 0.0, 0.0))
cube = bpy.context.object
cube.name = "UntouchedCube"

# region: vertices within local radius 0.4; protect: vertices within 0.1.
region = grid.vertex_groups.new(name="region")
protect = grid.vertex_groups.new(name="protect")
for v in mesh.vertices:
    d = math.hypot(v.co.x, v.co.y)
    if d <= 0.4:
        region.add([v.index], 1.0, "REPLACE")
    if d <= 0.1:
        protect.add([v.index], 1.0, "REPLACE")

# A material and light are supplied so render can verify preservation.
mat = bpy.data.materials.new("grid_mat")
mat.use_nodes = True
mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.2, 0.5, 0.8, 1.0)
grid.data.materials.append(mat)
cube.data.materials.append(mat)

bpy.ops.object.light_add(type="SUN", location=(2.0, -2.0, 3.0))
sun = bpy.context.object
sun.name = "SceneSun"
sun.rotation_euler = (math.radians(-40.0), 0.0, math.radians(30.0))

bpy.ops.wm.save_as_mainfile(filepath=str(out))
print(json.dumps({"saved": str(out)}))
'''

BARE_SCRIPT = r'''
import bpy, sys, json
from pathlib import Path

out = Path(sys.argv[sys.argv.index("--") + 1])
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
bpy.ops.wm.save_as_mainfile(filepath=str(out))
print(json.dumps({"saved": str(out)}))
'''

SHAPEKEY_SCRIPT = r'''
import bpy, sys, json
from pathlib import Path

out = Path(sys.argv[sys.argv.index("--") + 1])
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
bpy.ops.mesh.primitive_grid_add(x_subdivisions=5, y_subdivisions=5, size=2.0, location=(0, 0, 0))
grid = bpy.context.object
grid.name = "Grid"
grid.shape_key_add(name="Basis")
grid.shape_key_add(name="Morph")
bpy.ops.wm.save_as_mainfile(filepath=str(out))
print(json.dumps({"saved": str(out)}))
'''

SHAPEKEY_BASIS_SCRIPT = r'''
import bpy, sys, json
from pathlib import Path

out = Path(sys.argv[sys.argv.index("--") + 1])
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
bpy.ops.mesh.primitive_grid_add(x_subdivisions=5, y_subdivisions=5, size=2.0, location=(0, 0, 0))
grid = bpy.context.object
grid.name = "Grid"
grid.shape_key_add(name="Basis")
bpy.ops.wm.save_as_mainfile(filepath=str(out))
print(json.dumps({"saved": str(out)}))
'''

DIRTY_RENDER_SCRIPT = r'''
import bpy, sys, json
from pathlib import Path

out = Path(sys.argv[sys.argv.index("--") + 1])
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

bpy.ops.mesh.primitive_grid_add(x_subdivisions=20, y_subdivisions=20, size=2.0, location=(0, 0, 0))
grid = bpy.context.object
grid.name = "Grid"
mat = bpy.data.materials.new("dirty_mat")
mat.use_nodes = True
mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.9, 0.7, 0.5, 1.0)
grid.data.materials.append(mat)
bpy.ops.object.light_add(type="SUN", location=(2.0, -2.0, 3.0))

scene = bpy.context.scene
scene.render.resolution_percentage = 50
scene.render.pixel_aspect_x = 2.0
scene.render.pixel_aspect_y = 1.0
scene.render.use_border = True
scene.render.use_crop_to_border = True
scene.render.border_min_x = 0.0
scene.render.border_min_y = 0.0
scene.render.border_max_x = 0.5
scene.render.border_max_y = 0.5
scene.render.use_compositing = True
scene.render.use_sequencer = True
scene.render.use_multiview = True

# If compositing were allowed to run, this node tree would halve the image.
scene.use_nodes = True
tree = scene.node_tree
tree.nodes.clear()
render_layers = tree.nodes.new("CompositorNodeRLayers")
scale = tree.nodes.new("CompositorNodeScale")
scale.inputs["X"].default_value = 0.5
scale.inputs["Y"].default_value = 0.5
composite = tree.nodes.new("CompositorNodeComposite")
tree.links.new(render_layers.outputs["Image"], scale.inputs["Image"])
tree.links.new(scale.outputs["Image"], composite.inputs["Image"])

bpy.ops.wm.save_as_mainfile(filepath=str(out))
print(json.dumps({"saved": str(out)}))
'''

VERIFY_SCRIPT = r'''
import bpy, sys, json, math
from pathlib import Path

args = sys.argv[sys.argv.index("--") + 1:]
source = Path(args[0])
candidate = Path(args[1])

def load(path):
    result = bpy.ops.wm.open_mainfile(filepath=str(path))
    assert result == {"FINISHED"}, result

load(source)
src_grid = bpy.data.objects["Grid"]
src_cube = bpy.data.objects["UntouchedCube"]
src_verts = [tuple(v.co) for v in src_grid.data.vertices]
src_cube_verts = [tuple(v.co) for v in src_cube.data.vertices]
src_matrix = [list(c) for c in src_grid.matrix_world]
def weight(group, index):
    try:
        return float(group.weight(index))
    except RuntimeError:
        return 0.0
region_w = [weight(src_grid.vertex_groups["region"], i) for i in range(len(src_verts))]
protect_w = [weight(src_grid.vertex_groups["protect"], i) for i in range(len(src_verts))]

load(candidate)
cand_grid = bpy.data.objects["Grid"]
cand_cube = bpy.data.objects["UntouchedCube"]
cand_verts = [tuple(v.co) for v in cand_grid.data.vertices]
cand_cube_verts = [tuple(v.co) for v in cand_cube.data.vertices]
cand_matrix = [list(c) for c in cand_grid.matrix_world]

moved = 0
max_move = 0.0
bad_outside = 0
bad_unweighted = 0
protected_moved = 0
for i, (a, b) in enumerate(zip(src_verts, cand_verts)):
    move = math.sqrt(sum((b[j] - a[j]) ** 2 for j in range(3)))
    max_move = max(max_move, move)
    d = math.hypot(a[0], a[1])
    if move > 1e-6:
        moved += 1
        if d >= 0.5 - 1e-9:
            bad_outside += 1
        if region_w[i] <= 0.0:
            bad_unweighted += 1
    if protect_w[i] > 0.0 and move > 1e-6:
        protected_moved += 1

cube_moved = any(
    math.sqrt(sum((b[j] - a[j]) ** 2 for j in range(3))) > 1e-9
    for a, b in zip(src_cube_verts, cand_cube_verts)
)
matrix_same = src_matrix == cand_matrix

print(json.dumps({
    "moved": moved,
    "max_move": max_move,
    "bad_outside": bad_outside,
    "bad_unweighted": bad_unweighted,
    "protected_moved": protected_moved,
    "cube_moved": cube_moved,
    "matrix_same": matrix_same,
}))
'''


# ---------------------------------------------------------------------------
# inspect
# ---------------------------------------------------------------------------


def test_inspect_reports_mesh_counts_bounds_and_groups(tmp_path):
    blend = tmp_path / "fixture.blend"
    _run_blender(tmp_path, FIXTURE_SCRIPT, blend)

    result = refinement_action("inspect", {"blend_path": str(blend)}, tmp_path / "inspect")
    assert result["status"] == "ok"
    names = {obj["name"] for obj in result["objects"]}
    assert names >= {"Grid", "UntouchedCube"}

    grid = next(obj for obj in result["objects"] if obj["name"] == "Grid")
    assert grid["vertices"] == 22 * 22
    assert grid["faces"] == 21 * 21
    assert set(grid["vertex_groups"]) >= {"region", "protect"}
    low, high = grid["local_bounds"]
    assert high[0] - low[0] == pytest.approx(2.0)
    assert high[1] - low[1] == pytest.approx(2.0)

    one = refinement_action(
        "inspect", {"blend_path": str(blend), "object_name": "Grid"}, tmp_path / "inspect_one"
    )
    assert one["object_count"] == 1
    assert one["objects"][0]["name"] == "Grid"

    with pytest.raises(RuntimeError, match="not found"):
        refinement_action(
            "inspect", {"blend_path": str(blend), "object_name": "Nope"}, tmp_path / "inspect_bad"
        )


# ---------------------------------------------------------------------------
# move
# ---------------------------------------------------------------------------


def test_move_displaces_region_preserves_protected_and_other_objects(tmp_path):
    blend = tmp_path / "fixture.blend"
    _run_blender(tmp_path, FIXTURE_SCRIPT, blend)
    source_sha = _sha256(blend)

    result = refinement_action(
        "move",
        {
            "blend_path": str(blend),
            "object_name": "Grid",
            "center": [0.0, 0.0, 0.0],
            "radius": 0.5,
            "delta": [0.0, 0.0, 0.5],
            "region_group": "region",
            "protect_group": "protect",
        },
        tmp_path / "move",
    )

    assert result["status"] == "ok"
    assert result["affected_vertices"] > 0
    assert result["max_displacement"] > 0
    assert result["protected_drift"] == 0.0
    assert result["vertex_count_before"] == result["vertex_count_after"] == 22 * 22
    assert result["face_count_before"] == result["face_count_after"] == 21 * 21
    assert result["object_matrix_preserved"] is True
    assert result["non_target_mesh_objects_preserved"] is True
    assert result["candidate"] is True
    assert result["promoted"] is False

    # The source blend must be byte-for-byte untouched.
    assert _sha256(blend) == source_sha

    candidate = Path(result["candidate_path"])
    assert candidate.is_file()
    assert candidate.resolve() != blend.resolve()

    edit = json.loads(Path(result["edit_json_path"]).read_text(encoding="utf-8"))
    assert edit["input_sha256"] == source_sha
    assert edit["selection_intent"]["radius"] == 0.5
    assert edit["selection_intent"]["delta"] == [0.0, 0.0, 0.5]

    # Independent verification: reopen both files in Blender and compare meshes.
    proc = _run_blender(tmp_path, VERIFY_SCRIPT, blend, candidate)
    report = _printed_json(proc)
    assert report["moved"] > 0
    assert report["max_move"] > 0
    assert report["bad_outside"] == 0
    assert report["bad_unweighted"] == 0
    assert report["protected_moved"] == 0
    assert report["cube_moved"] is False
    assert report["matrix_same"] is True


def test_move_shared_mesh_only_changes_target_object(tmp_path):
    script = r'''
import bpy, sys, json
from pathlib import Path

out = Path(sys.argv[sys.argv.index("--") + 1])
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
bpy.ops.mesh.primitive_grid_add(x_subdivisions=9, y_subdivisions=9, size=2.0, location=(0, 0, 0))
grid = bpy.context.object
grid.name = "Target"
# Second object sharing the same mesh data (a real shared-mesh side-effect case).
other = bpy.data.objects.new("Shared", grid.data)
bpy.context.collection.objects.link(other)
other.location = (3.0, 0.0, 0.0)
region = grid.vertex_groups.new(name="region")
for v in grid.data.vertices:
    if v.co.x >= 0.0:
        region.add([v.index], 1.0, "REPLACE")
bpy.ops.wm.save_as_mainfile(filepath=str(out))
print(json.dumps({"saved": str(out)}))
'''
    blend = tmp_path / "shared.blend"
    _run_blender(tmp_path, script, blend)

    result = refinement_action(
        "move",
        {
            "blend_path": str(blend),
            "object_name": "Target",
            "center": [0.0, 0.0, 0.0],
            "radius": 2.5,
            "delta": [0.0, 0.0, 0.4],
            "region_group": "region",
        },
        tmp_path / "move_shared",
    )
    assert result["status"] == "ok"

    verify = r'''
import bpy, sys, json, math
from pathlib import Path
args = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.open_mainfile(filepath=str(args[0]))
target = bpy.data.objects["Target"]
shared = bpy.data.objects["Shared"]
target_zs = [v.co.z for v in target.data.vertices]
shared_zs = [v.co.z for v in shared.data.vertices]
print(json.dumps({
    "target_changed": max(target_zs) > 1e-6,
    "shared_changed": max((abs(z) for z in shared_zs), default=0.0) > 1e-9,
    "shared_vertices": len(shared.data.vertices),
}))
'''
    proc = _run_blender(tmp_path, verify, result["candidate_path"])
    report = _printed_json(proc)
    assert report["target_changed"] is True
    assert report["shared_changed"] is False
    assert report["shared_vertices"] == 10 * 10


def test_move_errors_surface_bad_inputs_and_zero_change_is_no_change(tmp_path):
    blend = tmp_path / "fixture.blend"
    _run_blender(tmp_path, FIXTURE_SCRIPT, blend)

    base = {
        "blend_path": str(blend),
        "object_name": "Grid",
        "center": [0.0, 0.0, 0.0],
        "radius": 0.5,
        "delta": [0.0, 0.0, 0.5],
    }

    with pytest.raises(RuntimeError, match="not found"):
        refinement_action("move", {**base, "object_name": "Nope"}, tmp_path / "bad_obj")

    with pytest.raises(RuntimeError, match="vertex group"):
        refinement_action("move", {**base, "region_group": "nope"}, tmp_path / "bad_region")

    with pytest.raises(RuntimeError, match="radius"):
        refinement_action("move", {**base, "radius": 0.0}, tmp_path / "bad_radius")

    no_change = refinement_action(
        "move", {**base, "delta": [0.0, 0.0, 0.0]}, tmp_path / "zero_delta"
    )
    assert no_change["status"] == "no_change"
    assert no_change["affected_vertices"] == 0
    assert no_change["max_displacement"] == 0.0


def test_move_rejects_nonbasis_shape_keys(tmp_path):
    blend = tmp_path / "shapekey.blend"
    _run_blender(tmp_path, SHAPEKEY_SCRIPT, blend)

    with pytest.raises(RuntimeError, match="shape keys"):
        refinement_action(
            "move",
            {
                "blend_path": str(blend),
                "object_name": "Grid",
                "center": [0.0, 0.0, 0.0],
                "radius": 0.5,
                "delta": [0.0, 0.0, 0.2],
            },
            tmp_path / "shapekey_move",
        )


def test_move_rejects_basis_only_shape_key(tmp_path):
    blend = tmp_path / "shapekey_basis.blend"
    _run_blender(tmp_path, SHAPEKEY_BASIS_SCRIPT, blend)
    source_sha = _sha256(blend)

    with pytest.raises(RuntimeError, match="shape keys"):
        refinement_action(
            "move",
            {
                "blend_path": str(blend),
                "object_name": "Grid",
                "center": [0.0, 0.0, 0.0],
                "radius": 0.5,
                "delta": [0.0, 0.0, 0.2],
            },
            tmp_path / "shapekey_basis_move",
        )

    assert _sha256(blend) == source_sha


def test_move_rejects_candidate_path_equal_to_input(tmp_path):
    blend = tmp_path / "candidate.blend"
    _run_blender(tmp_path, FIXTURE_SCRIPT, blend)
    source_sha = _sha256(blend)

    with pytest.raises(ValueError, match="input blend"):
        refinement_action(
            "move",
            {
                "blend_path": str(blend),
                "object_name": "Grid",
                "center": [0.0, 0.0, 0.0],
                "radius": 0.5,
                "delta": [0.0, 0.0, 0.2],
            },
            tmp_path,
        )

    assert _sha256(blend) == source_sha


def test_move_rejects_existing_candidate_blend(tmp_path):
    blend = tmp_path / "fixture.blend"
    _run_blender(tmp_path, FIXTURE_SCRIPT, blend)
    source_sha = _sha256(blend)

    output_dir = tmp_path / "move_existing"
    output_dir.mkdir()
    existing = output_dir / "candidate.blend"
    existing.write_bytes(b"prior evidence")

    with pytest.raises(FileExistsError, match="existing candidate"):
        refinement_action(
            "move",
            {
                "blend_path": str(blend),
                "object_name": "Grid",
                "center": [0.0, 0.0, 0.0],
                "radius": 0.5,
                "delta": [0.0, 0.0, 0.2],
            },
            output_dir,
        )

    assert existing.read_bytes() == b"prior evidence"
    assert _sha256(blend) == source_sha


def test_wrapper_fails_on_nonzero_exit_even_with_result_file(tmp_path, monkeypatch):
    import mechharness.refine as refine_mod

    blend = tmp_path / "fixture.blend"
    _run_blender(tmp_path, FIXTURE_SCRIPT, blend)

    output_dir = tmp_path / "nonzero"
    output_dir.mkdir()

    def fake_run(command, **kwargs):
        (output_dir / "result.json").write_text(
            json.dumps({"status": "ok", "action": "move"}), encoding="utf-8"
        )
        return subprocess.CompletedProcess(command, returncode=1)

    monkeypatch.setattr(refine_mod.subprocess, "run", fake_run)

    with pytest.raises(RuntimeError, match="non-zero return code 1"):
        refinement_action(
            "move",
            {
                "blend_path": str(blend),
                "object_name": "Grid",
                "center": [0.0, 0.0, 0.0],
                "radius": 0.5,
                "delta": [0.0, 0.0, 0.2],
            },
            output_dir,
        )


# ---------------------------------------------------------------------------
# render
# ---------------------------------------------------------------------------


def test_render_candidate_matches_pinhole_projection(tmp_path):
    blend = tmp_path / "fixture.blend"
    _run_blender(tmp_path, FIXTURE_SCRIPT, blend)

    moved = refinement_action(
        "move",
        {
            "blend_path": str(blend),
            "object_name": "Grid",
            "center": [0.0, 0.0, 0.0],
            "radius": 0.5,
            "delta": [0.0, 0.0, 0.5],
            "region_group": "region",
            "protect_group": "protect",
        },
        tmp_path / "render_move",
    )
    assert moved["status"] == "ok"

    camera_spec = _camera_spec()
    camera_path = tmp_path / "camera.json"
    camera_path.write_text(json.dumps(camera_spec), encoding="utf-8")

    probes = [
        [0.0, 0.0, 0.1],
        [0.4, 0.3, 0.2],
        [-0.5, 0.2, 0.15],
        [0.0, 0.0, 0.35],
    ]

    result = refinement_action(
        "render",
        {
            "blend_path": moved["candidate_path"],
            "camera_path": str(camera_path),
            "projection_probe": probes,
        },
        tmp_path / "render",
    )

    assert result["status"] == "ok"
    assert result["width"] == camera_spec["width"]
    assert result["height"] == camera_spec["height"]
    assert result["light_fallback"] is False
    assert result["material_fallback"] is False
    assert result["blend_sha256"] == _sha256(Path(moved["candidate_path"]))
    assert result["camera_sha256"] == _sha256(camera_path)

    image = Image.open(result["render_path"])
    assert image.mode == "RGBA"
    assert image.size == (camera_spec["width"], camera_spec["height"])
    alpha = image.getchannel("A")
    assert (np.asarray(alpha) == 0).any(), "expected transparent background somewhere"

    # Independently verify Blender's actual projection against the CV formula.
    R = np.asarray(camera_spec["world_to_camera_R"], dtype=float)
    t = np.asarray(camera_spec["world_to_camera_t"], dtype=float)
    f = camera_spec["focal_px"]
    cx, cy = camera_spec["principal_px"]
    for probe, got in zip(probes, result["projection_probe"]):
        assert got["world"] == probe
        cam = R @ np.asarray(probe, dtype=float) + t
        assert cam[2] > 0
        expected = [cx + f * cam[0] / cam[2], cy + f * cam[1] / cam[2]]
        assert got["pixel"][0] == pytest.approx(expected[0], abs=0.2)
        assert got["pixel"][1] == pytest.approx(expected[1], abs=0.2)


def test_render_adds_reported_fallback_when_scene_is_bare(tmp_path):
    blend = tmp_path / "bare.blend"
    _run_blender(tmp_path, BARE_SCRIPT, blend)

    camera_path = tmp_path / "camera.json"
    camera_path.write_text(json.dumps(_camera_spec()), encoding="utf-8")

    result = refinement_action(
        "render",
        {
            "blend_path": str(blend),
            "camera_path": str(camera_path),
        },
        tmp_path / "render_bare",
    )
    assert result["status"] == "ok"
    assert result["light_fallback"] is True
    assert result["material_fallback"] is True
    image = Image.open(result["render_path"])
    assert image.size == (_camera_spec()["width"], _camera_spec()["height"])


def test_render_ignores_dirty_scene_render_settings(tmp_path):
    blend = tmp_path / "dirty.blend"
    _run_blender(tmp_path, DIRTY_RENDER_SCRIPT, blend)

    # Unequal width/height and a shifted principal point exercise the pinhole
    # math independently of the dirty resolution/aspect/border settings.
    rotation = _rot_z(math.radians(18.0)) @ _rot_x(math.radians(-9.0))
    center = np.array([0.1, -0.2, -2.6])
    translation = (-(rotation @ center)).tolist()
    camera_spec = {
        "kind": "pinhole",
        "width": 421,
        "height": 217,
        "focal_px": 251.0,
        "principal_px": [281.0, 139.0],
        "world_to_camera_R": rotation.tolist(),
        "world_to_camera_t": translation,
    }
    camera_path = tmp_path / "camera_dirty.json"
    camera_path.write_text(json.dumps(camera_spec), encoding="utf-8")

    probes = [
        [0.0, 0.0, 0.1],
        [0.6, -0.4, 0.3],
        [-0.7, 0.3, 0.2],
    ]

    result = refinement_action(
        "render",
        {
            "blend_path": str(blend),
            "camera_path": str(camera_path),
            "projection_probe": probes,
        },
        tmp_path / "render_dirty",
    )

    assert result["status"] == "ok"
    assert result["width"] == camera_spec["width"]
    assert result["height"] == camera_spec["height"]

    image = Image.open(result["render_path"])
    assert image.mode == "RGBA"
    assert image.size == (camera_spec["width"], camera_spec["height"])

    R = np.asarray(camera_spec["world_to_camera_R"], dtype=float)
    t = np.asarray(camera_spec["world_to_camera_t"], dtype=float)
    f = camera_spec["focal_px"]
    cx, cy = camera_spec["principal_px"]
    for probe, got in zip(probes, result["projection_probe"]):
        cam = R @ np.asarray(probe, dtype=float) + t
        assert cam[2] > 0
        expected = [cx + f * cam[0] / cam[2], cy + f * cam[1] / cam[2]]
        assert got["pixel"][0] == pytest.approx(expected[0], abs=0.2)
        assert got["pixel"][1] == pytest.approx(expected[1], abs=0.2)


def test_render_rejects_invalid_camera(tmp_path):
    blend = tmp_path / "fixture.blend"
    _run_blender(tmp_path, FIXTURE_SCRIPT, blend)

    def write_camera(overrides, name="camera.json"):
        spec = _camera_spec()
        spec.update(overrides)
        path = tmp_path / name
        path.write_text(json.dumps(spec), encoding="utf-8")
        return path

    bad_r = write_camera(
        {"world_to_camera_R": [[1, 0, 0], [0, 1, 0], [0, 0, 0.5]]}, "camera_bad_r.json"
    )
    with pytest.raises(RuntimeError, match="orthonormal"):
        refinement_action(
            "render", {"blend_path": str(blend), "camera_path": str(bad_r)}, tmp_path / "r_bad_r"
        )

    bad_dim = write_camera({"width": 0}, "camera_bad_dim.json")
    with pytest.raises(RuntimeError, match="positive"):
        refinement_action(
            "render", {"blend_path": str(blend), "camera_path": str(bad_dim)}, tmp_path / "r_bad_dim"
        )

    bad_focal = write_camera({"focal_px": 0.0}, "camera_bad_focal.json")
    with pytest.raises(RuntimeError, match="focal_px"):
        refinement_action(
            "render", {"blend_path": str(blend), "camera_path": str(bad_focal)}, tmp_path / "r_bad_focal"
        )
