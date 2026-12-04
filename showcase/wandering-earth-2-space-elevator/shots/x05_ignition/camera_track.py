"""Apply the 28 mm rotation-only camera measured from x05's rigid hardware."""
import json
from pathlib import Path


def apply(cam):
    import bpy
    from mathutils import Matrix
    from sr.util import fcurves_of

    track = json.loads(Path(__file__).with_name("camera_track.json").read_text())
    scene = bpy.context.scene
    scene.frame_set(track["first"])
    base = cam.rotation_quaternion.copy()
    # OpenCV uses right/down/forward, Blender camera uses right/up/back.
    cv_to_blender = Matrix.Diagonal((1.0, -1.0, -1.0))
    for offset, rotation in enumerate(track["view_rotations"]):
        relative = cv_to_blender @ Matrix(rotation).transposed() @ cv_to_blender
        cam.rotation_quaternion = base @ relative.to_quaternion()
        cam.keyframe_insert("rotation_quaternion", frame=track["first"] + offset)
    for curve in fcurves_of(cam):
        if curve.data_path == "rotation_quaternion":
            for key in curve.keyframe_points:
                key.interpolation = 'LINEAR'
    scene.frame_set(track["first"])
    return cam
