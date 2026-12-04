import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
from mathutils import Vector
sc=bpy.context.scene
for f in (2042,2050,2075):
    sc.frame_set(f); bpy.context.view_layer.update()
    cam=sc.camera
    for o in sc.objects:
        if o.name.startswith("wake_"):
            mw=o.matrix_world
            zax=(mw.to_3x3()@Vector((0,0,1))).normalized()
            yax=(mw.to_3x3()@Vector((0,1,0))).normalized()
            camz=(cam.matrix_world.to_3x3()@Vector((0,0,1))).normalized()
            print(f,o.name,"loc",tuple(round(v) for v in mw.translation),"z",tuple(round(v,2) for v in zax),"dot camz",round(zax.dot(camz),2),"hide",o.hide_render)
            break
