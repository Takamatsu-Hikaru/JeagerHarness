import sys, json
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
from mathutils import Vector
HERE=r"D:\Craft\projects\shot-replica\shots\l4_car01"
sc=sr.scene.reset("l4_car01")
root2=sr.asset.load("car", name="car02", loc=(75.0,-480.0,56.0), rot=(0,0,96.0))
cam=sr.cam.make("cam",lens=52.45)
keys=sr.cam.load_keys(HERE+r"\cameras.json"); sr.cam.set_keys(cam,keys)
bpy.context.view_layer.update()
# sample a few car02 objects world bbox
import math
for name in ["roof_pad.001","pod_A.001","hull_upper.001"]:
    ob=bpy.data.objects.get(name)
    if ob:
        w=ob.matrix_world.translation
        print(name,"world",[round(v,1) for v in w],"proj2195", [round(v,1) for v in sr.proj.project(cam,2195,w)] if sr.proj.project(cam,2195,w)[2]>0 else "behind")
# bbox of whole car02 collection
mn=[1e9]*3; mx=[-1e9]*3
for ob in bpy.data.collections["car02"].all_objects:
    if ob.type!='MESH': continue
    for c in ob.bound_box:
        w=ob.matrix_world@Vector(c)
        for i in range(3): mn[i]=min(mn[i],w[i]); mx[i]=max(mx[i],w[i])
print("car02 bbox", [round(v,1) for v in mn],[round(v,1) for v in mx])
for f in (2192,2195,2198):
    print("frame",f,"cam loc", [round(v,1) for v in (cam.matrix_world.translation)])
    sc.frame_set(f)
    bpy.context.view_layer.update()
    print("  cam", [round(v,1) for v in (cam.matrix_world.translation)])
    for p in [(75,-480,77),(75,-437,77),(75,-523,77)]:
        pr=sr.proj.project(cam,f,p); print("   ",p,[round(v,1) for v in pr])
