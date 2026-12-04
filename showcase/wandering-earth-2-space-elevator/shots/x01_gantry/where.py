import bpy, sys
from mathutils import Vector
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
sc = bpy.context.scene
sc.frame_set(0)
cam = sc.camera
names = ["gate_sign0", "gate_sign1", "gate_post00", "gate_beam0", "office_white",
         "office_band", "locker_rib", "container_white", "back_row0", "back_row2",
         "br_glass", "br_top_chord", "br_mull0", "far_wall", "deckrail_top",
         "screen_glass0", "crew1", "crew4", "boom_tanplate", "arm_elbow", "e_mid"]
for n in names:
    o = bpy.data.objects.get(n)
    if not o:
        continue
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
    pr = [sr.proj.project(cam, 0, p) for p in pts]
    xs = [p[0] for p in pr]; ys = [p[1] for p in pr]
    print(f"{n:16s} x {min(xs):6.0f}..{max(xs):6.0f}  y {min(ys):6.0f}..{max(ys):6.0f}  z {o.location.z:5.2f} d {o.location.y:6.1f}")
