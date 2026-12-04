"""Run the Kabutack Super head appearance gate against the released STEP."""

import argparse
from datetime import date
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from mechharness.feedback import lock_file
from mechharness.geometry_3d import geometry_review_3d
from mechharness.geometry_review import geometry_review
from mechharness.reference import _project, reference_action
from mechharness.refine import find_blender_executable, refinement_action
from mechharness.render import _tessellate, _vector_to_list


HERE = Path(__file__).resolve().parent
PROJECT = Path("D:/Craft/projects/kabutack-demo3")
SOLIDS = [
    ("face_shell", "red"), ("neck_skirt", "red"), ("mast", "red"), ("crest", "red"), ("horn", "red"),
    ("right_ear", "red"), ("left_ear", "red"), ("mouth_guard", "red"), ("visor", "visor"),
    ("brow", "silver"), ("visor_rim", "silver"), ("left_panel", "silver"), ("right_panel", "silver"),
    ("right_arch", "silver"), ("left_arch", "silver"), ("back_band", "silver"),
    ("left_cheek", "silver"), ("right_cheek", "silver"), ("skirt_rim", "silver"), ("skirt_line", "silver"),
    ("right_wing", "silver"), ("left_wing", "silver"), ("right_ear_ring", "silver"), ("left_ear_ring", "silver"),
    ("right_stud_lower", "silver"), ("right_stud_upper", "silver"),
    ("left_stud_lower", "silver"), ("left_stud_upper", "silver"),
    ("mouth_trim", "silver"), ("stripe_black", "black"),
    ("stripe_gold_1", "gold"), ("stripe_gold_2", "gold"), ("stripe_gold_3", "gold"), ("stripe_gold_4", "gold"),
]
EDITED = {"visor", "mouth_guard", "mouth_trim"}
PROPORTIONS = {
    "helmet_width_over_horn_span": (("helmet_left", "helmet_right"), ("horn_left", "horn_right"), "x", "x"),
    "visor_height_over_helmet_height": (("visor_top", "visor_bottom"), ("helmet_top", "helmet_bottom"), "y", "y"),
    "mast_height_over_helmet_height": (("mast_top", "helmet_top"), ("helmet_top", "helmet_bottom"), "y", "y"),
    "skirt_width_over_helmet_width": (("skirt_left", "skirt_right"), ("helmet_left", "helmet_right"), "x", "x"),
}
SECTIONS = [
    {
        "id": "mid_sagittal", "origin_mm": [0, 0, 0], "normal": [1, 0, 0],
        "depth": {
            "direction": [0, -1, 0], "datum": {"region": "brow", "anchors_mm": [[0, 0, 40.80]]},
            "probes": [{"id": "visor", "region": "visor", "span_mm": [[0, 0, 37.5], [0, 0, 39.5]],
                        "samples": 5, "target": {"max": -1.5}}],
        },
    },
    {
        "id": "horizontal", "origin_mm": [0, 0, 35.35], "normal": [0, 0, 1],
        "depth": {
            "direction": [0, -1, 0], "datum": {"region": "face_shell"},
            "probes": [{"id": "mouth_guard", "region": "mouth_guard",
                        "span_mm": [[-1, 0, 35.35], [1, 0, 35.35]], "samples": 5,
                        "target": {"min": 1.5, "max": 2}}],
        },
    },
]
METRICS = [f"section.{section['id']}.depth.{section['depth']['probes'][0]['id']}" for section in SECTIONS]


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def extract_step(path, out):
    from build123d import import_step

    shape = import_step(str(path))
    solids = shape.solids()
    if len(solids) != len(SOLIDS):
        raise ValueError("released STEP does not match the expected solid layout")
    arrays = {}
    for index, solid in enumerate(solids):
        vertices, faces = _tessellate(solid, .015)
        arrays[f"v{index}"] = np.array([_vector_to_list(v) for v in vertices])
        arrays[f"f{index}"] = np.array(faces)
    if arrays["v4"][:, 2].max() < 63 or arrays["v8"][:, 2].max() > 41:
        raise ValueError("STEP horn and visor are outside their expected coordinate frame")
    np.savez(out / "step-tessellation.npz", **arrays)
    write(out / "solids.json", SOLIDS)


