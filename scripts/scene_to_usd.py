"""Turn a scene package into OpenUSD: one asset file per part, one assembly that references them.

Needs the OpenUSD Python libraries (``pxr``). Blender ships them, so this runs without installing anything:

    blender -b --factory-startup --python scripts/scene_to_usd.py -- <scene dir> <out dir> \
        [--joints joints.json] [--mode name=frame ...] [--name Kabutack]

What is written
    <out>/parts/<part>.usdc   the part's meshes and materials, in the part's own frame
    <out>/assembly.usda       references to the parts, placed by a variant set ``mode``:
                                ``film``  every frame of animation.json as time samples (the default)
                                one variant per --mode, the pose of that frame held still
                              and, with --joints, one physics joint per row of the joint table
                              (revolute or prismatic, axis, pivot, limits) between the two parts it connects

Units and axes are taken from the package: millimetres, Z up. A scene package holds triangle meshes, so does the
USD. It is the assembly and delivery layer; the solids that interference checks need stay in the CAD source.
"""
import json
import math
import re
import struct
import sys
from pathlib import Path

import numpy as np
from pxr import Gf, Kind, Sdf, Usd, UsdGeom, UsdPhysics, UsdShade, Vt


def arguments():
    extra = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    positional = [word for index, word in enumerate(extra) if not word.startswith("--") and (index == 0 or extra[index - 1] not in ("--joints", "--name", "--mode"))]
    if len(positional) != 2:
        raise SystemExit(__doc__)
    option = lambda flag, default=None: extra[extra.index(flag) + 1] if flag in extra else default  # noqa: E731
    modes = dict(word.split("=") for index, word in enumerate(extra) if index and extra[index - 1] == "--mode")
    return Path(positional[0]), Path(positional[1]), option("--joints"), option("--name", "Assembly"), {k: int(v) for k, v in modes.items()}


def prim_name(text):
    name = re.sub(r"[^A-Za-z0-9_]", "_", text)
    return name if re.match(r"[A-Za-z_]", name) else "_" + name


def read_stl(path):
    """Binary STL as welded points and triangle indices."""
    raw = path.read_bytes()
    count = struct.unpack_from("<I", raw, 80)[0]
    records = np.frombuffer(raw, dtype=[("n", "<f4", 3), ("v", "<f4", 9), ("a", "<u2")], count=count, offset=84)
    corners = records["v"].reshape(-1, 3)
    points, index = np.unique(np.round(corners, 5), axis=0, return_inverse=True)
    return points.astype(np.float32), index.reshape(-1).astype(np.int32)


def matrix(rows):
    """Row-major 4x4 with the translation in the last column -> USD's row-vector matrix."""
    return Gf.Matrix4d(*[float(rows[c * 4 + r]) for r in range(4) for c in range(4)])


def write_part(path, part, scene_dir, materials):
    stage = Usd.Stage.CreateNew(str(path))
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 0.001)
    root = UsdGeom.Xform.Define(stage, "/" + prim_name(part["id"]))
    stage.SetDefaultPrim(root.GetPrim())
    Usd.ModelAPI(root.GetPrim()).SetKind(Kind.Tokens.component)
    looks, triangles = {}, 0
    for piece in part["pieces"]:
        points, index = read_stl(scene_dir / piece["mesh"])
        mesh = UsdGeom.Mesh.Define(stage, root.GetPath().AppendChild(prim_name(piece["name"])))
        mesh.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(points))
        mesh.CreateFaceVertexCountsAttr(Vt.IntArray.FromNumpy(np.full(len(index) // 3, 3, dtype=np.int32)))
        mesh.CreateFaceVertexIndicesAttr(Vt.IntArray.FromNumpy(index))
        mesh.CreateSubdivisionSchemeAttr(UsdGeom.Tokens.none)
        mesh.CreateExtentAttr([Gf.Vec3f(*points.min(0).tolist()), Gf.Vec3f(*points.max(0).tolist())])
        UsdPhysics.CollisionAPI.Apply(mesh.GetPrim())
        triangles += len(index) // 3
        name = piece.get("material") or "default"
        if name not in looks:
            spec = materials.get(name, {})
            look = UsdShade.Material.Define(stage, root.GetPath().AppendPath("Looks/" + prim_name(name)))
            shader = UsdShade.Shader.Define(stage, look.GetPath().AppendChild("surface"))
            shader.CreateIdAttr("UsdPreviewSurface")
            shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*spec.get("color", [0.6, 0.6, 0.62])))
            shader.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(float(spec.get("metallic", 0)))
            shader.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(float(spec.get("roughness", 0.5)))
            look.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), "surface")
            looks[name] = look
        UsdShade.MaterialBindingAPI.Apply(mesh.GetPrim()).Bind(looks[name])
    stage.GetRootLayer().Save()
    return triangles


