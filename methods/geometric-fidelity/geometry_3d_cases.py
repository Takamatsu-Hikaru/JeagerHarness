"""Review the released G1 STEP forearm against its actual STL and a shortened variant."""

import argparse
import copy
import json
from pathlib import Path

from build123d import Box, Solid, export_step, import_step
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection
from matplotlib.figure import Figure

from mechharness.geometry_3d import geometry_review_3d


def section_overlay(positive, negative, path):
    figure = Figure(figsize=(12, 8), layout="constrained")
    FigureCanvasAgg(figure)
    axes = figure.subplots(2, 1, sharex=True, sharey=True)
    for axis, report, label in zip(axes, (positive, negative), ("Released STL", "Native wrist shortened by 2 mm")):
        section = report["parts"][0]["sections"][0]
        axis.add_collection(LineCollection(section["reference"]["segments_uv_mm"], color="#146478", linewidth=2,
                                           label="Released STEP"))
        axis.add_collection(LineCollection(section["candidate"]["segments_uv_mm"], color="#ca4126", linewidth=1.2,
                                           linestyles="dashed", label="Candidate"))
        worst = section["distances"]["reference_to_candidate"]["worst_sample"]
        axis.plot(*zip(worst["source_uv_mm"], worst["target_uv_mm"]), color="#bf128b", marker="o", label="Worst pair")
        axis.autoscale_view()
        axis.set_aspect("equal")
        axis.set_title(label)
        axis.set_ylabel("Plane v (mm)")
        axis.legend(loc="upper right")
        axis.grid(alpha=.18)
    axes[1].set_xlabel("Plane u (mm)")
    figure.suptitle("G1 right forearm · same X = 36 mm cross-section")
    figure.savefig(path, dpi=140)


def g1_forearm(project_cad: Path, output: Path) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    assembly = import_step(project_cad / "g1-robot.step")
    forearms = [child for child in assembly.children if child.label == "forearm_R"]
    if len(forearms) != 1:
        raise ValueError("expected one released forearm_R in g1-robot.step")
    # Re-wrap the native solid independently of the imported assembly tree.
    forearm = Solid(forearms[0].wrapped)
    reference = output / "forearm-R-as-assembled.step"
    cut = output / "forearm-R-shortened.step"
    assert export_step(forearm, reference)
    x, y, z = forearm.bounding_box().min
    assert export_step(forearm - Box(100, 100, 2).translate((x, y, z + 1)), cut)

    poses = json.loads((project_cad / "poses.json").read_text(encoding="utf-8"))
    bind = poses["frames"][0]["transforms"]["forearm_R"]
    spec = {
        "samples": 1600,
        "parts": [{
            "id": "forearm_R",
            "reference": {"path": str(reference)},
            "candidate": {"path": str(project_cad / "mesh/forearm_R.stl"), "transform": bind},
            "tolerances": {"max_directed_p95_mm": .15, "max_sampled_distance_mm": .3,
                           "max_normal_p95_deg": 18, "require_closed": True},
            "sections": [{"id": "vertical-through-forearm",
                          "origin_mm": [36, 0, 0], "normal": [1, 0, 0], "max_bound_delta_mm": .2,
                          "max_sampled_contour_distance_mm": .3}],
        }],
    }
    positive = geometry_review_3d(spec, output / "released-mesh")
    (output / "released-mesh-spec.json").write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    negative_spec = copy.deepcopy(spec)
    negative_spec["parts"][0]["candidate"] = {"path": str(cut)}
    negative = geometry_review_3d(negative_spec, output / "shortened-native")
    (output / "shortened-native-spec.json").write_text(json.dumps(negative_spec, indent=2) + "\n", encoding="utf-8")
    assert positive["status"] == "pass", positive["parts"][0]["checks"]
    assert negative["status"] == "fail"
    assert negative["parts"][0]["checks"]["max_sampled_distance_mm"]["status"] == "fail"
    assert negative["parts"][0]["checks"]["section.vertical-through-forearm.max_bound_delta_mm"]["status"] == "fail"
    assert negative["parts"][0]["checks"]["section.vertical-through-forearm.max_sampled_contour_distance_mm"]["status"] == "fail"
    overlay = output / "forearm-section-overlay.png"
    section_overlay(positive, negative, overlay)
    summary = {
        "source_assembly": str(project_cad / "g1-robot.step"), "source_stage": poses["frames"][0]["frame"],
        "scope": "production CAD versus released STL, with a 2 mm controlled cut to the same native forearm",
        "section_overlay": str(overlay),
        "positive": {"path": positive["report_path"], "metrics": positive["summary"]["parts"][0]},
        "negative": {"path": negative["report_path"], "metrics": negative["summary"]["parts"][0]},
    }
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-cad", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(g1_forearm(args.project_cad.resolve(), args.output.resolve()), indent=2))


if __name__ == "__main__":
    main()
