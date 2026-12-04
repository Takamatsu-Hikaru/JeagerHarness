import bpy, os
sc=bpy.context.scene; sc.frame_set(0)
out=r"D:\Craft\projects\shot-replica\shots\x01_gantry\out\test"; os.makedirs(out, exist_ok=True)
def render(n):
    sc.render.filepath=os.path.join(out,n+".png"); bpy.ops.render.render(write_still=True); print("wrote",n)
bpy.data.objects['fog_mid'].hide_render=True
render("R1_nofogvol")
bpy.data.objects['fog_mid'].hide_render=False
ss=bpy.data.objects['steam_sun']; e=ss.data.energy; ss.data.energy=0.0
render("R2_nosteamsun")
ss.data.energy=e
for o in sc.objects:
    if o.name.startswith('steam_') or o.name=='fog_mid': o.hide_render=True
render("R3_novol")
for o in sc.objects:
    if o.name.startswith('steam_') or o.name=='fog_mid': o.hide_render=False
print('done')
