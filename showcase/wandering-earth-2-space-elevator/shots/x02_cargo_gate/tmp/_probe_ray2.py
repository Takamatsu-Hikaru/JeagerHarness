import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
from mathutils import Vector
o = bpy.data.objects.get("right_cabin_glass")
print("[g] exists", o is not None)
if o:
    print("[g] hide_render", o.hide_render, "hide_viewport", o.hide_viewport, "visible_get", o.visible_get(),
          "verts", len(o.data.vertices), "polys", len(o.data.polygons), "loc", tuple(round(v,2) for v in o.location),
          "dim", tuple(round(v,2) for v in o.dimensions), "parent", o.parent)
    bb=[o.matrix_world @ Vector(c) for c in o.bound_box]
    print("[g] world bbox", tuple(round(min(v[i] for v in bb),2) for i in range(3)), tuple(round(max(v[i] for v in bb),2) for i in range(3)))
    sc=bpy.context.scene; sc.frame_set(94); deps=bpy.context.evaluated_depsgraph_get()
    cam=sc.camera; origin=cam.matrix_world.translation
    p=__import__("sr").proj.unproject(cam,94,(1150,150),200.0); d=(p-origin).normalized()
    hit,loc,nor,idx,obj,mx=sc.ray_cast(deps,origin,d)
    print("[g] first hit", obj.name if hit else None, round((loc-origin).length,2) if hit else None)
    hit2,loc2,nor2,idx2 = o.ray_cast(o.matrix_world.inverted() @ origin, (o.matrix_world.inverted().to_3x3() @ d))
    print("[g] own raycast", hit2, tuple(round(v,2) for v in loc2))
