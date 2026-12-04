"""Give mechanism-library entries pictures and a 3D view.

Three steps, each optional:

  --scenes         build scene packages for the native templates and the imported bearing
                   (methods/mechanism-library/previews/scenes/<name>/: scene.json, meshes/, animation.json)
  --catalog        write the ``preview`` block of every entry listed in PREVIEWS into catalog.json
  --shoot URL      photograph each view through a running workbench (needs node and Playwright;
                   set PLAYWRIGHT_PATH to the Playwright package folder if it is not on node's path)

usage: python scripts/library_previews.py --scenes --catalog --shoot http://127.0.0.1:8765
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / "methods" / "mechanism-library"
PREVIEWS_DIR = LIBRARY / "previews"
DEMO3 = "D:/Craft/projects/kabutack-demo3/export/scene"
# frames of the demo3 animation; the last three were found by measuring the tracks
NORMAL, SUPER, SQUAT, PUNCH, HATCH_OPEN, HELMET_UP = 0, 2049, 1100, 1663, 1239, 1124
MATERIALS = {
    "body": {"color": [0.62, 0.64, 0.67], "metallic": 0.0, "roughness": 0.45},
    "moving": {"color": [0.85, 0.33, 0.06], "metallic": 0.0, "roughness": 0.4},
    "pin": {"color": [0.78, 0.79, 0.81], "metallic": 1.0, "roughness": 0.3},
    "dark": {"color": [0.05, 0.05, 0.06], "metallic": 0.0, "roughness": 0.4},
}

# Native recipes: which material each instance gets and which driver states to show, in order.
NATIVE = {
    "native.captured-hinge": {
        "scene": "captured-hinge", "source": "native/captured_hinge/entry.py",
        "materials": {"fork": "body", "leaf": "moving", "pin": "pin", "keeper": "dark"},
        "states": [("合拢", {"fold": 0.0}), ("展开 90°", {"fold": math.pi / 2})],
    },
    "native.recessed-double-axis": {
        "scene": "recessed-double-axis", "source": "native/recessed_double_axis/entry.py",
        "materials": {"fixed_frame": "body", "pivot": "dark", "arm_socket": "moving"},
        "states": [("收在凹座里", {}), ("竖轴转出", {"sweep": "max"}), ("横轴翻折", {"sweep": "max", "fold": "max"})],
    },
    "native.reversible-dock": {
        "scene": "reversible-dock", "source": "native/reversible_dock/entry.py",
        "materials": {"housing": "body", "tongue": "moving", "gate": "dark"},
        "states": [("开闸，插舌在外", {"slide": "min", "lift": "max"}), ("插入到位", {"slide": "max", "lift": "max"}),
                   ("落闸锁住", {"slide": "max", "lift": "min"})],
    },
}

# What each entry shows: parts of a scene, the part that stays still, and the frames to photograph.
PREVIEWS = {
    "reference.demo3-flip-crank": dict(scene=DEMO3, parts=["core", "AP_crank", "AP_cap", "BP_crank", "BP_cap"], anchor="core",
                                       focus=["AP_crank", "AP_cap", "BP_crank", "BP_cap"],
                                       frames=[("普通形态", NORMAL), ("超级形态", SUPER)]),
    "reference.demo3-cap-clevis": dict(scene=DEMO3, parts=["BP_crank", "BP_cap", "BP_ut"], anchor="BP_crank",
                                       frames=[("直立", SUPER), ("出拳", PUNCH)]),
    "reference.demo3-roll-sleeve": dict(scene=DEMO3, parts=["AP_ut", "AP_lt", "AP_sh"], anchor="AP_ut",
                                        frames=[("普通形态（作手臂）", NORMAL), ("超级形态（作腿）", SUPER)]),
    "reference.demo3-u-channel": dict(scene=DEMO3, parts=["AP_lt", "AP_sh"], anchor="AP_lt",
                                      frames=[("伸直", SUPER), ("下蹲时弯曲", SQUAT)]),
    "reference.demo3-sliding-band": dict(scene=DEMO3, parts=["core", "band"], anchor="core", focus=["band"],
                                         frames=[("普通形态", NORMAL), ("超级形态", SUPER)]),
    "reference.demo3-hatch-stowed-head": dict(scene=DEMO3, parts=["core", "hatch", "neck", "shead"], anchor="core",
                                              focus=["hatch", "neck", "shead"],
                                              frames=[("头收在背舱里", NORMAL), ("舱门打开，头翻出途中", HATCH_OPEN), ("头翻出到位", SUPER)],
                                              yaw=2.5),
    "reference.demo3-folding-foot-slab": dict(scene=DEMO3, parts=["BP_sh", "BP_ankle", "BP_e1"], anchor="BP_sh",
                                              frames=[("作腿：脚板展开", NORMAL), ("作手臂：脚板折回", SUPER)]),
    "reference.demo3-toe-flap": dict(scene=DEMO3, parts=["AP_sh", "AP_ankle", "AP_e1"], anchor="AP_sh",
                                     frames=[("作手臂：脚尖折回", NORMAL), ("作腿：脚尖展开", SUPER)]),
    "reference.demo3-sliding-fist": dict(scene=DEMO3, parts=["AP_sh", "AP_ankle", "AP_e2"], anchor="AP_sh",
                                         frames=[("作手臂：拳头伸出", NORMAL), ("作腿：拳头收回", SUPER)]),
    "reference.demo3-removable-helmet": dict(scene=DEMO3, parts=["core", "helmet", "neck"], anchor=None, focus=["helmet"],
                                             frames=[("戴着头盔", NORMAL), ("头盔沿颈轴抬起", HELMET_UP)]),
    "freecad.lm8uu": dict(scene="previews/scenes/lm8uu", parts=[], anchor=None, frames=[("导入的 STEP", 0)]),
}


def _row_major(matrix) -> list[float]:
    return [float(value) for row in matrix for value in row]


def build_native(identifier: str, spec: dict) -> dict:
    """Export one native recipe as a scene package and return its preview entry."""
    sys.path.insert(0, str(ROOT / "src"))
    from mechharness import backend, kinematics

    target = PREVIEWS_DIR / "scenes" / spec["scene"]
    with tempfile.TemporaryDirectory(prefix="mechharness-preview-") as scratch:
        manifest = backend.build_scene(LIBRARY / spec["source"], Path(scratch) / "build")
        if target.exists():
            shutil.rmtree(target)
        (target / "meshes").mkdir(parents=True)
        definitions = {item["id"]: item for item in manifest["definitions"]}
        parts = []
        for instance in manifest["instances"]:
            definition = definitions[instance["definition_id"]]
            mesh = f"meshes/{instance['definition_id']}.stl"
            shutil.copyfile(definition["stl"], target / mesh)
            parts.append({"id": instance["id"], "pieces": [{
                "name": instance["id"], "material": spec["materials"].get(instance["id"], "body"), "mesh": mesh}]})
        limits = {relation["id"]: relation["limits"] for relation in manifest["relations"] if "limits" in relation}

        def drivers(state: dict) -> dict:
            values = {name: (low if 0 < low or high < 0 else 0.0) for name, (low, high) in limits.items()}
            for name, value in state.items():
                values[name] = {"min": limits[name][0], "max": limits[name][1]}.get(value, value)
            return values

        states = [(label, drivers(state)) for label, state in spec["states"]]
        tracks = {part["id"]: [] for part in parts}
        events, hold, move = [], 12, 36
        for index, (label, pose) in enumerate(states):
            steps = [pose] * hold
            if index + 1 < len(states):
                following = states[index + 1][1]
                steps += [{name: pose[name] + (following[name] - pose[name]) * (step + 1) / move for name in pose}
                          for step in range(move)]
            events.append({"frame": len(next(iter(tracks.values()))), "name": label})
            for values in steps:
                transforms = kinematics.evaluate(manifest, values)["transforms"]
                for name, track in tracks.items():
                    track.append(_row_major(transforms[name]))
    (target / "scene.json").write_text(json.dumps(
        {"unit": "mm", "up": "+Z", "front": "-Y", "materials": MATERIALS, "parts": parts}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    count = len(next(iter(tracks.values())))
    (target / "animation.json").write_text(json.dumps(
        {"fps": 24, "frame_count": count, "tracks": tracks, "events": events}, ensure_ascii=False), encoding="utf-8")
    return dict(scene=f"previews/scenes/{spec['scene']}", parts=[], anchor=None,
                frames=[(event["name"], event["frame"]) for event in events])


def build_bearing() -> None:
    from build123d import export_stl, import_step

    target = PREVIEWS_DIR / "scenes" / "lm8uu"
    if target.exists():
        shutil.rmtree(target)
    (target / "meshes").mkdir(parents=True)
    export_stl(import_step(LIBRARY / "assets/freecad-lm8uu/LM8uu.stp"), str(target / "meshes/lm8uu.stl"))
    (target / "scene.json").write_text(json.dumps(
        {"unit": "mm", "up": "+Z", "front": "-Y", "materials": MATERIALS,
         "parts": [{"id": "lm8uu", "pieces": [{"name": "lm8uu", "material": "pin", "mesh": "meshes/lm8uu.stl"}]}]},
        ensure_ascii=False, indent=1), encoding="utf-8")


def preview_block(identifier: str, spec: dict) -> dict:
    slug = identifier.split(".", 1)[1]
    return {
        "view": {"scene": spec["scene"], "parts": spec["parts"], "anchor": spec["anchor"], "focus": spec.get("focus", []),
                 "frames": [{"label": label, "frame": frame} for label, frame in spec["frames"]],
                 **({"yaw": spec["yaw"]} if "yaw" in spec else {})},
        "images": [{"file": f"previews/{slug}__{index}.png", "caption": label}
                   for index, (label, _) in enumerate(spec["frames"])],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--scenes", action="store_true")
    parser.add_argument("--catalog", action="store_true")
    parser.add_argument("--shoot", metavar="URL")
    parser.add_argument("--only", help="entry id; default is every entry")
    args = parser.parse_args()
    previews = dict(PREVIEWS)
    for identifier, spec in NATIVE.items():
        package = PREVIEWS_DIR / "scenes" / spec["scene"]
        if args.scenes and args.only in (None, identifier):
            previews[identifier] = build_native(identifier, spec)
            print("scene", identifier, package)
        elif (package / "animation.json").is_file():
            events = json.loads((package / "animation.json").read_text(encoding="utf-8"))["events"]
            previews[identifier] = dict(scene=f"previews/scenes/{spec['scene']}", parts=[], anchor=None,
                                        frames=[(event["name"], event["frame"]) for event in events])
    if args.scenes and args.only in (None, "freecad.lm8uu"):
        build_bearing()
        print("scene freecad.lm8uu")
    if args.only:
        previews = {args.only: previews[args.only]}
    blocks = {identifier: preview_block(identifier, spec) for identifier, spec in previews.items()}
    catalog_path = LIBRARY / "catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    if args.catalog:
        # The catalogue is laid out by hand, so only the preview line of each entry is written.
        text = catalog_path.read_text(encoding="utf-8")
        for identifier, block in blocks.items():
            line = f'      "preview": {json.dumps(block, ensure_ascii=False)},\n'
            pattern = re.compile(r'(^[ \t]*"id": "' + re.escape(identifier) + r'",\n)([ \t]*"preview": .*\n)?', re.M)
            text, count = pattern.subn(lambda match: match.group(1) + line, text, count=1)
            if count != 1:
                raise SystemExit(f"entry not found in catalog.json: {identifier}")
        written = {entry["id"]: entry.get("preview") for entry in json.loads(text)["entries"] if entry["id"] in blocks}
        if written != blocks:
            raise SystemExit("catalog.json did not take the preview lines")
        catalog_path.write_text(text, encoding="utf-8")
        print("catalog", len(blocks), "entries")
    if args.shoot:
        projects = json.loads((ROOT / "config/workbench.json").read_text(encoding="utf-8"))["projects"]
        roots = [(ROOT / (name["path"] if isinstance(name, dict) else name)).resolve() for name in projects]
        if ROOT.resolve() not in roots:
            roots.append(ROOT.resolve())
        jobs = []
        for identifier, block in blocks.items():
            view = block["view"]
            scene = Path(view["scene"])
            scene = scene.resolve() if scene.is_absolute() else (LIBRARY / scene).resolve()
            owner = max((index for index, root in enumerate(roots) if scene.is_relative_to(root)),
                        key=lambda index: len(roots[index].parts))
            for frame, image in zip(view["frames"], block["images"]):
                query = {"project": owner, "scene": scene.relative_to(roots[owner]).as_posix(), "frame": frame["frame"],
                         "parts": ",".join(view["parts"]), **({"anchor": view["anchor"]} if view["anchor"] else {}),
                         **({"focus": ",".join(view["focus"])} if view["focus"] else {}),
                         **({"yaw": view["yaw"]} if "yaw" in view else {})}
                jobs.append({"query": query, "file": str(LIBRARY / image["file"])})
        PREVIEWS_DIR.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory() as scratch:
            listing = Path(scratch) / "jobs.json"
            listing.write_text(json.dumps({"url": args.shoot.rstrip("/"), "jobs": jobs}), encoding="utf-8")
            return subprocess.run(["node", str(ROOT / "scripts/library_shots.js"), str(listing)],
                                  env={**os.environ}, check=False).returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
