"""Probe the built scene: counts, gate positions, projections, visibility."""
import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
from mathutils import Vector

sc = bpy.context.scene
objs = list(sc.objects)
print("objects", len(objs))
for key in ("gb_seg", "gb_clamp", "ga_out_lo", "cable_", "flash_card", "trail_", "flame_"):
    n = [o for o in objs if o.name.startswith(key)]
    print(key, len(n), (n[0].name, n[0].location[:]) if n else "")
cam = sc.camera
sc.frame_set(2050)
bpy.context.view_layer.update()
for name in ("gateB.center", "gateA.center"):
    e = bpy.data.objects.get("anchor:" + name)
    if e:
        print(name, "world", tuple(round(v, 1) for v in e.matrix_world.translation),
              "proj", tuple(round(v) for v in sr.proj.project(cam, 2050, e.matrix_world.translation)))
gbs = [o for o in objs if o.name.startswith("gb_seg")]
if gbs:
    for o in gbs[:3]:
        p = o.matrix_world.translation
        print(o.name, "loc", tuple(round(v, 1) for v in p),
              "proj", tuple(round(v) for v in sr.proj.project(cam, 2050, p)))
print("cam loc", tuple(round(v, 1) for v in cam.matrix_world.translation))
d = sr.proj.project(cam, 2050, (0, 0, 700))
print("projected B center pixel", d)
