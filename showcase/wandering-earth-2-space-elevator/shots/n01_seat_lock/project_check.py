import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
sc=bpy.context.scene
sc.frame_set(254)
cam=sc.camera
names=["R_body","R_emblem","R_led","R_btn_disc","R_foot","L_body","L_emblem","L_led","L_btn_disc","L_foot"]
for n in names:
    o=bpy.data.objects.get(n)
    if not o: print("MISSING",n); continue
    mw=o.matrix_world
    # project origin and bbox corners
    pts=[mw.translation]
    for c in o.bound_box: pts.append(mw @ Vector(c))
    uv=[world_to_camera_view(sc,cam,p) for p in pts]
    xs=[u.x for u in uv]; ys=[1-u.y for u in uv]
    print(f"{n:14s} c=({(sum(xs)/len(xs)):.3f},{(sum(ys)/len(ys)):.3f}) bbox=({min(xs):.3f},{min(ys):.3f})-({max(xs):.3f},{max(ys):.3f})")
# camera info
print("cam loc",tuple(round(v,4) for v in cam.matrix_world.translation), "fstop",cam.data.dof.aperture_fstop,"focus",cam.data.dof.focus_distance)
for n in ["key","kicker","rim","bg_warm_light","bg_teal_light"]:
    o=bpy.data.objects.get(n)
    if o: print(n,o.type, tuple(round(v,3) for v in o.matrix_world.translation), getattr(o.data,"energy",None))
