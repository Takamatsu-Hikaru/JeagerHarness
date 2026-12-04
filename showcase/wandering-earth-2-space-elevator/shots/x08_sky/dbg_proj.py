import sys, math
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
sc=bpy.context.scene
cam=sc.camera
ob=bpy.data.objects.get("car_main")
print("cam lens",cam.data.lens,"sensor",cam.data.sensor_width,cam.data.sensor_fit)
for f in (1069,1100,1130,1146):
    sc.frame_set(f)
    bpy.context.view_layer.update()
    p=ob.matrix_world.translation
    print(f, "car loc", tuple(round(v,2) for v in p), "proj", [round(v,1) for v in sr.proj.project(cam,f,p)])
    print("   expect", )
