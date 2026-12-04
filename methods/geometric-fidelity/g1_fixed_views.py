"""Measure fixed-size Blender geometry evidence and compare G1 wrist reach to OP-11."""

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from mechharness.raster import rasterize_silhouette
from mechharness.runtime import Runtime


VIEWS = {"front": ((0, 1, 0), (0, 0, 1)), "right": ((1, 0, 0), (0, 0, 1)),
         "top": ((0, 0, 1), (0, 1, 0))}
FRAME = {"center_mm": [0, -25, 85], "mm_per_px": .25, "size_px": [880, 760]}
PARTS = {"assembly": None, "forearm_L": "forearm_L", "forearm_R": "forearm_R"}


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_meshes(directory, metadata):
    with np.load(directory / metadata["file"]) as data:
        triangles = data["triangles"]
        groups = np.asarray(metadata["groups"])[data["group_indices"]]
    return triangles, groups


def silhouette_set(out, candidate, triangles, groups):
    paths = {}
    for name, (direction, up) in VIEWS.items():
        for label, group in PARTS.items():
            path = out / f"{candidate}-{name}-{label}.png"
            rasterize_silhouette(triangles if group is None else triangles[groups == group], direction,
                                 path, frame=FRAME, up_world=up)
            paths[(name, label)] = str(path)
    return paths


def compare_orthos(runtime, reference, candidate):
    return runtime.engineering("geometry", {"views": [
        {"id": view, "alignment_note": "same world datum and optical axes for both Blender evaluations",
         "calibration": {"projection": "orthographic", "mm_per_px": FRAME["mm_per_px"],
                         "evidence": "fixed projection of evaluated Blender scene world millimeters"},
         "grid": {"step_mm": 10, "origin_px": [dim / 2 for dim in FRAME["size_px"]]},
         "parts": [{"id": part, "reference_mask_path": reference[(view, part)],
                    "candidate_mask_path": candidate[(view, part)],
                    "tolerances": {"min_iou": .985, "max_boundary_error_px": 2,
                                   "max_width_error_px": 2, "max_height_error_px": 2}} for part in PARTS]}
        for view in VIEWS]})


def selected(metadata, contains):
    matches = [row for row in metadata["objects"] if contains in row["object"]]
    if len(matches) != 1:
        raise ValueError(f"expected one visible object with {contains!r}, found {len(matches)}")
    return matches[0]