def blender_controls(out, blender):
    command = [str(blender), "--background", "--factory-startup", "--threads", "2", "--python-exit-code",
               "1", "--python", str(HERE / "blender_control.py"), "--", str(out)]
    for attempt in (1, 2):
        try:
            with (out / f"blender-setup-{attempt}.log").open("wb") as log:
                run = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, timeout=240, check=False)
        except subprocess.TimeoutExpired:
            print(f"Blender setup attempt {attempt} timed out", flush=True)
            continue
        if run.returncode == 0:
            return
        print(f"Blender setup attempt {attempt} exited with {run.returncode}", flush=True)
    raise RuntimeError("Blender setup failed twice, see blender-setup logs")


def nearest(vertices, guess):
    return vertices[np.linalg.norm(vertices - guess, axis=1).argmin()]


def lock_camera(front, annotations, data, out):
    registered = reference_action("register", {"image_path": str(front), "label": "Kabutack Super head front"},
                                  out / "reference")
    def pairs(entries):
        world = []
        for name, index, guess, _ in entries:
            point = nearest(data[f"v{index}"], guess)
            if np.linalg.norm(point - guess) > 1.5:
                raise ValueError(f"no local STEP vertex for {name}")
            world.append(point.tolist())
        image = [pixel for _, _, _, pixel in entries]
        return world, image

    world, pixels = pairs(annotations["fit"])
    holdout_world, holdout_pixels = pairs(annotations["holdout"])
    rank = int(np.linalg.matrix_rank(np.asarray(world) - np.mean(world, axis=0)))
    if rank != 3 or len(world) < 6 or not holdout_world:
        raise ValueError("front camera requires at least six non-coplanar pairs and held-out pairs")
    fitted = reference_action("fit", {
        "reference_path": registered["reference_path"],
        "world_points": world, "image_points": pixels,
        "holdout_world_points": holdout_world, "holdout_image_points": holdout_pixels,
    }, out / "camera")
    side = min(fitted["width"], fitted["height"])
    holdout = fitted["holdout"]
    limits = {"rms": .005 * side, "max": .01 * side}
    results = {}
    for name, residuals in (("fit", fitted), ("holdout", holdout)):
        for metric, key in (("rms", "rms_residual_px"), ("max", "max_residual_px")):
            value = residuals[key]
            results[f"{name}_{metric}"] = {
                "value": value, "unit": "px", "limit": limits[metric], "status": "pass" if value <= limits[metric] else "fail",
            }
    return registered, fitted, {"status": "pass" if all(r["status"] == "pass" for r in results.values()) else "fail",
        "world_point_rank": rank, "fit_labels": [p[0] for p in annotations["fit"]],
        "holdout_labels": [p[0] for p in annotations["holdout"]], "checks": results}


def mesh_asset(data, indices):
    meshes = [trimesh.Trimesh(data[f"v{i}"], data[f"f{i}"], process=False) for i in indices]
    return trimesh.util.concatenate(meshes)


def audit_meshes(out, v1, positive):
    unchanged = []
    moved = {}
    with np.load(out / "step-tessellation.npz") as step:
        for i, (name, _) in enumerate(SOLIDS):
            assert np.array_equal(step[f"f{i}"], v1[f"f{i}"])
            assert np.allclose(step[f"v{i}"], v1[f"v{i}"], atol=3e-6, rtol=0)
            delta = positive[f"v{i}"] - v1[f"v{i}"]
            assert np.array_equal(v1[f"f{i}"], positive[f"f{i}"])
            assert not np.any(delta[:, [0, 2]])
            if name in EDITED:
                assert np.any(delta)
                if name != "mouth_trim":
                    assert np.any(delta[:, 1] == 0)
                moved[name] = {"min_delta_y_mm": float(delta[:, 1].min()), "max_delta_y_mm": float(delta[:, 1].max()),
                               "moved_vertices": int(np.count_nonzero(delta[:, 1]))}
            else:
                assert not np.any(delta)
                unchanged.append(name)
    return {"status": "pass", "unchanged_objects": unchanged, "changed_objects": moved,
            "step_roundtrip_vertex_tolerance_mm": 3e-6, "all_triangle_indices_equal": True}


