"""Blender camera and sparse landmarks for the exterior shots.

In Blender: from tools.sfm_scaffold import load
Outside Blender: .venv/Scripts/python tools/sfm_scaffold.py --check l1_pullout
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _folder(shot):
    shots = json.loads((ROOT / "shots.json").read_text(encoding="utf-8"))["shots"]
    if shot not in shots or shots[shot]["kind"] != "ext":
        raise ValueError(f"Unknown exterior shot {shot!r}")
    return ROOT / "shots" / shot / "sfm"


def _read_points(path):
    import numpy as np

    with path.open("rb") as stream:
        header = []
        for line in stream:
            header.append(line.decode("ascii").strip())
            if header[-1] == "end_header":
                break
        schema = ["property float x", "property float y", "property float z",
                  "property uchar red", "property uchar green", "property uchar blue"]
        if (header[:2] != ["ply", "format binary_little_endian 1.0"] or
                header[3:] != schema + ["end_header"] or not header[2].startswith("element vertex ")):
            raise ValueError(f"Unexpected scaffold PLY header in {path}")
        count = int(header[2].split()[-1])
        points = np.fromfile(stream, dtype=[("xyz", "<f4", (3,)), ("rgb", "u1", (3,))])
    if len(points) != count or count == 0:
        raise ValueError(f"Expected {count} landmarks, found {len(points)} in {path}")
    return points


def load(shot, model=0, scale=1.0, loc=(0, 0, 0), rot_deg=(0, 0, 0)):
    """Make the solved camera active and return it and its vertex-only landmark mesh.

    Both share a transform parent. Models within one shot have independent origins.
    The vertex colors are available in the POINT-domain 'Color' attribute.
    """
    import bpy
    import numpy as np
    import sr

    scale = float(scale)
    if not math.isfinite(scale) or scale <= 0:
        raise ValueError("Scaffold scale must be finite and positive")
    folder = _folder(shot)
    keys = sr.cam.load_keys(str(folder / f"keys_{model}.json"))
    points = _read_points(folder / f"points_{model}.ply")
    scene = bpy.context.scene
    group = scene.collection.children.get("sfm_scaffold")
    if group is None:
        group = bpy.data.collections.new("sfm_scaffold")
        scene.collection.children.link(group)
    group.hide_render = True

    name = f"{shot}_sfm_{model}"
    parent = bpy.data.objects.new(name, None)
    scene.collection.objects.link(parent)
    parent.location = loc
    parent.rotation_euler = [math.radians(v) for v in rot_deg]
    parent.scale = (scale,) * 3

    mesh = bpy.data.meshes.new(name + "_landmarks")
    mesh.vertices.add(len(points))
    mesh.vertices.foreach_set("co", np.ascontiguousarray(points["xyz"]).ravel())
    mesh.update()
    colors = mesh.color_attributes.new("Color", "BYTE_COLOR", "POINT")
    rgba = np.ones((len(points), 4), dtype=np.float32)
    rgba[:, :3] = points["rgb"] / 255.0
    colors.data.foreach_set("color_srgb", rgba.ravel())
    cloud = bpy.data.objects.new(mesh.name, mesh)
    group.objects.link(cloud)
    cloud.hide_render = True
    cloud.parent = parent

    cam = sr.cam.make(name + "_camera", lens=keys[0]["lens"], sensor=36.0)
    cam.data.clip_start = 0.005 * scale
    cam.data.clip_end = 20000.0 * scale
    cam.parent = parent
    sr.cam.set_keys(cam, keys)
    return cam, cloud


def _spheres(cloud, cam):
    """Instance small emissive icospheres at the actual imported mesh vertices."""
    import bpy

    scene = bpy.context.scene
    marker = bpy.data.objects.new("check_landmarks", cloud.data)
    scene.collection.objects.link(marker)
    marker.parent = cloud.parent
    material = bpy.data.materials.new("landmark_emission")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    emission = nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = (0.23, 0.91, 0.71, 1.0)
    material.node_tree.links.new(emission.outputs[0], nodes["Material Output"].inputs["Surface"])
    tree = bpy.data.node_groups.new("check_spheres", "GeometryNodeTree")
    tree.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    tree.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    new, link = tree.nodes.new, tree.links.new
    source, target = new("NodeGroupInput"), new("NodeGroupOutput")
    sphere = new("GeometryNodeMeshIcoSphere")
    sphere.inputs["Subdivisions"].default_value = 1
    assign = new("GeometryNodeSetMaterial")
    assign.inputs["Material"].default_value = material
    link(sphere.outputs["Mesh"], assign.inputs["Geometry"])
    instances = new("GeometryNodeInstanceOnPoints")
    link(source.outputs[0], instances.inputs["Points"])
    link(assign.outputs[0], instances.inputs["Instance"])
    distance = new("ShaderNodeVectorMath")
    distance.operation = "DISTANCE"
    link(new("GeometryNodeInputPosition").outputs[0], distance.inputs[0])
    info = new("GeometryNodeObjectInfo")
    info.transform_space = "RELATIVE"
    info.inputs["Object"].default_value = cam
    link(info.outputs["Location"], distance.inputs[1])
    size = new("ShaderNodeMath")
    size.operation = "MULTIPLY"
    size.inputs[1].default_value = 2.0 * 36.0 / (1280 * cam.data.lens)
    link(distance.outputs["Value"], size.inputs[0])
    link(size.outputs[0], instances.inputs["Scale"])
    link(instances.outputs[0], target.inputs[0])
    marker.modifiers.new("check_spheres", "NODES").node_group = tree


def _render(shot, dest):
    import bpy
    import sr

    for keyfile in sorted(_folder(shot).glob("keys_*.json")):
        model = int(keyfile.stem.split("_")[-1])
        scene = sr.scene.reset(shot)
        cam, points = load(shot, model, scale=1.25, loc=(7, -3, 5), rot_deg=(17, -23, 39))
        _spheres(points, cam)
        keys = sr.cam.load_keys(str(keyfile))
        for i in range(4):
            f = keys[round(i * (len(keys) - 1) / 3)]["f"]
            scene.frame_set(f)
            scene.render.filepath = str(dest / f"{model}_{f:04d}.png")
            bpy.ops.render.render(write_still=True)


def check(shot):
    import cv2
    import numpy as np

    folder = _folder(shot)
    if not list(folder.glob("keys_*.json")):
        raise ValueError(f"No solved model in {folder}")
    bash = shutil.which("bash")
    if os.name == "nt":
        git_bash = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Git/bin/bash.exe"
        if git_bash.exists():
            bash = str(git_bash)
    if not bash:
        raise FileNotFoundError("Git Bash is required to run tools/bl.sh")
    with tempfile.TemporaryDirectory(dir=folder, prefix="check_") as tmp:
        dest = Path(tmp)
        env = dict(os.environ, BL_RENDER_LOCK="1", PYTHONDONTWRITEBYTECODE="1")
        for name in ("TEMP", "TMP", "TMPDIR"):
            env[name] = tmp
        subprocess.run([bash, "tools/bl.sh", "tools/sfm_scaffold.py", "--",
                        "--render-check", shot, dest.as_posix()], cwd=ROOT, env=env, check=True)
        capture = cv2.VideoCapture(str(ROOT / "ref/source.mp4"))
        rows = []
        try:
            for path in sorted(dest.glob("*.png")):
                model, frame = path.stem.split("_")
                capture.set(cv2.CAP_PROP_POS_FRAMES, int(frame))
                ok, ref = capture.read()
                render = cv2.imread(str(path))
                if not ok or render is None or not np.any(render > 30):
                    raise RuntimeError(f"Missing reference or empty sphere render for {path.name}")
                row = np.hstack([cv2.resize(ref, (640, 282), interpolation=cv2.INTER_AREA), render])
                row = cv2.copyMakeBorder(row, 27, 0, 0, 0, cv2.BORDER_CONSTANT)
                cv2.putText(row, f"{shot}   model {model}   frame {frame}   |   reference", (10, 19),
                            cv2.FONT_HERSHEY_SIMPLEX, .52, (235, 235, 235), 1, cv2.LINE_AA)
                cv2.putText(row, "Blender camera   |   emissive landmarks", (650, 19),
                            cv2.FONT_HERSHEY_SIMPLEX, .52, (235, 235, 235), 1, cv2.LINE_AA)
                rows.append(row)
        finally:
            capture.release()
        if len(rows) != 4 * len(list(folder.glob("keys_*.json"))):
            raise RuntimeError(f"Incomplete check renders for {shot}")
        # Publish with the shot folder's access permissions. On Windows the
        # private ACL from TemporaryDirectory would survive a rename out of it.
        staging = folder / f".{dest.name}.jpg"
        try:
            if not cv2.imwrite(str(staging), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 91]):
                raise OSError("Could not write contact sheet")
            staging.replace(folder / "check.jpg")
        finally:
            staging.unlink(missing_ok=True)


if __name__ == "__main__":
    if "--render-check" in sys.argv:
        shot, dest = sys.argv[sys.argv.index("--render-check") + 1:]
        _render(shot, Path(dest))
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--check", required=True, metavar="SHOT")
        check(parser.parse_args().check)
