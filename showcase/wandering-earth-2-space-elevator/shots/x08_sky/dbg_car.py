import sys, math
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
sc=bpy.context.scene; cam=sc.camera
ob=bpy.data.objects.get("car_main")
print("cam lens",cam.data.lens,"sensor",cam.data.sensor_width,"fit",cam.data.sensor_fit)
for f in (1069,1100,1146):
    sc.frame_set(f); bpy.context.view_layer.update()
    xs=[];ys=[]
    from mathutils import Vector
    for o in [ob]+list(ob.children_recursive):
        if o.type in {'MESH'}:
            for c in o.bound_box:
                p=o.matrix_world @ Vector(c)
                px,py,d=sr.proj.project(cam,f,p)
                if d>0: xs.append(px); ys.append(py)
    print(f,"bbox px x",round(min(xs),1),round(max(xs),1),"y",round(min(ys),1),round(max(ys),1),"width",round(max(xs)-min(xs),1))
