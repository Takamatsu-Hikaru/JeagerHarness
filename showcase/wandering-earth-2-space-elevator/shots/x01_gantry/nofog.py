import bpy, os, sys
sc = bpy.context.scene; sc.frame_set(0)
sc.render.filepath = r"D:\Craft\projects\shot-replica\shots\x01_gantry\out\test\H_nofog.png"
bpy.data.objects['fog_mid'].hide_render = True
bpy.ops.render.render(write_still=True)
print('done')
