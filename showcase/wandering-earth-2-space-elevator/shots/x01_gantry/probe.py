import bpy, sys
from mathutils import Vector
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
sc = bpy.context.scene
sc.frame_set(0)
cam = sc.camera
dg = bpy.context.evaluated_depsgraph_get()
o0 = cam.matrix_world.translation
pts = [(165,400),(165,450),(150,400),(180,350),(140,450),(120,380),(200,420),(165,330),(165,500)]
for (px, py) in pts:
    p = sr.proj.unproject(cam, 0, (px, py), 30.0)
    d = (p - o0).normalized()
    o = o0.copy()
    hits = []
    for _ in range(4):
        hit, loc, nor, idx, obj, mat = sc.ray_cast(dg, o, d)
        if not hit:
            break
        hits.append(f"{obj.name}@{round((loc-o0).length,1)}")
        o = loc + d * 0.05
    print((px, py), " -> ", ", ".join(hits))