def measure_depth(data, blend, out):
    candidate = lock_file(blend)
    if data["blend_sha256"].item() != candidate["sha256"]:
        raise ValueError("evaluated geometry was extracted from a different Blender revision")
    out.mkdir(parents=True, exist_ok=True)
    whole = out / "head.ply"
    mesh_asset(data, range(len(SOLIDS))).export(whole)
    regions = {}
    for index, (name, _) in enumerate(SOLIDS):
        if name in ("visor", "brow", "face_shell", "mouth_guard"):
            path = out / (name + ".ply")
            mesh_asset(data, [index]).export(path)
            regions[name] = {"path": str(path)}
    report = geometry_review_3d({"parts": [{"id": "head", "candidate": {"path": str(whole)},
                                           "regions": regions, "sections": SECTIONS}]}, out)
    evidence = {"candidate_sha256": candidate["sha256"], "metrics": report["parts"][0]["checks"],
                "sources": [candidate, lock_file(out.parent / f"{blend.stem}-evaluated.npz"), lock_file(whole),
                            *[lock_file(region["path"]) for region in regions.values()],
                            lock_file(report["report_path"])]}
    path = out / "measurement.json"
    write(path, evidence)
    return report, path


def feedback_trials(out, registered, camera, blender, measurement, expected_camera_sha256):
    base = out / "controls"
    histories, renders = {}, {}
    for variant, baseline in (("positive", "v1"), ("v1", "positive")):
        folder = out / ("feedback-" + variant)
        begin = refinement_action("feedback", {
            "operation": "begin", "blend_path": str(base / f"{baseline}.blend"),
            "reference_path": registered["reference_path"], "camera_path": camera["camera_path"],
            "required_metrics": METRICS, "scope": "synthetic depth-gate control",
            "preview": {"blender_executable": str(blender), "threads": 2, "clay": True,
                        "auxiliary_views": [{"name": "side_depth", "position": [-82, -13, 47],
                                             "target": [0, 2, 46], "size": 480}]},
        }, folder / "session")
        request = {
            "session_path": begin["session_path"], "expected_revision": 0, "operation": "trial",
            "source_sha256": begin["current"]["sha256"], "blender_executable": str(blender),
            "candidate_path": str(base / f"{variant}.blend"), "allowed_objects": sorted(EDITED),
            "intent": {"reference_observation": "The visor sits behind the brow; the face shell steps back behind the guard.",
                       "target_change": "Exercise the measured depth gate with a local synthetic control.",
                       "protect": "Freeze all other objects, the reference camera and triangle topology.",
                       "acceptance": "Check the visor and mouth guard against the owner's depth targets."},
        }
        for attempt in (1, 2):
            try:
                trial = refinement_action("feedback", request, folder / f"trial-{attempt}")
                break
            except (RuntimeError, subprocess.TimeoutExpired):
                if attempt == 2:
                    raise
                print(f"Retrying Blender trial for {variant} after the first failure.", flush=True)
        candidate = trial["edit"]
        assert {item["name"] for item in candidate["changed_objects"]} == EDITED
        assert lock_file(candidate["candidate_path"])["sha256"] == read(measurement[variant])["candidate_sha256"]
        saved = read(Path(begin["session_path"]))["trials"][-1]
        assert saved["after"]["camera_sha256"] == expected_camera_sha256
        renders[variant] = {"images": saved["after"]["images"], "comparisons": saved["comparisons"]}
        review = {
            "session_path": begin["session_path"], "expected_revision": 1, "operation": "review", "decision": "accept",
            "trial_id": trial["trial_id"], "measurement_path": str(measurement[variant]),
            "observations": {"reference_comparison": "Front image compared at the fitted and frozen camera.",
                             "depth_and_neighbors": "Owner depth targets evaluated on the two declared sections.",
                             "protection": "Blender audit and evaluated mesh arrays cover all other objects.",
                             "next_step": "Retain the control evidence for Step 2."},
        }
        if variant == "v1":
            try:
                refinement_action("feedback", review, folder / "review-refused")
            except ValueError as exc:
                status = refinement_action("feedback", {"session_path": begin["session_path"], "operation": "status"},
                                           folder / "status-after-refusal")
                assert status["current"] == begin["current"] and status["revision"] == 1
                assert "measurement gate (fail)" in str(exc)
                histories["v1_refusal"] = {"status": "fail", "error": str(exc), "session_after_refusal": status}
                write(folder / "refusal.json", histories["v1_refusal"])
            else:
                raise AssertionError("the v1 control unexpectedly went through the depth gate")
            review["override"] = {"name": "Codex (synthetic control reviewer)",
                                  "reason": "Demonstrate the exception path on the deliberately failing v1 control."}
        accepted = refinement_action("feedback", review, folder / "review")
        assert accepted["current"]["sha256"] == candidate["candidate_sha256"]
        record = accepted["last_review"]
        assert record["measurement"]["status"] == ("pass" if variant == "positive" else "fail")
        assert record["acceptance"] == ("measurement" if variant == "positive" else "override")
        histories[variant] = accepted
        write(folder / "review.json", accepted)
    return histories, renders


