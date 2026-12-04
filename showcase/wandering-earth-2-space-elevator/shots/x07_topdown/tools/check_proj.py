import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
cam = bpy.context.scene.camera
print('cam', cam.name, tuple(round(v,2) for v in cam.location), tuple(round(v,2) for v in cam.rotation_euler), cam.data.lens)
for n,P in {
 'pad_pxpy':(11.4,12.8,13.95),'pad_pxny':(11.4,-12.8,13.95),
 'pad_nxny':(-11.4,-12.8,13.95),'pad_nxpy':(-11.4,12.8,13.95),
 'pad_c':(0,0,13.95),'fanC':(-40,-13.6,13.5),'podA':(32,11,11.55)}.items():
    print(n, tuple(round(v,0) for v in sr.proj.project(cam, 870, P)))
