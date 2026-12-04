"""Small internal helpers shared by the sr modules (not part of the fixed interface)."""
import json
import math
import os

import bpy
from mathutils import Matrix, Vector, Euler, Quaternion

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def die(msg):
    raise RuntimeError("[sr] " + msg)


def vec3(v, what="value"):
    try:
        if isinstance(v, (int, float)):
            return Vector((float(v),) * 3)
        t = tuple(float(x) for x in v)
    except Exception:
        die(f"{what} must be a 3-number list, got {v!r}")
    if len(t) != 3:
        die(f"{what} must have 3 numbers, got {v!r}")
    return Vector(t)


def euler_deg(rot, what="rot"):
    r = vec3(rot, what)
    return Euler((math.radians(r.x), math.radians(r.y), math.radians(r.z)), 'XYZ')


def link(obj, coll=None):
    """Link obj to coll (default: the scene's active collection)."""
    if coll is None:
        coll = bpy.context.collection or bpy.context.scene.collection
    if obj.name not in coll.objects:
        coll.objects.link(obj)
    return obj


def set_material(obj, mat):
    if mat is None:
        return
    if isinstance(mat, str):
        m = bpy.data.materials.get(mat)
        if m is None:
            die(f"material '{mat}' does not exist (create it with sr.mat.* first)")
        mat = m
    if obj.data is None or not hasattr(obj.data, "materials"):
        return
    obj.data.materials.clear()
    obj.data.materials.append(mat)


def shots_json():
    p = os.path.join(ROOT, "shots.json")
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def shot_range(shot_id):
    """(f0, f1) for a shot from shots.json, or None if the shot is not listed."""
    try:
        s = shots_json()["shots"].get(shot_id)
    except Exception:
        return None
    if not s:
        return None
    return int(s["f0"]), int(s["f1"])


def look_quat(loc, look, roll_deg=0.0, up=(0.0, 0.0, 1.0)):
    """Quaternion that points an object's -Z axis from loc to look, local +Y towards `up`.
    roll_deg rotates about the viewing axis (positive = camera turns counter-clockwise,
    so the image content turns clockwise). Robust when looking straight up/down."""
    f = (vec3(look, "look") - vec3(loc, "loc"))
    if f.length < 1e-9:
        die(f"look point equals loc ({tuple(loc)}); camera has no direction")
    f.normalize()
    u = vec3(up, "up").normalized()
    if f.cross(u).length < 1e-4:          # looking along the up hint: fall back to +Y as up
        u = Vector((0.0, 1.0, 0.0))
        if f.cross(u).length < 1e-4:
            u = Vector((1.0, 0.0, 0.0))
    right = f.cross(u).normalized()
    cam_up = right.cross(f).normalized()
    m = Matrix((right, cam_up, -f)).transposed()   # columns: X=right, Y=up, Z=-forward
    q = m.to_quaternion()
    if roll_deg:
        q = q @ Quaternion((0.0, 0.0, 1.0), math.radians(roll_deg))
    return q


def fcurves_of(id_data):
    """All fcurves of an ID's action (works with 4.4+ layered actions)."""
    ad = getattr(id_data, "animation_data", None)
    if not ad or not ad.action:
        return []
    act = ad.action
    try:
        return list(act.fcurves)
    except Exception:
        pass
    out = []
    for layer in getattr(act, "layers", []):
        for strip in layer.strips:
            for bag in getattr(strip, "channelbags", []):
                out.extend(bag.fcurves)
    return out


def add_frame_driver(socket_or_owner, path_or_none, expr):
    """Add a driver using only the built-in `frame` variable (simple expression, no Python needed)."""
    if path_or_none is None:
        fc = socket_or_owner.driver_add("default_value")
    else:
        fc = socket_or_owner.driver_add(path_or_none)
    fc.driver.type = 'SCRIPTED'
    fc.driver.expression = expr
    return fc
