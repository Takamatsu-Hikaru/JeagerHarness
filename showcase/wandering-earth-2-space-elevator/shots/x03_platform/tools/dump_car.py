import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
root = sr.asset.load("car")
bpy.context.view_layer.update()
objs = [o for o in bpy.data.objects if o.type == 'MESH']
mn = Vector((1e9,)*3); mx = Vector((-1e9,)*3)
for o in objs:
    for c in o.bound_box:
        w = o.matrix_world @ Vector(c)
        for i in range(3):
            mn[i] = min(mn[i], w[i]); mx[i] = max(mx[i], w[i])
print("BBOX", tuple(round(v,2) for v in mn), tuple(round(v,2) for v in mx))
print("COUNT", len(objs), "root_loc", tuple(root.location))
for o in bpy.data.objects:
    if o.name.startswith("guide_") or o.name.startswith("anchor:") or o.name.startswith("nozzle_"):
        print("OBJ", o.name, tuple(round(v,2) for v in (o.matrix_world.translation)))
