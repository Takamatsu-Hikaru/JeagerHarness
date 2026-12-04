import sys, math
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
from bpy_extras.object_utils import world_to_camera_view
sc=bpy.context.scene
for f in (1093,1111,1146):
    sc.frame_set(f); cam=sc.camera
    print('frame',f)
    for o in sc.objects:
        if o.name.startswith('cable') and (o.name.startswith('cable_left') or o.name in ('cable_00','cable_01','cable_02','cable_03')):
            co=world_to_camera_view(sc,cam,o.matrix_world.translation)
            print(' ',o.name, tuple(round(v,1) for v in o.matrix_world.translation), 'ndc', round(co.x,2), round(co.y,2), round(co.z,0))