def outline_masks(size, annotation, render, folder):
    folder.mkdir(parents=True, exist_ok=True)
    reference = Image.new("L", size)
    ImageDraw.Draw(reference).polygon([tuple(p) for p in annotation["head_outline"]], fill=255)
    with Image.open(render) as png:
        candidate = png.getchannel("A").point(lambda a: 255 if a >= 128 else 0)
    assert candidate.size == reference.size
    ignored = Image.new("L", size)
    ImageDraw.Draw(ignored).polygon([tuple(p) for p in annotation["occlusion"]], fill=255)
    ignored.save(folder / "excluded-occlusion.png")
    results = {}
    for name, mask in (("reference", reference), ("candidate", candidate)):
        mask.paste(0, (0, 0), ignored)
        path = folder / f"{name}-mask.png"
        mask.save(path)
        results[f"{name}_mask_path"] = str(path)
    return results


def projected_points(camera, data):
    def project(v):
        return _project(v, np.asarray(camera["world_to_camera_R"]), np.asarray(camera["world_to_camera_t"]),
                        camera["focal_px"], *camera["principal_px"])

    def projected(*indices):
        return project(np.concatenate([data[f"v{index}"] for index in indices]))

    def extreme(points, axis, side):
        return points[(side * points[:, axis]).argmax()].tolist()

    ears = projected(5, 6, 22, 23)
    horn = projected(4)
    # Visible visor face vertices. Omit the rear cutoff concealed by the shell.
    visor = project(data["v8"][data["v8"][:, 1] < -.3])
    skirt = projected(1, 18, 20, 21)
    crown = nearest(data["v0"], [-3.1, 1.5, 48.5])
    lower = nearest(data["v0"], [0, -4, 29.0])
    crest = nearest(data["v4"], [0, 2.5, 59])
    return {
        "helmet_left": extreme(ears, 0, -1), "helmet_right": extreme(ears, 0, 1),
        "helmet_top": project(crown[None, :])[0].tolist(), "helmet_bottom": project(lower[None, :])[0].tolist(),
        "horn_left": extreme(horn, 0, -1), "horn_right": extreme(horn, 0, 1),
        "mast_top": project(crest[None, :])[0].tolist(),
        "visor_top": extreme(visor, 1, -1), "visor_bottom": extreme(visor, 1, 1),
        "skirt_left": extreme(skirt, 0, -1), "skirt_right": extreme(skirt, 0, 1),
    }


