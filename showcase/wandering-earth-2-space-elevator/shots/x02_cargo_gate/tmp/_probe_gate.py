import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
from mathutils import Vector
import sr
sc = bpy.context.scene
sc.frame_set(94)
cam = sc.camera
for o in bpy.data.objects:
    if o.name.startswith("gate") and o.type in {'MESH', 'EMPTY'}:
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box] if o.type == 'MESH' else [o.matrix_world.translation]
        mn = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb)))
        mx = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
        mats = [s.material.name if s.material else None for s in o.material_slots]
        p = sr.proj.project(cam, 94, mn)
        q = sr.proj.project(cam, 94, mx)
        print("[gate]", o.name, "type", o.type, "z", round(mn.z, 2), round(mx.z, 2), "y", round(mn.y, 2), round(mx.y, 2),
              "px", tuple(round(v) for v in p[:2]), tuple(round(v) for v in q[:2]), "mats", mats)
o = bpy.data.objects.get("hull_core")
if o:
    mats = [s.material.name if s.material else None for s in o.material_slots]
    print("[gate] hull_core mats", mats)
    for m in o.data.materials:
        if m and m.use_nodes:
            bs = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
            if bs:
                src = bs.inputs["Base Color"]
                print("[gate]  mat", m.name, "linked", src.is_linked,
                      "default", tuple(round(v, 2) for v in src.default_value))
