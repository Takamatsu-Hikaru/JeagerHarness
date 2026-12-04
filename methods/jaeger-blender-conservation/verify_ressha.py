"""Verify actual final Ressha door groups and a disposable corrupted copy."""

import argparse
import json
import subprocess
from pathlib import Path

from mechharness.blender_conservation import audit_blender_conservation, review_blender_conservation
from mechharness.refine import find_blender_executable


def door_spec(blend_path):
    parts, coupled, checks = [], [], []
    for side, tag in ((-1, "L"), (1, "R")):
        anchor = f"HEAD_door_{tag}"
        carrier = f"black rotating door carrier {side}"
        panel = f"DOOR_panel_frame_{side}"
        mesh_names = [f"door {label} {side}" for label in (
            "front recessed fastener", "lower field", "moulded silver", "upper recessed field",
        )]
        mesh_names += [f"door leading mould rib {side} {index}" for index in range(4)]
        mesh_names += [f"door raised border {side} {height}" for height in (16.0, 2.5)]
        parts.extend([{"root": carrier, "anchor": anchor, "expected_meshes": [carrier]},
                      {"root": panel, "anchor": anchor, "expected_meshes": mesh_names}])
        coupled.append({"leader": carrier, "follower": panel})
        checks.append({"moving": anchor, "relative_to": "HEAD_sculpture",
                       "axis": [0, 0, 1], "samples": {"188": 0, "195": side * 50, "200": side * 100},
                       "max_step_deg": 15,
                       "max_pivot_drift": 3e-5})
    return {
        "blend_path": str(blend_path), "start_frame": 188, "end_frame": 200,
        "parts": parts, "coupled": coupled, "joint_checks": checks, "linear_tolerance": 3e-5,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blend", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    source = arguments.blend.resolve(strict=True)
    root = arguments.output.resolve()
    root.mkdir(parents=True, exist_ok=True)
    spec = door_spec(source)
    clean = review_blender_conservation(spec, root / "positive")
    if clean["status"] != "pass" or clean["summary"]["mesh_count_by_part"] != {
        "black rotating door carrier -1": 1, "DOOR_panel_frame_-1": 10,
        "black rotating door carrier 1": 1, "DOOR_panel_frame_1": 10,
    }:
        raise RuntimeError(f"the released door did not pass the declared acceptance scope: {clean['evidence_path']}")

    altered = root / "deliberately-corrupted.blend"
    with (root / "inject-negative.log").open("wb") as log:
        subprocess.run([
            str(find_blender_executable()), "--background", "--factory-startup", "--disable-autoexec",
            "--python-exit-code", "1", "--python", str(Path(__file__).with_name("inject_ressha_faults.py")),
            "--", str(source), str(altered),
        ], stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, timeout=120, check=True)
    negative = review_blender_conservation(
        {**spec, "blend_path": str(altered), "reference_blend_path": str(source)}, root / "negative"
    )
    expected = {
        ("mesh_membership", 188, "DOOR_panel_frame_1"),
        ("visibility_changed_or_disabled", 194, "black rotating door carrier 1"),
        ("part_left_rigid_anchor", 194, "DOOR_panel_frame_-1"),
        ("coupling_relative_pose_changed", 194, "DOOR_panel_frame_-1"),
        ("evaluated_geometry_changed", 194, "door upper recessed field -1"),
        ("world_scale_shear_or_reflection", 194, "door leading mould rib -1 0"),
    }
    observed = {(item["code"], item["frame"], item["subject"]) for item in negative["issues"]}
    if negative["status"] != "fail" or not expected <= observed:
        raise RuntimeError(f"negative fixture was not fully detected, missing {expected - observed}")
    observed_frames = json.loads(Path(clean["evaluated_path"]).read_text(encoding="utf-8"))
    observed_frames["candidate"]["frames"] = [
        row for row in observed_frames["candidate"]["frames"] if row["frame"] != 194
    ]
    missing_frame = audit_blender_conservation(observed_frames, spec)
    if missing_frame["status"] != "fail" or missing_frame["issues"][0]["code"] != "frame_coverage":
        raise RuntimeError("incomplete evaluated export did not fail frame coverage")
    output = root / "verification.json"
    output.write_text(json.dumps({
        "status": "pass",
        "positive": {"status": clean["status"], "summary": clean["summary"], "path": clean["evidence_path"]},
        "negative": {"status": negative["status"], "expected_detected": sorted(expected), "path": negative["evidence_path"]},
        "incomplete_export": {"status": missing_frame["status"], "frame_coverage": missing_frame["issues"][0]},
    }, indent=2), encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
