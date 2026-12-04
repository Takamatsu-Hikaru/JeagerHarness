import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
cam=bpy.context.scene.camera
for n,P in {'glz_c':(-17.8,0,11.1),'glz_a':(-13,0,11.1),'glz_b':(-23,0,11.1),
            'deck_c':(-17.8,-9,11.1),'pad_c':(0,0,13.95),'shoulder':(-24,0,14.0)}.items():
    print(n, tuple(round(v,0) for v in sr.proj.project(cam,870,P)[:2]))
