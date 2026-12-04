import bpy
sc=bpy.context.scene; cam=sc.camera
for f in range(sc.frame_start, min(sc.frame_start+20, sc.frame_end+1)):
    sc.frame_set(f)
    print(f, "loc", tuple(round(v,5) for v in cam.location), "q", tuple(round(v,5) for v in cam.rotation_quaternion))
