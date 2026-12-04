import bpy, os
sc=bpy.context.scene; sc.frame_set(0)
out=r"D:\Craft\projects\shot-replica\shots\x01_gantry\out\test"
os.makedirs(out, exist_ok=True)
steam=[o for o in sc.objects if o.name.startswith('steam_')]
for o in steam: o.hide_render=True
bpy.data.objects['steam_base'].hide_render=False
bpy.data.objects['fog_mid'].hide_render=True
sc.render.filepath=os.path.join(out,"M1_base_only.png"); bpy.ops.render.render(write_still=True)
bpy.data.objects['fog_mid'].hide_render=False
sc.render.filepath=os.path.join(out,"M2_base_fog.png"); bpy.ops.render.render(write_still=True)
# show all steam, no fog
for o in steam: o.hide_render=False
bpy.data.objects['fog_mid'].hide_render=True
sc.render.filepath=os.path.join(out,"M3_all_nofog.png"); bpy.ops.render.render(write_still=True)
print('done', len(steam))
