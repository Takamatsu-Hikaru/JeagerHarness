import sys, math
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
from mathutils import Vector
sc=bpy.context.scene; cam=sc.camera
for f in (1069,1085,1100,1117,1130,1146):
    sc.frame_set(f); bpy.context.view_layer.update()
    mw=cam.matrix_world
    fwd=mw.to_3x3() @ Vector((0,0,-1))
    pitch=math.degrees(math.asin(max(-1,min(1,fwd.z))))
    print(f,"pitch",round(pitch,2),"fwd",tuple(round(v,3) for v in fwd),"loc",tuple(round(v,1) for v in mw.translation))
print("key count", len(cam.animation_data.action.fcurves))
for fc in cam.animation_data.action.fcurves[:6]:
    print(fc.data_path, fc.array_index, len(fc.keyframe_points), [ (round(k.co[0],0),round(k.co[1],3)) for k in list(fc.keyframe_points)[:4]])
