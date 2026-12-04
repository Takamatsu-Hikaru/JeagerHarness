import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
import sr
sc = bpy.context.scene
cam = sc.camera
print("[chk] frame", sc.frame_current)
for name in ["noz_core_far", "noz_glow_far", "noz_mouth_far", "noz_core_near", "noz_glow_near",
             "noz_mouth_near", "pod_rim_loop", "pod_plate", "left_wall_edge", "right_pivot"]:
    ob = bpy.data.objects.get(name)
    if ob is None:
        print("[chk] missing", name)
        continue
    p = sr.proj.project(cam, 587, ob.matrix_world.translation)
    print(f"[chk] {name:16s} {p[0]:7.1f} {p[1]:7.1f} d={p[2]:.2f}")
