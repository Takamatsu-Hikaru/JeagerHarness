import sys, math; sys.path.insert(0,r"D:\Craft\projects\shot-replica")
import bpy
from mathutils import Vector
sc=bpy.context.scene; cam=sc.camera
for f in (204,214,224,234,244,254):
    sc.frame_set(f)
    dg=bpy.context.evaluated_depsgraph_get()
    mw=cam.evaluated_get(dg).matrix_world
    fwd=(mw.to_3x3() @ Vector((0,0,-1)))
    print(f, "yaw %.2f pitch %.2f"%(math.degrees(math.atan2(fwd.x,fwd.y)), math.degrees(math.asin(fwd.z))), "loc", tuple(round(v,4) for v in mw.translation), flush=True)
