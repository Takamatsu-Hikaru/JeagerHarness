import sys,bpy
sys.path.insert(0,r"D:\Craft\projects\shot-replica")
import sr
from mathutils import Vector
sc=bpy.context.scene
sc.frame_set(94)
cam=sc.camera
dg=bpy.context.evaluated_depsgraph_get()
for x,y in [(630,5),(630,28),(640,46),(640,62),(640,86),(315,20),(300,50),(300,70),(40,24),(1200,35),(1240,35),(205,180),(540,180),(635,184),(480,115),(625,250)]:
    q=sr.proj.unproject(cam,94,(x,y),1)
    d=(q-cam.matrix_world.translation).normalized()
    p=cam.matrix_world.translation.copy()
    for i in range(24):
        hit,loc,n,idx,obj,mat=sc.ray_cast(dg,p,d)
        if not hit: break
        if 'vapour' not in obj.name:
            print((x,y),obj.name,tuple(round(t,2) for t in loc),tuple(round(t,2) for t in n))
            break
        p=loc+.002*d
