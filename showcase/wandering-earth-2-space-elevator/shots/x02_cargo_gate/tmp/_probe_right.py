import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
from mathutils import Vector
import sr
sc = bpy.context.scene
sc.frame_set(94)
cam = sc.camera
for nm in ("right_cabin_glass", "right_cabin_body", "right_cabin_sill", "right_awning",
           "right_deck", "right_wall", "left_room", "left_gang_roof", "left_platform"):
    o = bpy.data.objects.get(nm)
    if not o:
        print("[r]", nm, "MISSING")
        continue
    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
    p = sr.proj.project(cam, 94, min(bb, key=lambda v: v.x * 0 + v.y))
    mn = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb)))
    mx = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
    p1 = sr.proj.project(cam, 94, mn)
    p2 = sr.proj.project(cam, 94, mx)
    print("[r]", nm, "world", tuple(round(v, 1) for v in mn), tuple(round(v, 1) for v in mx),
          "px", tuple(round(v) for v in p1[:2]), tuple(round(v) for v in p2[:2]),
          "mats", [s.material.name for s in o.material_slots if s.material])
