import sys, math
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
from mathutils import Vector
sc=bpy.context.scene; cam=sc.camera
for f in (2614,2650):
    sc.frame_set(f); bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    R=cam.matrix_world.to_3x3(); fpx=cam.data.lens/36*1280
    print('frame',f)
    for px,py in [(640,282),(900,150),(400,400),(1100,300),(640,80)]:
        d=(R@Vector(((px-640)/fpx,(282-py)/fpx,-1))).normalized()
        hit,loc,nrm,idx,obj,mw=sc.ray_cast(dg, cam.matrix_world.translation, d)
        print('  px',px,py,'->',obj.name if hit else None, round((loc-cam.matrix_world.translation).length,1) if hit else '')
