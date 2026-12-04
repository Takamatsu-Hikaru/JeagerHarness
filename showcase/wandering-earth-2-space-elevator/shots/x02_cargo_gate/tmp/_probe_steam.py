import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
from mathutils import Vector
import sr
sc = bpy.context.scene
sc.frame_set(94)
cam = sc.camera
print("[s] eevee vol start/end", sc.eevee.volumetric_start, sc.eevee.volumetric_end)
for o in bpy.data.objects:
    if o.name.startswith("steam"):
        bb=[o.matrix_world @ Vector(c) for c in o.bound_box]
        p=sr.proj.project(cam,94,o.matrix_world.translation)
        print("[s]",o.name,"loc",tuple(round(v,1) for v in o.matrix_world.translation),"px",tuple(round(v) for v in p[:2]),"depth",round(p[2],1),
              "dim",tuple(round(v,1) for v in o.dimensions),"mats",[s.material.name for s in o.material_slots if s.material],
              "hide",o.hide_render)