def axis_rotation(axis):
    """Quaternion that turns USD's joint axis X onto the given unit axis."""
    target = Gf.Vec3d(*axis).GetNormalized()
    return Gf.Quatf(Gf.Rotation(Gf.Vec3d(1, 0, 0), target).GetQuat())


def main():
    scene_dir, out, joints_path, name, modes = arguments()
    scene = json.loads((scene_dir / "scene.json").read_text(encoding="utf-8"))
    animation_path = scene_dir / "animation.json"
    animation = json.loads(animation_path.read_text(encoding="utf-8")) if animation_path.is_file() else None
    (out / "parts").mkdir(parents=True, exist_ok=True)
    triangles = 0
    for part in scene["parts"]:
        triangles += write_part(out / "parts" / (prim_name(part["id"]) + ".usdc"), part, scene_dir, scene.get("materials", {}))

    stage = Usd.Stage.CreateNew(str(out / "assembly.usda"))
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 0.001)
    root = UsdGeom.Xform.Define(stage, "/" + prim_name(name))
    stage.SetDefaultPrim(root.GetPrim())
    Usd.ModelAPI(root.GetPrim()).SetKind(Kind.Tokens.assembly)
    UsdPhysics.Scene.Define(stage, root.GetPath().AppendChild("physics"))
    frames = animation["frame_count"] if animation else 0
    if animation:
        stage.SetStartTimeCode(0)
        stage.SetEndTimeCode(frames - 1)
        stage.SetTimeCodesPerSecond(animation.get("fps", 30))
        stage.SetFramesPerSecond(animation.get("fps", 30))
    ops = {}
    for part in scene["parts"]:
        prim = UsdGeom.Xform.Define(stage, root.GetPath().AppendPath("parts/" + prim_name(part["id"])))
        prim.GetPrim().GetReferences().AddReference("./parts/" + prim_name(part["id"]) + ".usdc")
        UsdPhysics.RigidBodyAPI.Apply(prim.GetPrim())
        ops[part["id"]] = prim.AddTransformOp()
    variants = root.GetPrim().GetVariantSets().AddVariantSet("mode")
    tracks = animation["tracks"] if animation else {}
    for mode, frame in modes.items():
        variants.AddVariant(mode)
        variants.SetVariantSelection(mode)
        with variants.GetVariantEditContext():
            for part, op in ops.items():
                if part in tracks:
                    op.Set(matrix(tracks[part][min(frame, len(tracks[part]) - 1)]))
    if animation:
        variants.AddVariant("film")
        variants.SetVariantSelection("film")
        with variants.GetVariantEditContext():
            for part, op in ops.items():
                for frame, rows in enumerate(tracks.get(part, [])):
                    op.Set(matrix(rows), frame)
            for event in animation.get("events", []):
                root.GetPrim().SetCustomDataByKey("events:" + prim_name(event["name"]) + "_" + str(event["frame"]), event["frame"])
    joints = json.loads(Path(joints_path).read_text(encoding="utf-8")) if joints_path else []
    written = 0
    for joint in joints:
        if joint["parent"] not in ops or joint["child"] not in ops:
            continue
        path = root.GetPath().AppendPath("joints/" + prim_name(joint["id"]))
        low, high = joint["limits"]
        if joint["type"] == "revolute":
            prim = UsdPhysics.RevoluteJoint.Define(stage, path)
            low, high = math.degrees(low), math.degrees(high)          # USD states angular limits in degrees
        elif joint["type"] == "prismatic":
            prim = UsdPhysics.PrismaticJoint.Define(stage, path)
        else:
            continue
        prim.CreateAxisAttr("X")
        prim.CreateLowerLimitAttr(float(low))
        prim.CreateUpperLimitAttr(float(high))
        prim.CreateBody0Rel().SetTargets([root.GetPath().AppendPath("parts/" + prim_name(joint["parent"]))])
        prim.CreateBody1Rel().SetTargets([root.GetPath().AppendPath("parts/" + prim_name(joint["child"]))])
        # Parts are modelled in one common frame at the zero pose, so the pivot has the same coordinates in both bodies.
        pivot, turn = Gf.Vec3f(*[float(v) for v in joint["origin"]]), axis_rotation(joint["axis"])
        prim.CreateLocalPos0Attr(pivot)
        prim.CreateLocalPos1Attr(pivot)
        prim.CreateLocalRot0Attr(turn)
        prim.CreateLocalRot1Attr(turn)
        written += 1
    stage.GetRootLayer().Save()
    print(f"USD-PACKAGE parts={len(ops)} triangles={triangles} frames={frames} modes={list(modes) + (['film'] if animation else [])} joints={written} out={out}")


main()
