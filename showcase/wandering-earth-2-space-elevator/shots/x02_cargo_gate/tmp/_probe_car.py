"""Probe the loaded car asset: bboxes of cargo objects, anchor empties, material names."""
import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
from mathutils import Vector
import sr

root = sr.asset.load("car")
bpy.context.view_layer.update()
print("[probe] root loc", tuple(root.location), "scale", tuple(root.scale))
names = sorted(o.name for o in bpy.data.objects)
print("[probe] objects:", len(names))
print("[probe] names containing cargo/gate/plate/number/strip/mark/window/band:", [n for n in names if any(k in n for k in ("cargo", "gate", "plate", "number", "strip", "mark", "window", "band"))])
for n in ("cargo_plates_py", "plate_markings_py", "number_strips_py", "gate_channels_py",
          "side_rails_py", "hull_core", "window_band_py", "sill_py", "belly_py"):
    o = bpy.data.objects.get(n)
    if o is None:
        print("[probe] MISSING", n)
        continue
    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
    mn = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb)))
    mx = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
    print("[probe]", n, "bbox", tuple(round(v, 2) for v in mn), tuple(round(v, 2) for v in mx))
for n in ("anchor:car.gate.emblem", "anchor:car.band.centre_port", "anchor:car.window_1.centre",
          "anchor:car.upper.UEG", "anchor:car.plate_sev.centre", "anchor:car.plate_ueg.centre",
          "anchor:car.door_left.port", "anchor:car.door_right.port", "anchor:car.upper.n02"):
    o = bpy.data.objects.get(n)
    print("[probe]", n, tuple(round(v, 2) for v in o.matrix_world.translation) if o else "MISSING")
print("[probe] mats:", sorted(m.name for m in bpy.data.materials))
