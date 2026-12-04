import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
sc=bpy.context.scene
cam=sc.camera
d=cam.data
print('use_dof',d.dof.use_dof,'focus',d.dof.focus_distance,'fstop',d.dof.aperture_fstop)
sc.frame_set(870)
print('at 870 focus',d.dof.focus_distance,'fstop',d.dof.aperture_fstop)
print('motion blur',sc.render.use_motion_blur,'shutter',sc.render.motion_blur_shutter)
print('objects',len(sc.objects))
for n in ['deck','sea','pier_a','near_cable_1','guide_cable_A']:
    o=bpy.data.objects.get(n)
    print(n, o is not None and tuple(round(v,1) for v in o.matrix_world.translation), o.hide_render if o else None)
