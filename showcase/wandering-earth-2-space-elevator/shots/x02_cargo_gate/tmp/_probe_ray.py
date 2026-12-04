import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
from mathutils import Vector
import sr
sc = bpy.context.scene
sc.frame_set(94)
cam = sc.camera
deps = bpy.context.evaluated_depsgraph_get()
for px, py in ((1150, 150), (1200, 160), (1100, 150), (1050, 150), (300, 250), (700, 470), (627, 360)):
    p = sr.proj.unproject(cam, 94, (px, py), 200.0)
    origin = cam.matrix_world.translation
    d = (p - origin).normalized()
    hit, loc, nor, idx, obj, mx = sc.ray_cast(deps, origin, d)
    print("[ray]", px, py, "->", obj.name if hit else None, "dist", round((loc - origin).length, 1) if hit else None,
          "mat", obj.data.materials[0].name if hit and obj.data.materials else None)
