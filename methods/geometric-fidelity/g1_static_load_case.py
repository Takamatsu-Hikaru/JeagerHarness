"""Compare native G1 right shoulder gravity loads with stated example limits."""

import argparse
import copy
import json
from pathlib import Path

from mechharness import backend
from mechharness.static_load import review_static_load


def write(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def run(cad, output):
    output.mkdir(parents=True, exist_ok=True)
    manifest = backend.build_scene(cad / "mechanism.py", output / "g1-cad")
    frames = json.loads((cad / "poses.json").read_text(encoding="utf-8"))["frames"]
    spec = {
        "joint": "shoulder_rock_R",
        # Demonstration values, separate from measured material certification.
        "density_kg_m3": {"upper_arm_R": 1050, "elbow_post_R": 7850, "elbow_R": 1050, "forearm_R": 1050},
        "capacities": {"max_joint_torque_nm": .001, "max_radial_reaction_n": .05},
        "samples": [{"t": frames[frame - 1]["time_s"], "drivers": frames[frame - 1]["drivers"]}
                    for frame in (25, 75, 93, 100, 110, 123)],
    }
    heavier = copy.deepcopy(spec)
    heavier["density_kg_m3"]["forearm_R"] = 7850
    results = {}
    for case, inputs in (("declared-plastic", spec), ("heavier-forearm", heavier)):
        write(output / f"{case}-spec.json", inputs)
        result = review_static_load(manifest, inputs, output / case)
        results[case] = {"status": result["status"], "report_path": result["report_path"], **result["summary"]}
    assert results["declared-plastic"]["status"] == "pass", results["declared-plastic"]
    assert results["heavier-forearm"]["status"] == "fail"
    assert "max_joint_torque_nm" in {check["check"] for check in results["heavier-forearm"]["unmet_capacity_checks"]}
    report = {"source": str(cad / "mechanism.py"),
              "scope": "gravity-only demands for selected actual G1 CAD poses under demonstration densities and capacities",
              "results": results}
    write(output / "summary.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-cad", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.project_cad.resolve(), args.output.resolve()), indent=2))


if __name__ == "__main__":
    main()
