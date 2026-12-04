import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
sc=bpy.context.scene; cam=sc.camera
for f in (2774,2790,2804):
    sc.frame_set(f); bpy.context.view_layer.update()
    mw=cam.matrix_world
    print(f,'loc',[round(v,1) for v in mw.translation],'rot',[round(v,1) for v in cam.matrix_world.to_euler()])
    for p in [(0,52,40),(-34,52,40),(37.8,-177.5,203.5),(17,3,0),(17,3,50),(0,40,0)]:
        print('  ',p,'->',[round(v,1) for v in sr.proj.project(cam,f,p)])
