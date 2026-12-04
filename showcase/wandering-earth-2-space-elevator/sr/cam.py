"""Camera creation and keyframing."""
import json
import math
import random

import bpy
from mathutils import Quaternion

from .util import die, vec3, euler_deg, look_quat, link, fcurves_of

_INTERP = {"BEZIER", "LINEAR", "CONSTANT"}


def make(name="cam", lens=35.0, sensor=36.0):
    """Create a camera object (horizontal sensor fit), make it the scene camera, return it."""
    data = bpy.data.cameras.new(name)
    data.lens = float(lens)
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = float(sensor)
    data.clip_start = 0.05
    data.clip_end = 20000.0
    cam = bpy.data.objects.new(name, data)
    cam.rotation_mode = 'QUATERNION'
    link(cam, bpy.context.scene.collection)
    bpy.context.scene.camera = cam
    return cam


def _key_quat(k):
    if "look" in k:
        return look_quat(k["loc"], k["look"], float(k.get("roll", 0.0)), k.get("up", (0, 0, 1)))
    if "rot" in k:
        q = euler_deg(k["rot"], "rot").to_quaternion()
        if k.get("roll"):
            q = q @ Quaternion((0.0, 0.0, 1.0), math.radians(float(k["roll"])))
        return q
    return None


def set_keys(cam, keys):
    """Keyframe camera location / rotation / lens / focus from a list of key dicts (see DESIGN.md).
    Replaces any previous animation on the camera. Rotation is stored as quaternions with
    consecutive keys forced into the same hemisphere, so look-at keys never flip; between two keys
    the camera turns the short way (keys more than ~150 deg apart need an intermediate key).
    Call shake() after set_keys (set_keys clears modifiers)."""
    if cam is None or cam.type != 'CAMERA':
        die("set_keys: first argument must be a camera object (use sr.cam.make)")
    if not keys:
        die("set_keys: keys list is empty")
    for i, k in enumerate(keys):
        if "f" not in k or "loc" not in k:
            die(f"set_keys: key #{i} needs 'f' and 'loc': {k}")
        if "look" in k and "rot" in k:
            die(f"set_keys: key #{i} has both 'look' and 'rot'; use one")
        it = str(k.get("interp", "BEZIER")).upper()
        if it not in _INTERP:
            die(f"set_keys: key #{i} interp must be one of {_INTERP}, got {k.get('interp')}")
    keys = sorted(keys, key=lambda k: int(k["f"]))
    cam.animation_data_clear()
    cam.data.animation_data_clear()
    cam.rotation_mode = 'QUATERNION'
    d = cam.data
    has_focus = any("focus" in k for k in keys)
    if has_focus:
        d.dof.use_dof = True
    prev_q = None
    interp_of = {}
    for k in keys:
        f = int(k["f"])
        interp_of[f] = str(k.get("interp", "BEZIER")).upper()
        cam.location = vec3(k["loc"], "loc")
        cam.keyframe_insert("location", frame=f)
        q = _key_quat(k)
        if q is None:
            if prev_q is None:
                die(f"set_keys: first key (f={f}) needs 'look' or 'rot'")
            q = prev_q.copy()          # no orientation given: hold previous
        if prev_q is not None and prev_q.dot(q) < 0.0:
            q.negate()
        cam.rotation_quaternion = q
        cam.keyframe_insert("rotation_quaternion", frame=f)
        prev_q = q
        if "lens" in k:
            d.lens = float(k["lens"])
            d.keyframe_insert("lens", frame=f)
        if "focus" in k:
            d.dof.focus_distance = float(k["focus"])
            d.dof.keyframe_insert("focus_distance", frame=f)
        if "fstop" in k:
            d.dof.aperture_fstop = float(k["fstop"])
            d.dof.keyframe_insert("aperture_fstop", frame=f)
            if not has_focus:
                d.dof.use_dof = True
    for fc in fcurves_of(cam) + fcurves_of(d):
        for kp in fc.keyframe_points:
            it = interp_of.get(int(round(kp.co.x)), "BEZIER")
            kp.interpolation = it
            kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
        fc.update()
    bpy.context.scene.frame_set(bpy.context.scene.frame_current)
    return cam


def _ensure_fcurves(cam, path, n):
    """Make sure cam has fcurves for path[0..n-1]; key current value if missing."""
    have = {(fc.data_path, fc.array_index): fc for fc in fcurves_of(cam)}
    out = []
    for i in range(n):
        fc = have.get((path, i))
        if fc is None:
            cam.keyframe_insert(path, index=i, frame=bpy.context.scene.frame_start)
            fc = {(c.data_path, c.array_index): c for c in fcurves_of(cam)}[(path, i)]
        out.append(fc)
    return out


def shake(cam, f0, f1, amp_loc=0.0, amp_rot_deg=0.0, freq=6.0, seed=0):
    """Add camera shake (fcurve Noise modifiers) active between frames f0..f1, with 3-frame
    blend in/out. amp_loc in metres, amp_rot_deg in degrees (peak-ish), freq in Hz.
    Can be called several times (effects add)."""
    if cam is None or cam.type != 'CAMERA':
        die("shake: first argument must be a camera object")
    if f1 <= f0:
        die(f"shake: f1 ({f1}) must be > f0 ({f0})")
    fps = bpy.context.scene.render.fps
    scale = max(0.5, fps / max(float(freq), 1e-3))
    rnd = random.Random(seed)
    blend = min(3.0, (f1 - f0) / 3.0)

    def add(fc, strength):
        m = fc.modifiers.new('NOISE')
        m.blend_type = 'ADD'
        m.scale = scale
        m.strength = strength * 2.0
        m.phase = rnd.uniform(0, 1000)
        m.offset = rnd.uniform(-1000, 1000)
        try:
            m.depth = 1
        except Exception:
            pass
        m.use_restricted_range = True
        m.frame_start, m.frame_end = float(f0), float(f1)
        m.blend_in = m.blend_out = blend
    if cam.rotation_mode != 'QUATERNION':
        cam.rotation_mode = 'QUATERNION'
    if amp_loc:
        for fc in _ensure_fcurves(cam, "location", 3):
            add(fc, float(amp_loc))
    if amp_rot_deg:
        fcs = _ensure_fcurves(cam, "rotation_quaternion", 4)
        for fc in fcs[1:]:        # x,y,z components; small-angle: dq ~ angle/2
            add(fc, math.radians(float(amp_rot_deg)) / 2.0)
    return cam


def load_keys(json_path):
    """Read keys from a JSON file: either a list of key dicts or {"keys": [...]}."""
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        data = data.get("keys")
    if not isinstance(data, list):
        die(f"load_keys: {json_path} must contain a list of keys or {{'keys': [...]}}")
    return data
