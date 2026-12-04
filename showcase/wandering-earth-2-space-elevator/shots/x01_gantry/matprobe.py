import bpy, sys
from mathutils import Vector
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
sc = bpy.context.scene
sc.frame_set(0)
cam = sc.camera
dg = bpy.context.evaluated_depsgraph_get()
o0 = cam.matrix_world.translation
for (px, py) in ((900, 175), (1100, 175), (900, 200), (900, 145), (900, 230), (750, 180)):
    p = sr.proj.unproject(cam, 0, (px, py), 85.0)
    d = (p - o0).normalized()
    hit, loc, nor, idx, obj, mw = sc.ray_cast(dg, o0, d)
    if hit:
        m = None
        if obj.type == 'MESH' and idx < len(obj.data.polygons):
            mi = obj.data.polygons[idx].material_index
            if mi < len(obj.data.materials):
                m = obj.data.materials[mi]
        print((px, py), obj.name, "mat", m.name if m else None,
              "dist", round((loc - o0).length, 1))
    else:
        print((px, py), "no hit")
