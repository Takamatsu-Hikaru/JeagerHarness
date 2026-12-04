import bpy
from mathutils import Vector
sc = bpy.context.scene
sc.frame_set(2690)
cam = sc.camera
print("cam loc", tuple(round(v,2) for v in cam.matrix_world.translation))
print("cam fwd", tuple(round(v,3) for v in (cam.matrix_world.to_quaternion() @ Vector((0,0,-1)))))
print("cam lens", cam.data.lens, "sensor", cam.data.sensor_width)
dg = bpy.context.evaluated_depsgraph_get()
for target in ((0,-270,32),(0,-270,10),(-17,-253,3)):
    d = (Vector(target) - cam.matrix_world.translation)
    hit, loc, norm, idx, obj, mw = sc.ray_cast(dg, cam.matrix_world.translation, d.normalized(), distance=2000)
    print("ray to", target, "hit", hit, obj.name if hit else None, "at", tuple(round(v,1) for v in loc) if hit else None, "dist", round((loc-cam.matrix_world.translation).length,1) if hit else None)
