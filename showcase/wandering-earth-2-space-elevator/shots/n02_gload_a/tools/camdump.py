import bpy
sc = bpy.context.scene
cam = sc.camera
for f in (931, 932, 933, 951, 972):
    sc.frame_set(f)
    print(f, "loc", tuple(round(v, 4) for v in cam.location),
          "rot", tuple(round(v, 4) for v in cam.rotation_quaternion),
          "lens", cam.data.lens)
