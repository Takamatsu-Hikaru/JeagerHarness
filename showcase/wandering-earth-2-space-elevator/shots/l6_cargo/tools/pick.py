"""Blender: print the object hit through given pixels. args: frame:x:y ..."""
import sys, bpy
from mathutils import Vector
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
argv = sys.argv[sys.argv.index("--") + 1:]
sc = bpy.context.scene
cam = sc.camera
dg = bpy.context.evaluated_depsgraph_get()
for a in argv:
    f, x, y = (int(v) for v in a.split(":"))
    sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    o = cam.matrix_world.translation
    p = sr.proj.unproject(cam, f, (x, y), 10.0)
    d = (Vector(p) - o).normalized()
    hit, loc, n, i, ob, M = sc.ray_cast(dg, o, d)
    print("PICK", f, x, y, hit, ob.name if ob else None, tuple(round(v, 1) for v in loc), "dist", round((loc - o).length, 1) if hit else None)
