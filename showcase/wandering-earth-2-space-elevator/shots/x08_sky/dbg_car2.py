import sys, math
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
from mathutils import Vector
sc=bpy.context.scene; cam=sc.camera; ob=bpy.data.objects.get("car_main")
for f in (1069,1101,1130,1146):
    sc.frame_set(f); bpy.context.view_layer.update()
    print(f,"root",[round(v,2) for v in ob.matrix_world.translation],"proj",[round(v,1) for v in sr.proj.project(cam,f,ob.matrix_world.translation)])
    # belly object centre
    b=bpy.data.objects.get("car_main_belly")
    p=b.matrix_world.translation
    print("   belly",[round(v,2) for v in p],"proj",[round(v,1) for v in sr.proj.project(cam,f,p)])
