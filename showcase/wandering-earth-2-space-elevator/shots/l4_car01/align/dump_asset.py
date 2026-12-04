import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
sc = sr.scene.reset("l4_car01")
root = sr.asset.load("car")
bpy.context.view_layer.update()
print("ROOT", root.matrix_world)
for ob in bpy.data.objects:
    if ob.type == 'EMPTY':
        print("EMPTY", ob.name, tuple(round(v,3) for v in ob.matrix_world.translation))
print("---- mesh objects with 01/02/label/guide names or big")
for ob in bpy.data.objects:
    if ob.type != 'MESH': continue
    bb = [ob.matrix_world @ __import__('mathutils').Vector(c) for c in ob.bound_box]
    mn = [min(v[i] for v in bb) for i in range(3)]; mx=[max(v[i] for v in bb) for i in range(3)]
    dim = [mx[i]-mn[i] for i in range(3)]
    if 'label' in ob.name.lower() or 'text' in ob.name.lower() or '02' in ob.name or 'guide' in ob.name or 'sleeve' in ob.name:
        print("MESH", ob.name, "dim", [round(d,2) for d in dim], "c", [round((mn[i]+mx[i])/2,2) for i in range(3)], "mats", [m.name for m in ob.data.materials])
print("---- materials", [m.name for m in bpy.data.materials])
