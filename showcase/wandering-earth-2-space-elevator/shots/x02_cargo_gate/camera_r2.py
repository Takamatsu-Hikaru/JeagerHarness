"""Place the original SfM scaffold and its 69-key camera in the metric car frame."""
import json
from pathlib import Path

import bpy
from mathutils import Vector
import sr
from tools.sfm_scaffold import load

SHOT = Path(__file__).resolve().parent


def build_camera():
    camera_data = json.loads((SHOT / 'cam_dense.json').read_text())
    camera, _ = load(SHOT.name, model=0, scale=camera_data['scale'],
                     loc=camera_data['loc'], rot_deg=camera_data['rot'])
    # sr.proj.unproject expects metre depths. Bake the similarity into the keys
    # and keep the very same transformed scaffold cloud in the shot.
    camera.parent = None
    camera.scale = (1, 1, 1)
    camera.data.clip_start = 0.05
    sr.cam.set_keys(camera, camera_data['keys'])
    return camera


def bind_dock(dock):
    """Register measured endpoints and move each complete glazed bridge as a rigid part."""
    data = json.loads((SHOT / 'triangulated.json').read_text())
    scene = bpy.context.scene
    frame = scene.frame_current
    scene.frame_set(94)
    bridge_objects = {}
    for name in data['motion']:
        obj = next((o for o in dock.children_recursive
                    if o.name.split('.')[0] == name + '_motion'), None)
        if obj is None:
            raise ValueError(f'Dock asset is missing {name}_motion')
        bridge_objects[name] = obj
    for name, p in data['anchors'].items():
        sr.proj.anchor(name, p, parent=bridge_objects.get(name.split('.')[0], dock))
    for name, keys in data['motion'].items():
        obj = bridge_objects[name]
        origin = obj.location.copy()
        for f, delta in keys.items():
            obj.location = origin + Vector(delta)
            obj.keyframe_insert('location', frame=int(f))
        for fc in sr.util.fcurves_of(obj):
            for k in fc.keyframe_points:
                k.interpolation = 'LINEAR'
    scene.frame_set(frame)
