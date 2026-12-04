import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
sc=bpy.context.scene
for f in (2042,2050,2060,2075):
    sc.frame_set(f); bpy.context.view_layer.update()
    cam=sc.camera
    for nm in ("car","car_keel","car_keel2"):
        o=bpy.data.objects.get(nm)
        if o:
            p=sr.proj.project(cam,f,o.matrix_world.translation)
            print(f,nm,tuple(round(v) for v in p), "world",tuple(round(v,1) for v in o.matrix_world.translation))
    print()
