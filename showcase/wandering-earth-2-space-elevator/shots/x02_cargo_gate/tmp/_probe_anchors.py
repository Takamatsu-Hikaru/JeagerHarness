import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
for o in sorted(bpy.data.objects, key=lambda o: o.name):
    if o.name.startswith("anchor:car."):
        print("[anch]", o.name[len("anchor:car."):], tuple(round(v, 3) for v in o.location))
