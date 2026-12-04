import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
cam=bpy.context.scene.camera
for f in (829,930):
    print('frame',f)
    for n in ['pier_a','pier_b','pier_c','pier_d','pier_e','deck','deck_road_0','launch_smoke_l1']:
        o=bpy.data.objects.get(n)
        if not o: print(n,'missing'); continue
        bb=[o.matrix_world @ __import__('mathutils').Vector(c) for c in o.bound_box]
        zs=[v.z for v in bb]
        ctr=(sum(v.x for v in bb)/8, sum(v.y for v in bb)/8, max(zs))
        u,v,d=sr.proj.project(cam,f,ctr)
        print('  %-14s top z %.0f proj %.0f,%.0f depth %.0f'%(n,max(zs),u,v,d))
