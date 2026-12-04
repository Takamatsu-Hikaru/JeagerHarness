import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
import sr
import numpy as np
from mathutils import Vector

sc = bpy.context.scene
cam = sc.camera
print("[dbg] camera", cam.name, "parent", cam.parent.name if cam.parent else None)
rig = bpy.data.objects.get("l6_world")
print("[dbg] rig matrix")
for row in rig.matrix_world:
    print("   ", [round(v, 3) for v in row])
core = bpy.data.objects.get("mod_core")
print("[dbg] core loc", [round(v, 2) for v in core.location], "world", [round(v, 2) for v in core.matrix_world.translation])

fr = __import__("json").load(open(r"D:\Craft\projects\shot-replica\shots\l6_cargo\sfm\frame.json"))
C0 = Vector(fr["origin"]); AX = Vector(fr["x_axis"]); AY = Vector(fr["y_axis"]); AZ = Vector(fr["z_axis"])
cloud = bpy.data.objects.get("l6_cargo_sfm_0_landmarks")
for f in (2535, 2583):
    sc.frame_set(f)
    for name, p in (("local0", C0), ("roofmid_local", C0 + (-100 * AX) + (-5 * AY)),
                    ("nearend", C0 + 66 * AX + 0 * AY), ("farend", C0 + -262 * AX + 0 * AY)):
        x, y, d = sr.proj.project(cam, f, tuple(p))
        print(f"[dbg] {f} {name}: px {x:.0f},{y:.0f} depth {d:.0f}")
    # nearest cloud vertex to local0
    best = None
    P = cloud.matrix_world
    for v in cloud.data.vertices:
        w = P @ v.co
        dd = (w - C0).length
        if best is None or dd < best[0]:
            best = (dd, w)
    x, y, d = sr.proj.project(cam, f, tuple(best[1]))
    print(f"[dbg] {f} nearest cloud pt to origin dist {best[0]:.1f} at px {x:.0f},{y:.0f} depth {d:.0f}")
