"""Real Blender local-topology candidate audit and explicit promotion tests."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mechharness.feedback import external_candidate
from mechharness.refine import find_blender_executable, refinement_action


@pytest.fixture(scope="module")
def assets(tmp_path_factory):
    folder = tmp_path_factory.mktemp("candidate-assets")
    script = folder / "assets.py"
    script.write_text('''
import bpy, sys
from pathlib import Path
out=Path(sys.argv[-1])
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
bpy.ops.mesh.primitive_cube_add(size=.3);target=bpy.context.object;target.name='Target'
bpy.ops.mesh.primitive_cube_add(size=.2, location=(.5,0,0));protected=bpy.context.object;protected.name='Protected'
mat=bpy.data.materials.new('protected paint');mat.use_nodes=True;protected.data.materials.append(mat)
bpy.ops.object.light_add(type='SUN');bpy.context.object.name='Light'
bpy.context.scene.world.use_nodes=True
base=out/'base.blend';bpy.ops.wm.save_as_mainfile(filepath=str(base))
for variant in ['local', 'transform', 'geometry', 'material', 'global', 'added', 'same']:
    bpy.ops.wm.open_mainfile(filepath=str(base))
    target=bpy.data.objects['Target'];protected=bpy.data.objects['Protected']
    if variant!='same':
        for obj in bpy.context.selected_objects:obj.select_set(False)
        target.select_set(True);bpy.context.view_layer.objects.active=target
        bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.subdivide(number_cuts=1);bpy.ops.object.mode_set(mode='OBJECT')
        target.data.vertices[0].co.z+=.02
    if variant=='transform':protected.location.x+=.1
    if variant=='geometry':protected.data.vertices[0].co.x+=.01
    if variant=='material':protected.data.materials[0].node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.09
    if variant=='global':bpy.context.scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.2
    if variant=='added':
        bpy.ops.mesh.primitive_cube_add(size=.1,location=(0,.2,0));bpy.context.object.name='Target_Detail'
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(variant+'.blend')))
''', encoding="utf-8")
    result = subprocess.run([str(find_blender_executable()), "--background", "--factory-startup", "--python-exit-code", "1",
                             "--python", str(script), "--", str(folder)], capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stdout + result.stderr
    return folder


def source(assets):
    path = assets / "base.blend"
    return {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def request(assets, variant, allowed=None):
    return {"candidate_path": str(assets / (variant + ".blend")), "source_sha256": source(assets)["sha256"],
            "allowed_objects": allowed or ["Target"]}


def test_real_topology_change_and_added_object_are_scoped(assets, tmp_path):
    report = external_candidate(request(assets, "added", ["Target", "Target_*"]), source(assets), tmp_path)
    changes = {c["name"]: c for c in report["changed_objects"]}
    assert set(changes) == {"Target", "Target_Detail"}
    assert "raw_mesh" in changes["Target"]["fields"]
    assert changes["Target_Detail"]["change"] == "added"
    assert report["protection_pass"] and not report["accepted"]
    assert report["candidate_path"] != str(assets / "added.blend")


@pytest.mark.parametrize("variant", ["transform", "geometry", "material", "global", "added"])
def test_protected_changes_are_rejected_from_actual_blends(assets, tmp_path, variant):
    with pytest.raises(ValueError, match="protected objects/global"):
        external_candidate(request(assets, variant), source(assets), tmp_path)
    audit = json.loads((tmp_path / "geometry-audit.json").read_text())
    if variant == "global": assert not audit["global_state_unchanged"]
    else: assert audit["unauthorized_objects"]


def test_lineage_declaration_must_name_current_source(assets, tmp_path):
    with pytest.raises(ValueError, match="source_sha256"):
        external_candidate({**request(assets, "local"), "source_sha256": "stale"}, source(assets), tmp_path)
    assert not list(tmp_path.iterdir())


def test_external_candidate_uses_original_feedback_and_explicit_review(assets, tmp_path):
    camera = tmp_path / "camera.json"
    camera.write_text(json.dumps({"kind": "pinhole", "width": 64, "height": 64, "focal_px": 60,
        "principal_px": [32, 32], "world_to_camera_R": [[1,0,0],[0,-1,0],[0,0,-1]], "world_to_camera_t": [0,0,1]}))
    reference = tmp_path / "original.png"; Image.new("RGB", (64,64), "white").save(reference)
    begin = refinement_action("feedback", {"operation": "begin", "blend_path": source(assets)["path"],
        "reference_path": str(reference), "camera_path": str(camera), "preview": {"samples": 1, "clay": True},
        "required_metrics": ["changed_objects"]}, tmp_path / "session")
    common = {"session_path": begin["session_path"]}
    intent = {"reference_observation": "test fixture, no likeness claim", "target_change": "replace local topology",
              "protect": "Protected object and lighting", "acceptance": "geometry scope and explicit review"}
    trial_request = {**common, "operation": "trial", "expected_revision": 0, "intent": intent, **request(assets, "local")}
    with pytest.raises(ValueError, match="exactly one"):
        refinement_action("feedback", {**trial_request, "edit": {}}, tmp_path / "invalid")
    trial = refinement_action("feedback", trial_request, tmp_path / "trial")
    assert trial["current"] == begin["current"] and len(trial["pending"]) == 1
    assert set(trial["pending"][0]["previews"]) == {"reference_view", "clay_reference"}
    assert Path(trial["pending"][0]["comparisons"]["reference_before_after"]).is_file()
    review = {**common, "operation": "review", "expected_revision": 1, "trial_id": trial["trial_id"], "decision": "accept"}
    with pytest.raises(ValueError, match="observations"):
        refinement_action("feedback", review, tmp_path / "missing-review")
    observations = {"reference_comparison": "fixture only", "depth_and_neighbors": "protected geometry checked",
                    "protection": "actual Blender audit passed", "next_step": "test completed, not head acceptance"}
    measurement = tmp_path / "measurement.json"
    measurement.write_text(json.dumps({"candidate_sha256": trial["edit"]["candidate_sha256"],
        "metrics": {"changed_objects": {"status": "pass", "value": len(trial["edit"]["changed_objects"])}}}))
    accepted = refinement_action("feedback", {**review, "observations": observations,
        "measurement_path": str(measurement)}, tmp_path / "review")
    assert accepted["current"]["path"] == trial["edit"]["candidate_path"]
    assert accepted["pending"] == []


def test_resaved_unchanged_asset_is_no_change(assets, tmp_path):
    report = external_candidate(request(assets, "same"), source(assets), tmp_path)
    assert report["status"] == "no_change" and not report["changed_objects"]
