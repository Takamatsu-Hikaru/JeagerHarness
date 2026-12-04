import sys, numpy as np
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
from mathutils import Vector
sc = sr.scene.reset("l4_car01")
root = sr.asset.load("car")
bpy.context.view_layer.update()
pts=[]
for ob in bpy.data.objects:
    if ob.type!='MESH' or ob.name.endswith('.00'):
        pass
# collect linked objects only
import bpy
deps = bpy.context.evaluated_depsgraph_get()
for ob in bpy.context.scene.objects:
    if ob.type!='MESH': continue
    me=ob.evaluated_get(deps).to_mesh()
    mw=ob.matrix_world
    for p in me.vertices:
        pts.append(tuple(mw @ p.co))
    ob.evaluated_get(deps).to_mesh_clear()
P=np.array(pts)
np.save(r"D:\Craft\projects\shot-replica\shots\l4_car01\align\car_verts.npy", P)
print("verts", P.shape, P.min(0).round(2), P.max(0).round(2))
