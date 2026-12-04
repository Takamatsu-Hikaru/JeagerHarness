import copy
import json
import math

import numpy as np
import pytest

from mechharness.blender_conservation import audit_blender_conservation


def pose(angle=0, shift=0, scale=1):
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return [[scale * c, -s, 0, shift], [scale * s, c, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]


def frame(i, angle):
    joint = pose(angle)
    panel = (np.array(joint) @ np.array(pose(shift=2))).tolist()
    mesh = {"geometry_hash": "actual-fingerprint", "vertices": 4, "faces": 2,
            "viewport_visible": True, "render_enabled": True}
    return {
        "frame": i, "anchors": {"joint": joint, "base": pose()},
        "groups": {
            "carrier": {"matrix": joint, "meshes": [{**mesh, "name": "arm", "matrix": joint}]},
            "door": {"matrix": panel, "meshes": [{**mesh, "name": "gray shell", "matrix": panel}]},
        },
    }


def fixture():
    spec = {
        "start_frame": 1, "end_frame": 3,
        "parts": [{"root": "carrier", "anchor": "joint"}, {"root": "door", "anchor": "joint"}],
        "coupled": [{"leader": "carrier", "follower": "door"}],
        "joint_checks": [{"moving": "joint", "relative_to": "base", "axis": [0, 0, 1],
                          "samples": {"1": 0, "2": -45, "3": -90}, "max_step_deg": 46}],
        # The fixture turns 45 degrees per frame on purpose; the default root step limit is 30.
        "max_root_step_deg": 46,
    }
    frames = [frame(1, 0), frame(2, -45), frame(3, -90)]
    data = {"candidate": {"source": "model.blend", "frames": frames},
            "reference": copy.deepcopy(frames[0]), "reference_source": "model.blend"}
    return spec, data


def test_required_frame_coverage_and_signed_joint_rotation():
    spec, data = fixture()
    good = audit_blender_conservation(data, spec)
    assert good["status"] == "pass"
    data["candidate"]["frames"][2] = frame(3, 90)
    data["candidate"]["frames"].pop(1)
    bad = audit_blender_conservation(data, spec)
    assert bad["status"] == "fail"
    # Dropping frame 2 makes the roots turn 90 degrees in one step, which the root step limit also reports.
    assert {issue["code"] for issue in bad["issues"]} == {
        "frame_coverage", "joint_angle_jump", "joint_angle_target", "root_pose_jump"}


def test_independent_geometry_and_attachment_issues_are_attributed_to_the_frame():
    spec, data = fixture()
    altered = data["candidate"]["frames"][1]["groups"]["door"]
    altered["matrix"] = pose(-45, shift=3)
    altered["meshes"][0].update(geometry_hash="changed", matrix=pose(-45, scale=0), render_enabled=False)
    altered["meshes"].append({**altered["meshes"][0], "name": "extra"})
    issues = audit_blender_conservation(data, spec)["issues"]
    assert {issue["frame"] for issue in issues} == {2}
    assert {issue["code"] for issue in issues} == {
        "mesh_membership", "part_left_rigid_anchor", "evaluated_geometry_changed", "visibility_changed_or_disabled",
        "world_scale_shear_or_reflection", "mesh_left_rigid_part", "coupling_relative_pose_changed",
    }


def test_native_pose_comparison_can_reject_an_equally_rigid_wrong_pose(tmp_path):
    spec, data = fixture()
    track = tmp_path / "poses.json"
    track.write_text(json.dumps({
        "units": "mm", "frames": [{"frame": i, "transforms": {"motion": pose(angle)}}
                                   for i, angle in ((1, 0), (2, -30), (3, -90))],
    }), encoding="utf-8")
    spec["expected_poses"] = {"path": str(track), "nodes": {"joint": "motion"}}
    result = audit_blender_conservation(data, spec)
    assert result["status"] == "fail"
    assert [(row["code"], row["frame"], row["subject"]) for row in result["issues"]] == [
        ("does_not_follow_native_cad_pose", 2, "joint")
    ]


def test_scene_inventory_does_not_accept_unassigned_or_newly_excluded_meshes():
    spec, data = fixture()
    spec["audit_scene_meshes"] = True
    for row in [data["reference"], *data["candidate"]["frames"]]:
        row["scene_mesh_inventory"] = ["arm", "gray shell"]
        row["excluded_scene_meshes"] = []
    data["candidate"]["frames"][1]["scene_mesh_inventory"].append("unassigned")
    data["candidate"]["frames"][2]["excluded_scene_meshes"].append("hidden bypass")
    result = audit_blender_conservation(data, spec)
    assert result["status"] == "fail"
    assert [(issue["frame"], issue["code"]) for issue in result["issues"]] == [
        (2, "ungrouped_scene_meshes"), (3, "excluded_mesh_inventory_changed"),
    ]


def unanchored(bounds=True):
    spec, data = fixture()
    spec["parts"] = [{"root": "carrier"}, {"root": "door"}]
    spec["coupled"], spec["joint_checks"] = [], []
    if bounds:
        for row in [data["reference"], *data["candidate"]["frames"]]:
            for group in row["groups"].values():
                for mesh in group["meshes"]:
                    mesh["bounds"] = [[-2, -1, -1], [2, 1, 1]]
    return spec, data


def teleport(data, frame_index=1, shift=500):
    """Move the door 500 units for one frame without rotating it differently."""
    door = data["candidate"]["frames"][frame_index]["groups"]["door"]
    moved = np.array(door["matrix"], dtype=float)
    moved[0, 3] += shift
    door["matrix"] = moved.tolist()
    door["meshes"][0]["matrix"] = moved.tolist()


def test_unanchored_part_teleport_fails_against_size_relative_step_limit():
    spec, data = unanchored()
    teleport(data)
    result = audit_blender_conservation(data, spec)
    assert result["status"] == "fail"
    jumps = [(row["frame"], row["subject"]) for row in result["issues"] if row["code"] == "root_pose_jump"]
    assert jumps == [(2, "door"), (3, "door")]
    assert result["summary"]["root_step_limits"]["door"]["translation_source"] == "size_fraction"


def test_explicit_root_step_limit_works_without_mesh_bounds():
    spec, data = unanchored(bounds=False)
    teleport(data)
    spec["max_root_step"] = 10
    assert audit_blender_conservation(data, spec)["status"] == "fail"
    spec.pop("max_root_step")
    result = audit_blender_conservation(data, spec)
    # No bounds and no explicit limit: translation continuity is not claimed, and the parts are
    # unconstrained, so the run is not a pass.
    assert result["status"] == "not_checked"
    assert result["coverage"]["root_step_translation_not_checked"] == ["carrier", "door"]


def test_unconstrained_parts_are_not_a_plain_pass():
    spec, data = unanchored()
    result = audit_blender_conservation(data, spec)
    assert result["issues"] == []
    assert result["status"] == "not_checked"
    assert result["coverage"]["pose_unconstrained_parts"] == ["carrier", "door"]
    anchored_spec, anchored = fixture()
    assert audit_blender_conservation(anchored, anchored_spec)["coverage"]["pose_unconstrained_parts"] == []


def test_root_rotation_jump_uses_default_limit():
    spec, data = unanchored()
    spec.pop("max_root_step_deg")
    for index, angle in ((0, 0), (1, -10), (2, -20)):
        row = data["candidate"]["frames"][index]["groups"]
        for name in ("carrier", "door"):
            row[name]["matrix"] = row[name]["meshes"][0]["matrix"] = pose(angle)
    data["reference"] = copy.deepcopy(data["candidate"]["frames"][0])
    assert audit_blender_conservation(data, spec)["issues"] == []
    flipped = data["candidate"]["frames"][2]["groups"]["door"]
    flipped["matrix"] = flipped["meshes"][0]["matrix"] = pose(-90)
    issues = audit_blender_conservation(data, spec)["issues"]
    assert [(row["code"], row["frame"], row["subject"]) for row in issues] == [("root_pose_jump", 3, "door")]
    assert issues[0]["rotation_deg"] == pytest.approx(80.0)
