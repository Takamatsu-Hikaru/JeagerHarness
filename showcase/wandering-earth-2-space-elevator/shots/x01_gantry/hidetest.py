import bpy, sys, os
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
sc = bpy.context.scene
sc.frame_set(0)
out = r"D:\Craft\projects\shot-replica\shots\x01_gantry\out\test"
os.makedirs(out, exist_ok=True)
for o in sc.objects:
    if o.type == 'MESH' and o.name in ('fg_cyl1','fg_cyl2','fg_box'):
        print("mat of", o.name, [m.name for m in o.data.materials])
        o.hide_render = True
sc.render.filepath = os.path.join(out, "E_no_fgcyl.png")
bpy.ops.render.render(write_still=True)
print("done")
