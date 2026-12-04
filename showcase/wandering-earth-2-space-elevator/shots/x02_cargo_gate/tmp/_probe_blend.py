"""Inspect build/assets/car.blend directly: collections, duplicate objects, anchor locations."""
import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
from mathutils import Vector

print("[probe2] scenes:", [s.name for s in bpy.data.scenes])
print("[probe2] collections:", [(c.name, len(c.objects)) for c in bpy.data.collections])
print("[probe2] objects:", len(bpy.data.objects))
for o in bpy.data.objects:
    if o.name.startswith("anchor:car.gate") or o.name.startswith("anchor:car.window_1") or o.name in ("cargo_plates_py", "plate_markings_py", "number_strips_py"):
        print("[probe2]", o.name, "type", o.type, "loc", tuple(round(v, 2) for v in o.location),
              "mw", tuple(round(v, 2) for v in o.matrix_world.translation), "parent", o.parent.name if o.parent else None,
              "users_coll", [c.name for c in o.users_collection])
