import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
from mathutils import Vector
for name in ["left_machine_face", "left_wall", "pod_plate", "pod_plate_inner"]:
    ob = bpy.data.objects.get(name)
    if ob is None:
        print("[n] missing", name); continue
    me = ob.data
    p = me.polygons[0]
    n = (ob.matrix_world.to_3x3() @ p.normal).normalized()
    c = ob.matrix_world @ p.center
    view = (Vector((0, 0, 0)) - c)
    print(f"[n] {name:20s} normal {tuple(round(x,2) for x in n)} tow_cam {view.normalized().dot(n):.2f} verts {len(me.vertices)}")
