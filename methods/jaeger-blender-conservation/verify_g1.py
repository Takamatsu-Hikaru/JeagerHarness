"""Use actual Blender evaluation to compare G1 arm bodies with their CAD basis."""

import argparse
import json
from pathlib import Path

from mechharness.blender_conservation import review_blender_conservation


G1_GROUPS = {
    "cab_front_hatch": 35, "fist_L": 1, "fist_R": 1, "foot_L": 2, "foot_R": 2, "forearm_L": 26,
    "forearm_R": 26, "front_wheel_L": 15, "front_wheel_R": 15, "head": 10, "head_hatch": 3,
    "legs": 2, "rear_wheel_L_1": 15, "rear_wheel_L_2": 15, "rear_wheel_R_1": 15, "rear_wheel_R_2": 15,
    "shin_L": 9, "shin_R": 9, "thigh_L": 5, "thigh_R": 5, "torso": 87, "upper_arm_L": 56, "upper_arm_R": 56,
}


def arm_spec(project):
    project = Path(project).resolve()
    parts = ("upper_arm_L", "forearm_L", "upper_arm_R", "forearm_R")
    return {
        "blend_path": str(project / "output/optimus-g1-classic.blend"),
        "start_frame": 75,
        "end_frame": 123,
        "parts": [{"root": name} for name in parts],
        "exclude_if_property": "CAD inspection mesh",
        "expected_poses": {
            "path": str(project / "cad/poses.json"),
            "nodes": {name: name for name in parts},
        },
        "linear_tolerance": 0.001,
    }


def whole_g1_spec(project):
    scene = arm_spec(project)
    track = Path(scene["expected_poses"]["path"])
    canonical_parts = json.loads(track.read_text(encoding="utf-8-sig"))["frames"][0]["transforms"]
    return {
        **scene,
        "parts": [{"root": name} for name in G1_GROUPS],
        "start_frame": 1, "end_frame": 185, "audit_scene_meshes": True,
        "expected_poses": {"path": str(track), "nodes": {name: name for name in canonical_parts}},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--all-parts", action="store_true")
    parser.add_argument("--candidate", type=Path, help="Audit a candidate against the original scene's first frame")
    arguments = parser.parse_args()
    build_spec = whole_g1_spec if arguments.all_parts else arm_spec
    spec = build_spec(arguments.project)
    if arguments.candidate:
        spec = {**spec, "blend_path": str(arguments.candidate.resolve()), "reference_blend_path": spec["blend_path"]}
    result = review_blender_conservation(spec, arguments.output)
    expected_counts = G1_GROUPS if arguments.all_parts else {
        name: count for name, count in G1_GROUPS.items() if name.startswith(("upper_arm_", "forearm_"))
    }
    passed = result["status"] == "pass" and result["summary"]["mesh_count_by_part"] == expected_counts
    print(json.dumps({"status": "pass" if passed else "fail", "evidence_path": result["evidence_path"]}, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
