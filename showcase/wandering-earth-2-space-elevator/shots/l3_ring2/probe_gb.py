import sys, math
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
from mathutils import Vector
sc=bpy.context.scene
for f in (2042,2050,2075,2090,2105):
    sc.frame_set(f); bpy.context.view_layer.update()
    cam=sc.camera
    cen=sr.proj.project(cam,f,(0,0,812))
    # extremes of gb segments
    pts=[]
    for o in sc.objects:
        if o.name.startswith("gb_seg") and not o.name.startswith("gb_seg_hi"):
            p=sr.proj.project(cam,f,o.matrix_world.translation)
            if p[2]>0: pts.append(p)
    if pts:
        xs=[p[0] for p in pts]; ys=[p[1] for p in pts]
        print(f,"center",tuple(round(v) for v in cen[:2]),"seg bbox x",round(min(xs)),round(max(xs)),"y",round(min(ys)),round(max(ys)),"n",len(pts))
    print("   cam",tuple(round(v,1) for v in cam.matrix_world.translation))
