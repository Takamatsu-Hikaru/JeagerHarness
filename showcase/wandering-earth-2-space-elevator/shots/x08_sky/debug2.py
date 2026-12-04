import sys, os, math
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
sc = bpy.context.scene
for f in (1069, 1110, 1146):
    sc.frame_set(f)
    cam = sc.camera
    d = cam.matrix_world.to_quaternion() @ Vector((0,0,-1))
    print("frame", f, "camdir", tuple(round(v,3) for v in d), "pitch", round(math.degrees(math.asin(d.z)),1), "yaw", round(math.degrees(math.atan2(d.x,d.y)),1))
    for name in ("car_main","car_b","car_c"):
        o = bpy.data.objects.get(name)
        if o:
            print("  ", name, tuple(round(v,1) for v in o.matrix_world.translation), "ndc", tuple(round(v,3) for v in world_to_camera_view(sc,cam,o.matrix_world.translation)))