def photo_reach(runtime, out, metadata, photo_path, landmarks_path, mask_path):
    original, old = load_json(landmarks_path)
    left, right = original["chest_extent_at_window_px"]
    old_ratio = float(old["fender_below_bumper_chest_width"])
    bumper_y, wrist_y = original["bumper_lower_y"], original["fender_end_y"]
    casting = selected(metadata, "hinged red windscreen casting")
    bumper = selected(metadata, "plated bumper with tow holes")
    wrist = selected(metadata, "L • contiguous fender, arch, and forearm")
    width_mm = casting["max_world"][0] - casting["min_world"][0]
    release_ratio = (bumper["min_world"][2] - wrist["min_world"][2]) / width_mm
    # The source was taken from a nearly frontal camera of unknown depth.
    # The ratio is useful as a diagnostic. No millimetres are assigned to the photo.
    ref = {"windshield-left": [0, 0], "windshield-right": [right - left, 0],
           "bumper": [0, 0], "forearm-end": [0, wrist_y - bumper_y]}
    cand = dict(ref, **{"forearm-end": [0, release_ratio * (right - left)]})
    result = runtime.engineering("geometry", {"views": [{"id": "op11-front-vs-delivered",
        "alignment_note": "approximate front photo normalized by windshield width and bumper height",
        "landmarks": [{"id": name, "reference": xy, "candidate": cand[name]} for name, xy in ref.items()],
        "proportions": [{"id": "wrist-below-bumper-in-windshield-widths",
            "numerator": ["bumper", "forearm-end"], "numerator_axis": "y",
            "denominator": ["windshield-left", "windshield-right"], "denominator_axis": "x", "tolerance": .05}]}]})
    photo = Image.open(photo_path).convert("RGB")
    width_px, height_px = FRAME["size_px"]
    z_to_px = lambda z: height_px / 2 - (z - FRAME["center_mm"][2]) / FRAME["mm_per_px"]
    model = Image.open(mask_path).convert("RGB").crop((width_px // 2 - 205, 45, width_px // 2 + 205, 745))
    resized = photo.crop((max(0, (left + right) // 2 - 275), 90, (left + right) // 2 + 275, 800))
    board = Image.new("RGB", (1000, 790), "#1a2330")
    board.paste(resized, (12, 52))
    board.paste(model, (576, 52))
    d = ImageDraw.Draw(board)
    d.text((20, 18), "OP-11 source photo (perspective)", fill="white", font_size=20)
    d.text((581, 18), "Delivered Blender geometry (orthographic)", fill="white", font_size=20)
    for y, color in ((bumper_y, "#ffc565"), (wrist_y, "#51dbff")):
        d.line((42, 52 + y - 90, 533, 52 + y - 90), fill=color, width=3)
    for z, color in ((bumper["min_world"][2], "#ffc565"), (wrist["min_world"][2], "#51dbff")):
        y = 52 + z_to_px(z) - 45
        d.line((595, y, 966, y), fill=color, width=3)
    d.text((20, 765), f"Wrist drop: {(wrist_y - bumper_y) / (right - left):.4f} windshield widths", fill="white", font_size=16)
    d.text((581, 765), f"Wrist drop: {release_ratio:.4f} windshield widths", fill="white", font_size=16)
    board_path = out / "op11-versus-release.png"
    board.save(board_path)
    return {"result": result, "image": str(board_path), "source_photo": str(photo_path),
            "source_annotations": str(landmarks_path), "source_ratio": (wrist_y - bumper_y) / (right - left),
            "release_ratio": release_ratio, "archived_old_ratio": old_ratio,
            "evaluated_object_measurements": {"windshield": casting, "bumper": bumper, "wrist": wrist}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mesh-export", type=Path, required=True)
    parser.add_argument("--repeat-export", type=Path, required=True)
    parser.add_argument("--photo-annotations", type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    runtime = Runtime(out / "harness")
    exports = [load_json(root / "meshes.json") for root in (args.mesh_export, args.repeat_export)]
    if exports[0]["model"] != exports[1]["model"]:
        raise ValueError("repeat export must evaluate the same delivered model")
    report = {"model": exports[0]["model"], "original_photo_coverage": "front wrist ratio only",
              "fixed_frame": FRAME, "views": VIEWS, "frames": {}}
    for number, metadata in exports[0]["frames"].items():
        folder = out / f"frame-{number}"
        nominal, groups = load_meshes(args.mesh_export, metadata)
        repeat, repeat_groups = load_meshes(args.repeat_export, exports[1]["frames"][number])
        base = silhouette_set(folder, "release", nominal, groups)
        repeat_paths = silhouette_set(folder, "repeat", repeat, repeat_groups)
        unchanged = compare_orthos(runtime, base, repeat_paths)
        if unchanged["status"] != "pass":
            raise AssertionError(f"reopened delivery failed fixed-view repeat check: {unchanged}")
        report["frames"][number] = {"triangles": len(nominal), "meshes": len(metadata["objects"]),
                                    "repeat": unchanged}
        if number != "1":
            continue
        wrong = nominal.copy()
        wrong[groups == "forearm_L", :, 2] += 5
        negative = silhouette_set(folder, "forearm-lifted-5mm", wrong, groups)
        bad = compare_orthos(runtime, base, negative)
        expected = {"front": "fail", "right": "fail", "top": "pass"}
        actual = {row["id"]: row["status"] for row in bad["summary"]["views"]}
        if actual != expected:
            raise AssertionError(f"wrong-pose control should fail front and right: {actual}")
        report["frames"][number]["known_bad"] = bad
        report["frames"][number]["known_bad_mutation"] = "translate real evaluated left forearm +5 mm on world Z only"
        source_photo = args.photo_annotations.parent / "op11-921.jpg"
        report["op11"] = photo_reach(runtime, out, metadata, source_photo, args.photo_annotations, base[("front", "assembly")])
    (out / "fixed-view-verification.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
