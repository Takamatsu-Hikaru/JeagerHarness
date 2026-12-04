"""Reproduce the native Jaeger engineering checks through Mechanical MCP."""

import argparse
import asyncio
import copy
import json
import math
import os
import runpy
import sys
import tempfile
from datetime import timedelta
from pathlib import Path

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

from mechharness import backend


REPO = Path(__file__).resolve().parents[1]
HINGE = REPO / "methods/mechanism-library/native/captured_hinge"
SWING = REPO / "examples/transformation_motion/swing_arm.py"


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def axis_frames(manifest, angles):
    landmarks = {"tip": [13, 0, 0], "heel": [-1, 0, 0], "side": [4, 1, 1]}
    frames = []
    for index, angle in enumerate(angles):
        matrix = backend.evaluate(manifest, {"swing": angle})["transforms"]["arm"]
        frames.append({"id": str(index), "landmarks": {
            name: [sum(row[i] * point[i] for i in range(3)) + row[3] for row in matrix[:3]]
            for name, point in landmarks.items()
        }})
    return frames


async def verify(root, geometry_spec, g1_cad, ressha, geometry_3d_cases, blender_negative, static_cases):
    env = {
        **os.environ,
        "PYTHONPATH": str(REPO / "src") + (os.pathsep + os.environ["PYTHONPATH"] if os.environ.get("PYTHONPATH") else ""),
        "OPENBLAS_NUM_THREADS": os.environ.get("OPENBLAS_NUM_THREADS", "1"),
        "OMP_NUM_THREADS": os.environ.get("OMP_NUM_THREADS", "1"),
    }
    params = StdioServerParameters(command=sys.executable,
                                   args=["-m", "mechharness.mcp_server", "--root", str(root)],
                                   cwd=str(root), env=env)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=120)) as session:
            await session.initialize()
            listed = await session.list_tools()
            if "engineering" not in {tool.name for tool in listed.tools}:
                raise RuntimeError("Mechanical MCP did not advertise engineering")

            async def call(tool, *, status=None, image=False, **args):
                response = await session.call_tool(tool, args)
                payload = json.loads(next(item.text for item in response.content if item.type == "text"))
                if response.isError or payload.get("ok") is False or (status and payload.get("status") != status):
                    raise RuntimeError(f"{tool} {args.get('action', '')}: {payload}")
                if image and not any(item.type == "image" for item in response.content):
                    raise RuntimeError("Geometry overlay was missing from the MCP response")
                return payload

            report = {}
            await call("project", action="create", name="Captured hinge", project_id="hinge")
            hinge = await call("build", project_id="hinge", source_path=str(HINGE / "entry.py"))
            pin = {
                "joint": "fold",
                "pin": {"instance": "pin", "radius_mm": 2, "radius_tolerance_mm": .025},
                "supports": [
                    {"instance": "fork", "radius_mm": 2.15, "radius_tolerance_mm": .025,
                     "min_bands": 2, "min_each_band_mm": 2.5},
                    {"instance": "leaf", "radius_mm": 2.15, "min_each_band_mm": 5},
                ],
                "tolerances": {"min_radial_clearance_mm": .08},
                "samples": [{"t": i / 2, "drivers": {"fold": i * math.pi / 4}} for i in range(3)],
            }
            report["pin_supported"] = await call("engineering", action="pin_fit", spec=pin, project_id="hinge",
                                                 expected_revision=hinge["revision"], status="pass")
            withdrawn_src = root / "hinge_withdrawn.py"
            withdrawn_src.write_text(
                f"from runpy import run_path\n"
                f"def build():\n"
                f"    return run_path({str(HINGE / 'entry.py')!r})['build_parts'](pin_axial_shift_mm=4.0, pin_head=False)\n",
                encoding="utf-8",
            )
            withdrawn = await call("build", project_id="hinge", source_path=str(withdrawn_src),
                                   expected_revision=hinge["revision"])
            report["pin_withdrawn"] = await call("engineering", action="pin_fit", spec=pin, project_id="hinge",
                                                 expected_revision=withdrawn["revision"], status="fail")
            await call("project", action="create", name="Swing and dock", project_id="swing")
            swing = await call("build", project_id="swing", source_path=str(SWING))
            angles = (-.5 * math.pi, -1.5 * math.pi)
            manifest = read_json(swing["manifest_path"])
            fingerprints = {part["id"]: part["properties"]["geometry_hash"] for part in manifest["definitions"]}
            observations = []
            for at, angle in ((0., angles[0]), (.5, -math.pi), (1., angles[1])):
                transforms = backend.evaluate(manifest, {"swing": angle})["transforms"]
                observations.append({"t": at, "parts": [
                    {"id": entry["id"], "geometry_hash": fingerprints[entry["definition_id"]],
                     "transform": transforms[entry["id"]]} for entry in manifest["instances"]
                ]})
            for case, final, status in (("clear", angles[1], "pass"), ("collision", .5 * math.pi, "fail")):
                scope = {
                    "inputs": [{"t": 0, "drivers": {"swing": angles[0]}}, {"t": 1, "drivers": {"swing": final}}],
                    "checks": [{"a": "arm", "b": part} for part in ("blocker", "pin", "base", "dock")],
                    "options": {"near_clearance_mm": 0}, "transition_id": "dock_arm",
                }
                if case == "clear":
                    scope["observed_frames"] = observations
                report[f"trajectory_{case}"] = await call("engineering", action="trajectory", spec=scope,
                                                          project_id="swing", expected_revision=swing["revision"],
                                                          status=status)
                render = await call("observe", project_id="swing", view="top", highlight="arm",
                                    drivers={"swing": (angles[0] + final) / 2}, image=True)
                report[f"trajectory_{case}_image"] = render["render"]["output_path"]
                report[f"swept_{case}"] = await call("engineering", action="swept_clearance", project_id="swing",
                                                      expected_revision=swing["revision"], status=status, spec={
                    "inputs": scope["inputs"], "checks": [{"a": "arm", "b": "blocker", "min_distance": .1}],
                })
            report["planned_route"] = await call("engineering", action="plan_clearance", project_id="swing",
                                                 expected_revision=swing["revision"], status="pass", spec={
                "joint": "swing", "start_rad": angles[0], "target_rad": .5 * math.pi,
                "checks": [{"a": "arm", "b": "blocker", "min_distance": .1}],
            })
            frames = axis_frames(manifest, [angles[0], -.75 * math.pi, -math.pi, angles[1]])
            corrupted = copy.deepcopy(frames)
            for point in corrupted[2]["landmarks"].values():
                point[2] += .8
            for case, poses, status in (("fixed", frames, "pass"), ("slip", corrupted, "fail")):
                report[f"axis_{case}"] = await call("engineering", action="axis_fit",
                                                    spec={"frames": poses, "max_rms_error_mm": .05}, status=status)
            if geometry_spec:
                report["geometry"] = await call("engineering", action="geometry", spec=read_json(geometry_spec),
                                                image=True, status="fail")
            if geometry_3d_cases:
                for case, expected in (("released-mesh", "pass"), ("shortened-native", "fail")):
                    report[f"geometry_3d_{case}"] = await call("engineering", action="geometry_3d", status=expected,
                                                              spec=read_json(geometry_3d_cases / f"{case}-spec.json"))
            report["library"] = await call("engineering", action="library", spec={"operation": "search"})
            if not report["library"].get("entries"):
                raise RuntimeError("The mechanism library search returned no entries")
            report["library_hinge"] = await call("engineering", action="library", status="pass", spec={
                "operation": "verify", "id": "native.captured-hinge", "case": "all",
                "output_dir": str(root / "mechanism-library"),
            })
            report["library_bearing"] = await call("engineering", action="library", status="pass",
                                                   spec={"operation": "verify", "id": "freecad.lm8uu"})
            for name in ("native.recessed-double-axis", "native.reversible-dock"):
                report[name] = await call("engineering", action="library", status="pass", spec={
                    "operation": "verify", "id": name, "output_dir": str(root / "mechanism-library"),
                })
            if g1_cad:
                arm_spec = runpy.run_path(str(REPO / "methods/jaeger-blender-conservation/verify_g1.py"))["arm_spec"]
                report["g1_blender"] = await call("engineering", action="blender_conservation", status="pass",
                                                  spec=arm_spec(g1_cad.parent))
                await call("project", action="create", name="G1 release arm sweep", project_id="g1")
                g1 = await call("build", project_id="g1", source_path=str(g1_cad / "mechanism.py"))
                report["g1_open_tree"] = await call("engineering", action="mobility", project_id="g1",
                                                    expected_revision=g1["revision"], spec={})
                if static_cases:
                    for case, expected in (("declared-plastic", "pass"), ("heavier-forearm", "fail")):
                        report[f"static_{case}"] = await call("engineering", action="static_load", status=expected,
                                                              project_id="g1", expected_revision=g1["revision"],
                                                              spec=read_json(static_cases / f"{case}-spec.json"))
                poses = read_json(g1_cad / "poses.json")["frames"]
                samples = [{"t": poses[index - 1]["time_s"], "drivers": poses[index - 1]["drivers"]}
                           for index in (75, 83, 90, 96, 100, 107, 115, 123)]
                report["g1_arm"] = await call("engineering", action="trajectory", project_id="g1",
                                              expected_revision=g1["revision"], status="pass", spec={
                    "inputs": samples,
                    "checks": [{"a": a, "b": b, "max_intersection_volume": .05} for a, b in (
                        ("upper_arm_R", "torso"), ("forearm_R", "torso"),
                        ("forearm_R", "front_wheel_R"), ("forearm_R", "upper_arm_R"),
                    )],
                    "options": {"near_clearance_mm": 0},
                })
                report["g1_shoulder_pin"] = await call("engineering", action="pin_fit", project_id="g1",
                                                       expected_revision=g1["revision"], status="pass", spec={
                    "joint": "shoulder_sweep_R",
                    "pin": {"instance": "shoulder_post_R", "radius_mm": 1.34, "radius_tolerance_mm": .025},
                    "supports": [{"instance": "torso", "radius_mm": 1.44, "min_bands": 2, "min_each_band_mm": 1.2,
                                  "feature": {"anchor_mm": [32., -8.3, 133.], "search_mm": 2.},
                                  "radius_tolerance_mm": .025},
                                 {"instance": "shoulder_yoke_R", "radius_mm": 1.44, "min_each_band_mm": 4}],
                    "tolerances": {"min_radial_clearance_mm": .04},
                    "samples": samples,
                })
                for side, sign in (("R", 1), ("L", -1)):
                    for mechanism, joint, pin, pin_r, support, bore_r, length in (
                        ("shoulder_sweep", f"shoulder_sweep_{side}", f"shoulder_post_{side}", 1.34, "torso", 1.44, 1.2),
                        ("shoulder_rock", f"shoulder_rock_{side}", f"shoulder_yoke_{side}", 1.18, f"upper_arm_{side}", 1.31, 1.7),
                        ("elbow_yaw", f"elbow_yaw_{side}", f"elbow_post_{side}", 1.33, f"elbow_{side}", 1.45, 1.25),
                        ("fender_fold", f"fender_fold_{side}", f"elbow_{side}", 1.04, f"forearm_{side}", 1.16, 1.7),
                    ):
                        bore = {"instance": support, "radius_mm": bore_r, "min_each_band_mm": length}
                        if mechanism == "shoulder_sweep":
                            bore.update(min_bands=2, feature={"anchor_mm": [sign * 32., -8.3, 133.], "search_mm": 2.})
                        report[f"g1_{joint}"] = await call("engineering", action="pin_fit", project_id="g1",
                                                           expected_revision=g1["revision"], status="pass", spec={
                            "joint": joint, "pin": {"instance": pin, "radius_mm": pin_r},
                            "supports": [bore], "samples": samples,
                        })
                report["g1_swept_clearance_R"] = await call("engineering", action="swept_clearance", project_id="g1",
                                                           expected_revision=g1["revision"], status="pass", spec={
                    "inputs": samples, "checks": [{"a": a, "b": b} for a, b in (
                        ("upper_arm_R", "torso"), ("forearm_R", "torso"),
                        ("forearm_R", "front_wheel_R"), ("forearm_R", "upper_arm_R"),
                    )],
                })
                # Reproduce the ordering error documented in the arm photo
                # checkpoints with the release bodies and identical endpoints.
                early_elbow = dict(samples[0]["drivers"])
                early_elbow["elbow_yaw_R"] = samples[-1]["drivers"]["elbow_yaw_R"]
                report["g1_elbow_first_negative"] = await call(
                    "engineering", action="swept_clearance", project_id="g1", expected_revision=g1["revision"], status="fail", spec={
                        "inputs": [samples[0], {"t": samples[2]["t"], "drivers": early_elbow}, samples[-1]],
                        "checks": [{"a": "forearm_R", "b": part} for part in ("torso", "front_wheel_R", "upper_arm_R")],
                    })
            if ressha:
                original_blend = ressha / "models/red-ressha-final.blend"
                door_spec = runpy.run_path(str(REPO / "methods/jaeger-blender-conservation/verify_ressha.py"))["door_spec"]
                visual = door_spec(original_blend)
                report["ressha_blender"] = await call("engineering", action="blender_conservation", status="pass", spec=visual)
                if blender_negative:
                    report["ressha_blender_negative"] = await call("engineering", action="blender_conservation",
                                                                    status="fail", spec={
                        **visual, "blend_path": str(blender_negative), "reference_blend_path": str(original_blend),
                    })
                source = REPO / "examples/red_ressha/cad_door_carriers.py"
                await call("project", action="create", name="Ressha native door carriers", project_id="ressha")
                door = await call("build", project_id="ressha", source_path=str(source))
                door_angles = math.radians(100)
                scans = {
                    "synchronous": [(0., 0.), (-door_angles, door_angles)],
                    "left_then_right": [(0., 0.), (-door_angles, 0.), (-door_angles, door_angles)],
                    "right_then_left": [(0., 0.), (0., door_angles), (-door_angles, door_angles)],
                }
                for name, route_angles in scans.items():
                    report[f"ressha_{name}"] = await call("engineering", action="swept_clearance", project_id="ressha",
                                                          expected_revision=door["revision"], status="pass", spec={
                        "inputs": [{"t": i, "drivers": {"L.swing": left, "R.swing": right}}
                                   for i, (left, right) in enumerate(route_angles)],
                        "checks": [{"a": a, "b": b} for a, b in (
                            ("L.arm", "guide"), ("R.arm", "guide"), ("L.arm", "R.arm"),
                        )],
                        "max_intervals": 1024,
                    })
                for side in ("L", "R"):
                    report[f"ressha_pin_{side}"] = await call("engineering", action="pin_fit", project_id="ressha",
                                                            expected_revision=door["revision"], status="pass", spec={
                        "joint": f"{side}.swing", "pin": {"instance": f"{side}.pin", "radius_mm": .75},
                        "supports": [{"instance": f"{side}.arm", "radius_mm": .85, "min_each_band_mm": 3.}],
                    })
            return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--geometry-spec", type=Path, help="Optional known nonmatching geometry case")
    parser.add_argument("--g1-cad", type=Path, help="Optional G1 release CAD directory with source and saved poses")
    parser.add_argument("--ressha", type=Path, help="Optional Ressha project root with final Blender scene")
    parser.add_argument("--geometry-3d-cases", type=Path, help="Optional directory with generated G1 3D case specs")
    parser.add_argument("--blender-negative", type=Path, help="Optional disposable Ressha .blend with known faults")
    parser.add_argument("--static-cases", type=Path, help="Optional directory with generated G1 gravity cases")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="mcp-", dir=args.output.resolve()))
    result = asyncio.run(verify(root, args.geometry_spec, args.g1_cad.resolve() if args.g1_cad else None,
                                args.ressha.resolve() if args.ressha else None, args.geometry_3d_cases,
                                args.blender_negative.resolve() if args.blender_negative else None, args.static_cases))
    path = root / "verification.json"
    path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(path)


if __name__ == "__main__":
    main()