def review_image(out, camera, registered, annotation, render, data):
    size = camera["width"], camera["height"]
    masks = outline_masks(size, annotation, render, out)
    points = projected_points(camera, data)
    report = geometry_review({"views": [{
        "id": "front", "alignment_note": "Frozen photo camera; only the small near-skirt shoulder overlap is excluded.",
        "parts": [{"id": "head", **masks, "tolerances": {"min_iou": .90}, "boundary_scope": "external"}],
        "landmarks": [{"id": name, "reference": xy, "candidate": points[name]}
                      for name, xy in annotation["proportion_points"].items()],
        "proportions": [{"id": name, "numerator": list(num), "denominator": list(den),
                         "numerator_axis": num_axis, "denominator_axis": den_axis, "tolerance": .03}
                        for name, (num, den, num_axis, den_axis) in PROPORTIONS.items()],
    }]}, out)
    reference_action("compare", {"reference_path": registered["reference_path"], "camera_path": camera["camera_path"],
                                 "render_path": render, "reference_mask_path": masks["reference_mask_path"],
                                 "render_mask_path": masks["candidate_mask_path"]}, out / "comparison")
    return report["views"][0]


def section_board(reports, out):
    colors = {"visor": "#76aff7", "brow": "#ded0a8", "mouth_guard": "#eb7f80", "face_shell": "#aeb9c1"}
    board = Image.new("RGB", (1100, 660), "#18212a")
    draw = ImageDraw.Draw(board)
    draw.text((24, 16), "Super head section measurements  |  front to the right  |  1 mm grid", fill="white")
    for col, variant in enumerate(("v1", "positive")):
        for row, section in enumerate(reports[variant]["parts"][0]["sections"]):
            left, top = 27 + col * 550, 54 + row * 300
            right, bottom = left + 510, top + 250
            limits = ((36.4, 42, 2.4, 5.7), (-3.4, 3.4, 2.7, 7.2))[row]
            ymin, ymax, xmin, xmax = limits
            scale = 32

            def xy(x, y):
                return left + 55 + (x - xmin) * scale, bottom - 18 - (y - ymin) * scale

            for x in range(int(np.ceil(xmin)), int(np.floor(xmax)) + 1):
                draw.line([xy(x, ymin), xy(x, ymax)], fill="#2f414f")
                px, py = xy(x, ymin)
                draw.text((px - 5, py + 3), str(x), fill="#adbcc8")
            for y in range(int(np.ceil(ymin)), int(np.floor(ymax)) + 1):
                draw.line([xy(xmin, y), xy(xmax, y)], fill="#2f414f")
                px, py = xy(xmin, y)
                draw.text((px - 24, py - 6), str(y), fill="#adbcc8")

            def display(points):
                return [(-point[1], point[2 if row == 0 else 0]) for point in points]

            depth = section["depth"]
            names = ("brow", "visor") if row == 0 else ("face_shell", "mouth_guard")
            for name in names:
                contour = depth["candidate_regions"][name]
                axis = np.asarray(contour["basis_uv"])
                segments = np.asarray(contour["segments_uv_mm"]) @ axis + contour["origin_mm"]
                for a, b in segments:
                    endpoints = display((a, b))
                    clipped = trim_segment(endpoints, xmin, xmax, ymin, ymax)
                    if clipped:
                        draw.line([xy(*p) for p in clipped], fill=colors[name], width=2)
            probe = depth["probes"][0]
            for sample in probe["samples"]:
                endpoints = [xy(*p) for p in display((sample["datum_mm"], sample["surface_mm"]))]
                draw.line(endpoints, fill="#f2e26c", width=2)
                for x, y in endpoints:
                    draw.ellipse((x-2, y-2, x+2, y+2), fill="white")
            label = "visor / brow (Z station)" if row == 0 else "mouth guard / face shell (X station)"
            samples = [s["value_mm"] for s in probe["samples"]]
            draw.text((left + 7, top), f"{variant}  |  {label}", fill="white")
            draw.text((left + 240, top + 52), f"{min(samples):+.3f} to {max(samples):+.3f} mm", fill="#f2e26c")
            draw.text((left + 240, top + 71), f"Depth gate: {probe['status']}", fill="white")
            for n, name in enumerate(names):
                draw.text((left + 240, top + 101 + 20*n), name.replace("_", " "), fill=colors[name])
    board.save(out / "depth-sections.png")


