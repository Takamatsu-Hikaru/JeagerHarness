import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
e=bpy.context.scene.eevee
print('custom',e.use_volume_custom_range,'start',e.volumetric_start,'end',e.volumetric_end,'samples',e.volumetric_samples,'tile',e.volumetric_tile_size)
o=bpy.data.objects['launch_smoke_l1']
print('vol dims',tuple(o.dimensions),'max',tuple(o.matrix_world@__import__('mathutils').Vector(c) for c in o.bound_box)[0])
