import bpy, sys
from bpy_extras.object_utils import world_to_camera_view
sys.path.insert(0,r"D:\Craft\projects\shot-replica")
sc=bpy.context.scene
sc.frame_set(int(sc.frame_start))
cam=sc.camera
objs=[o for o in bpy.data.objects if o.name.startswith("screen_0")]
print("visible screens:", [(o.name,o.hide_render) for o in objs if not o.hide_render])
o=[o for o in objs if not o.hide_render][0]
mw=o.matrix_world
for name,p in [("TL",(-0.28,0.186,0)),("TR",(0.28,0.186,0)),("BR",(0.28,-0.186,0)),("BL",(-0.28,-0.186,0))]:
    from mathutils import Vector
    v=world_to_camera_view(sc,cam,mw @ Vector(p))
    print(name, round(v.x*1280,1), round((1-v.y)*564,1))
print("cam",cam.location, cam.data.lens)