def trim_segment(endpoints, xmin, xmax, ymin, ymax):
    a, b = np.asarray(endpoints)
    delta = b - a
    start, end = 0, 1
    for axis, low, high in ((0, xmin, xmax), (1, ymin, ymax)):
        if not delta[axis]:
            if not low <= a[axis] <= high:
                return None
        else:
            t0, t1 = sorted(((low - a[axis]) / delta[axis], (high - a[axis]) / delta[axis]))
            start, end = max(start, t0), min(end, t1)
    return (a + start * delta, a + end * delta) if start <= end else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=PROJECT)
    parser.add_argument("--output", type=Path,
                        default=Path("D:/Craft/runtime/verification/appearance-gate") / date.today().isoformat())
    parser.add_argument("--blender-executable")
    args = parser.parse_args()
    out = args.output.resolve()
    project = args.project.resolve()
    if out.is_relative_to(Path("D:/Craft/projects").resolve()) or out.is_relative_to(project):
        parser.error("choose an evidence directory outside the read-only projects")
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        parser.error("choose an empty evidence directory")
    blender = find_blender_executable({"blender_executable": args.blender_executable})
    front, quarter, side = [project / "references/crops" / f"S_head_{name}.jpg"
                            for name in ("front_toy", "3q_toy", "side_hatch")]
    step = project / "releases/v1-oneshot/model/parts/shead.step"
    evidence = {"input_step": lock_file(step), "photos": list(map(lock_file, (front, quarter, side))),
                "annotations": lock_file(HERE / "annotations.json")}
    work = out / "controls"
    work.mkdir()
    print("Reading released STEP and fitting the front photo", flush=True)
    extract_step(step, work)
    annotation = read(HERE / "annotations.json")
    with np.load(work / "step-tessellation.npz") as original:
        registered, camera, camera_checks = lock_camera(front, annotation, original, out)
    evidence["registered_reference"] = registered
    evidence["camera"] = camera_checks | {"file": lock_file(camera["camera_path"])}
    print(json.dumps(camera_checks["checks"]), flush=True)

    blender_controls(work, blender)
    data = {}
    for variant in ("v1", "positive"):
        with np.load(work / f"{variant}-evaluated.npz") as evaluated:
            data[variant] = dict(evaluated)
    evidence["protection"] = audit_meshes(work, **data)
    depth, measurement = {}, {}
    for variant in data:
        depth[variant], measurement[variant] = measure_depth(data[variant], work / f"{variant}.blend", work / variant)
    section_board(depth, out)
    evidence["depth"] = {name: {"report": lock_file(item["report_path"]), "status": item["status"],
                                "checks": item["parts"][0]["checks"]} for name, item in depth.items()}
    write(out / "measured-depth.json", evidence["depth"])
    print(json.dumps(evidence["depth"]), flush=True)
    assert depth["v1"]["status"] == "fail" and depth["positive"]["status"] == "pass"
    assert all(check["status"] == "fail" for check in evidence["depth"]["v1"]["checks"].values())

    histories, renders = feedback_trials(out, registered, camera, blender, measurement, evidence["camera"]["file"]["sha256"])
    evidence["feedback"] = histories
    evidence["renders"] = renders
    evidence["image_comparison"] = {
        variant: review_image(out / ("image-" + variant), camera, registered, annotation,
                              renders[variant]["images"]["reference_view"]["path"], variant_data)
        for variant, variant_data in data.items()
    }
    evidence["overall_appearance_status"] = "fail" if camera_checks["status"] == "fail" or any(
        item["status"] == "fail" for item in evidence["image_comparison"].values()) else "not_checked"
    write(out / "summary.json", evidence)
    print(out / "summary.json", flush=True)


if __name__ == "__main__":
    main()
