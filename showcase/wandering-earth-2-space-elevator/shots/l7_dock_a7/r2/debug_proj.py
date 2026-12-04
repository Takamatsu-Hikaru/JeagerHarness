import sys, math
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
from mathutils import Vector
import sr

cam = bpy.context.scene.camera
for f in (2614, 2690, 2740, 2760):
    bpy.context.scene.frame_set(f)
    bpy.context.view_layer.update()
    mw = cam.matrix_world
    print(f, "cam world loc", [round(v, 2) for v in mw.translation],
          "lens", round(cam.data.lens, 2),
          "fwd", [round(v, 2) for v in (-mw.to_3x3().col[2])])
    for p in [(17, 3, 0), (17, 3, 20), (17, 3, 50), (-2.5, -11, 20), (-7.3, -14.7, 22)]:
        px, py, d = sr.proj.project(cam, f, p)
        print("   ", p, "->", round(px, 0), round(py, 0), round(d, 1))
