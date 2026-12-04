import bpy, sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
from mathutils import Vector
sc = bpy.context.scene; sc.frame_set(0); cam = sc.camera
dg = bpy.context.evaluated_depsgraph_get()
o0 = cam.matrix_world.translation
for (px,py) in ((500,60),(450,60),(586,40),(600,100),(500,120),(800,60),(1200,60),(1200,170),(900,180)):
    p = sr.proj.unproject(cam, 0, (px,py), 50.0)
    d = (p-o0).normalized(); o=o0.copy(); names=[]
    for _ in range(8):
        hit,loc,nor,idx,obj,mat = sc.ray_cast(dg,o,d)
        if not hit: break
        if obj.name!='fog_mid': names.append(f'{obj.name}@{round((loc-o0).length,1)}')
        o = loc + d*0.05
    print((px,py), names[:5])
