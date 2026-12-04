"""Run frozen-frame geometry review against a native part and G1 observations."""

import argparse
import json
from pathlib import Path

from build123d import Box, Cylinder, export_step
from PIL import Image, ImageDraw

from mechharness.geometry_review import geometry_review
from mechharness.render import _vector_to_list


def fender(width):
    # The half-circle opens downward to clear a wheel. Keep the left edge
    # anchored in both candidates, as if it were still attached to the hinge.
    return Box(width, 12, 20).translate(((width - 28) / 2, 0, 0)) - Cylinder(
        7.5, 15, rotation=(90, 0, 0)
    ).translate((0, 0, -10))


def projected_mask(shape, horizontal, vertical, path, mm_per_px):
    # Pixel masks of native tessellation in a locked, orthographic frame. An
    # isolated part only needs the union of projected triangles for silhouette.
    verts, triangles = shape.tessellate(.03)
    image = Image.new("L", (256, 216))
    points = [(128 + v[horizontal] / mm_per_px,
               108 - v[vertical] / mm_per_px) for v in map(_vector_to_list, verts)]
    draw = ImageDraw.Draw(image)
    for triangle in triangles:
        draw.polygon([points[i] for i in triangle], fill=255)
    image.save(path)


def native_fender(out):
    out.mkdir(parents=True, exist_ok=True)
    shapes = {"reference": fender(28), "accepted": fender(27.8), "too-narrow": fender(23)}
    for name, shape in shapes.items():
        export_step(shape, out / f"{name}.step")
    mm_per_px = .20
    frames = {"front": (0, 2), "right": (1, 2), "top": (0, 1)}
    for view, (horizontal, vertical) in frames.items():
        for name, shape in shapes.items():
            projected_mask(shape, horizontal, vertical, out / f"{view}-{name}.png", mm_per_px)
    results = {}
    for candidate in ("accepted", "too-narrow"):
        spec = {"views": [{
            "id": view, "alignment_note": "same view axes, camera centre and pixel grid for all candidates",
            "calibration": {"projection": "orthographic", "mm_per_px": mm_per_px,
                                        "evidence": "fixed 5 px/mm native CAD projection"},
            "grid": {"step_mm": 2, "origin_px": [128, 108]},
            "parts": [{"id": "front-wheel-fender", "reference_mask_path": str(out / f"{view}-reference.png"),
                       "candidate_mask_path": str(out / f"{view}-{candidate}.png"),
                       "tolerances": {"min_iou": .75, "max_width_error_px": 2,
                                      "max_boundary_error_px": 2}}],
        } for view in frames]}
        (out / f"{candidate}-spec.json").write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
        results[candidate] = geometry_review(spec, out / candidate)
    assert results["accepted"]["status"] == "pass"
    assert results["too-narrow"]["status"] == "fail"
    # Even an IoU gate accepts the old outline in this fixture. Width and
    # contour checks detect the right edge that moved, while side still passes.
    failed = results["too-narrow"]["views"][0]["parts"][0]
    assert failed["checks"]["min_iou"]["status"] == "pass"
    assert failed["checks"]["max_width_error_px"]["status"] == "fail"
    return {name: report["report_path"] for name, report in results.items()}


def g1_wrist_reach(source, out):
    reference, candidate = json.loads(source.read_text(encoding="utf-8"))
    target_width = reference["chest_extent_at_window_px"][1] - reference["chest_extent_at_window_px"][0]

    def measured_lines(view):
        # Positions are axis readouts along guide lines, using the stable
        # windshield width and bumper height to normalize the archived pair.
        left, right = view["chest_extent_at_window_px"]
        scale = target_width / (right - left)
        return {"chest-left": [0, 0], "chest-right": [target_width, 0],
                "bumper": [0, 0],
                "fender-end": [0, (view["fender_end_y"] - view["bumper_lower_y"]) * scale]}

    ref, cand = measured_lines(reference), measured_lines(candidate)
    spec = {"views": [{"id": "op11-front-vs-v3",
                       "alignment_note": "common windshield width and common bumper height from archived marks", "landmarks": [
        {"id": tag, "reference": ref[tag], "candidate": cand[tag]} for tag in ref
    ], "proportions": [{"id": "wrist-below-bumper-in-windshield-widths",
                         "numerator": ["bumper", "fender-end"], "numerator_axis": "y",
                         "denominator": ["chest-left", "chest-right"],
                         "denominator_axis": "x", "tolerance": .05}]}]}
    out.mkdir(parents=True, exist_ok=True)
    (out / "spec.json").write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    (out / "provenance.json").write_text(json.dumps({
        "input": str(source), "labels": [reference["label"], candidate["label"]],
        "images": [reference["file"], candidate["file"]],
        "scale": "dimensionless windshield-width normalization with common bumper height",
        "threshold": "0.05 windshield widths selected for this diagnostic case",
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report = geometry_review(spec, out)
    assert report["status"] == "fail"
    return report["report_path"]


def ressha_outline(source, out):
    archived = json.loads(source.read_text(encoding="utf-8"))["result"]
    request = archived["request"]
    spec = {"views": [{"id": "photo11-head-outline", "grid": {"step_px": 80},
                       "alignment_note": f"archived camera {archived['camera_path']}",
                       "parts": [{"id": "head-outline", "boundary_scope": "external",
                                  "reference_mask_path": request["reference_mask_path"],
                                  "candidate_mask_path": request["render_mask_path"]}]}]}
    report = geometry_review(spec, out)
    (out / "spec.json").write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    assert report["status"] == "diagnostic"
    iou = report["views"][0]["parts"][0]["metrics"]["silhouette_iou"]
    assert abs(iou - archived["mask_iou"]) < 1e-12
    return report["report_path"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--g1-landmarks", type=Path)
    parser.add_argument("--ressha-compare", type=Path)
    args = parser.parse_args()
    root = args.output.resolve()
    reports = {"native-fender": native_fender(root / "native-fender")}
    if args.g1_landmarks:
        reports["g1-v3"] = g1_wrist_reach(args.g1_landmarks.resolve(), root / "g1-v3")
    if args.ressha_compare:
        reports["ressha-photo11"] = ressha_outline(args.ressha_compare.resolve(), root / "ressha-photo11")
    print(json.dumps(reports, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
