import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
from mathutils import Vector
sc = sr.scene.reset("l4_car01")
root = sr.asset.load("car")
bpy.context.view_layer.update()
print("N objects", len(bpy.data.objects))
for ob in bpy.data.objects:
    if ob.type != 'MESH': continue
    bb = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    mn = [min(v[i] for v in bb) for i in range(3)]; mx=[max(v[i] for v in bb) for i in range(3)]
    dim = [round(mx[i]-mn[i],2) for i in range(3)]
    print("MESH", ob.name, dim, [round((mn[i]+mx[i])/2,2) for i in range(3)])
