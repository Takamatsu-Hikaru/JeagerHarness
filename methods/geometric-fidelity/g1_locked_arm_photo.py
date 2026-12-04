"""Inspect the final G1 arm with the archived perspective fit and photo marks."""

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from mechharness.runtime import Runtime


CASES = {"225549": 84, "225602": 61}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def find_object(frame, names):
    for name in names:
        matches = [obj for obj in frame["objects"] if obj["object"] == name]
        if len(matches) == 1:
            return matches[0]
    raise ValueError(f"cannot identify {names} in actual Blender export")


def camera_project(points, fit):
    rotation = np.asarray(fit["world_to_image_rotation"])
    q = (np.asarray(points) - fit["location_mm"]) @ rotation.T
    if np.any(q[..., 2] <= 0):
        raise ValueError("projection requires all points in front of camera")
    return q[..., :2] * np.asarray(fit["focal_pixels"]) / q[..., 2, None] + fit["principal_point_pixels"]


def bbox_center(obj):
    return (np.asarray(obj["min_world"]) + obj["max_world"]) / 2


def run_case(runtime, out, frame_no, fit, reg, arm_dir, mesh_dir, frames, code):
    scene = frames[str(frame_no)]
    # Physical wrist lamp housing and approximate foil badge center. The
    # reference mark represents the dominant footprint of each feature.
    lamp = find_object(scene, ("L • elliptical chrome wrist-lamp bezel",))
    badge = find_object(scene, ("upper_arm_L • shoulder foil • die-cut silver edge",))
    observations = fit["current_pose_fit"]["photo_pixels"]
    projected_points = {name: camera_project(bbox_center(obj), fit).tolist()
                        for name, obj in {"lamp": lamp, "badge": badge}.items()}
    alignment_rms = fit["reprojection_rms_crop_px"]
    check = runtime.engineering("geometry", {"views": [{"id": code, "alignment_note": (
        f"independent cab-window perspective fit; prior matching pose frame {frame_no}, anchor RMS {alignment_rms:.1f}px"),
        "landmarks": [{"id": key, "reference": observations[key], "candidate": point}
                      for key, point in projected_points.items()]}]})
    with np.load(mesh_dir / scene["file"]) as archive:
        triangles = archive["triangles"]
        group = np.asarray(scene["groups"])[archive["group_indices"]]
    image_size = tuple(fit["photo_size_pixels"])
    photo = Image.open(arm_dir / reg["full_source"]).convert("RGB")
    scale, (dx, dy) = reg["scale"], reg["offset_xy"]
    photo = photo.transform(image_size, Image.Transform.AFFINE, (1 / scale, 0, -dx / scale, 0, 1 / scale, -dy / scale),
                            resample=Image.Resampling.BICUBIC)
    proposed = Image.new("RGB", image_size, "#171e28")
    draw = ImageDraw.Draw(proposed)
    # Isolate the diagnostic groups rather than allow unrelated adjacent
    # geometry, including a different leg stage, to supply a strong edge.
    for part, color in (("torso", "#65778a"), ("cab_front_hatch", "#718598"), ("upper_arm_L", "#9c2830"), ("forearm_L", "#df4650")):
        for tri in camera_project(triangles[group == part], fit).reshape(-1, 6).tolist():
            draw.polygon(tri, fill=color)
    for image, points in ((photo, observations), (proposed, projected_points)):
        ink = ImageDraw.Draw(image)
        for key, (x, y) in points.items():
            ink.ellipse((x - 6, y - 6, x + 6, y + 6), outline="#ffbf64" if key == "badge" else "#64e9ff", width=3)
    width, height = image_size
    board = Image.new("RGB", (width * 2 + 24, height + 55), "#141c27")
    board.paste(photo, (8, 46))
    board.paste(proposed, (width + 16, 46))
    label = ImageDraw.Draw(board)
    label.text((12, 11), f"Original {code}", fill="white", font_size=18)
    label.text((width + 20, 11), f"Delivered G1 frame {frame_no} | cab anchor RMS {alignment_rms:.1f} px", fill="white", font_size=17)
    board_path = out / f"{code}-locked-perspective.png"
    board.save(board_path)
    return {"observation": check, "frame": frame_no, "image": str(board_path), "reference_points_px": observations,
            "delivery_points_px": projected_points, "cab_anchor_fit_rms_px": alignment_rms,
            "scope": "photo-space landmark diagnostic, residual scale is similar to local feature errors; pose and optics not independently calibrated"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arm-evidence", required=True, type=Path)
    parser.add_argument("--mesh-export", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    fits = read(args.arm_evidence / "fixed-cab-camera.json")
    regs = read(args.arm_evidence / "source-registration.json")
    metadata = read(args.mesh_export / "meshes.json")
    runtime = Runtime(out / "harness")
    result = {code: run_case(runtime, out, frame, fits[code], regs[code], args.arm_evidence, args.mesh_export,
                             metadata["frames"], code) for code, frame in CASES.items()}
    (out / "locked-arm-photo-verification.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
