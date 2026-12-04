import sys, math
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
from mathutils import Vector
sc=bpy.context.scene
sc.frame_set(2050); bpy.context.view_layer.update()
cam=sc.camera
print("cam", tuple(round(v,1) for v in cam.matrix_world.translation))
for nm in ("gb_seg00","gb_clamp0","gb_hub_lo00","gb_tower","ga_out_lo00","cable_10","guide_0"):
    o=bpy.data.objects.get(nm)
    if not o:
        print(nm,"missing"); continue
    w=o.matrix_world.translation
    p=sr.proj.project(cam,2050,w)
    d=(w-cam.matrix_world.translation)
    hit=sc.ray_cast(bpy.context.view_layer.depsgraph, cam.matrix_world.translation, d.normalized(), distance=d.length-0.01)
    print(nm, "proj", tuple(round(v) for v in p), "hid", o.hide_render, "first hit", hit[0], hit[4].name if hit[0] else None)
# sun
for o in sc.objects:
    if o.type=='LIGHT':
        q=o.matrix_world.to_quaternion(); dirv=q@Vector((0,0,-1))
        print("light",o.name,o.data.type,getattr(o.data,'energy',0),"dir",tuple(round(v,2) for v in dirv),"shadow",o.data.use_shadow)
# world
print("world", sc.world.name if sc.world else None, sc.view_settings.look, sc.view_settings.exposure)
