import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
from mathutils import Vector
cam=bpy.context.scene.camera
for f in (829,930):
    bpy.context.scene.frame_set(f)
    bpy.context.view_layer.update()
    print('frame',f)
    for n in ['pier_a','pier_b','pier_d','deck']:
        o=bpy.data.objects[n]
        bb=[o.matrix_world @ Vector(c) for c in o.bound_box]
        zs=[v.z for v in bb]
        ctr=(sum(v.x for v in bb)/8, sum(v.y for v in bb)/8, max(zs))
        u,v,d=sr.proj.project(cam,f,ctr)
        print('  %-8s topz %.0f proj %.0f,%.0f depth %.0f'%(n,max(zs),u,v,d))
