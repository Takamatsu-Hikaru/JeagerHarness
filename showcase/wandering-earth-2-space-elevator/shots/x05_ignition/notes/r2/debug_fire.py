import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy

sc = bpy.context.scene
sc.frame_set(587)
sc.render.resolution_percentage = 50

# pass A: no compositing
sc.render.use_compositing = False
sc.render.filepath = r"D:\Craft\projects\shot-replica\shots\x05_ignition\notes\r2\debug_nocomp_587.png"
bpy.ops.render.render(write_still=True)

# pass B: compositing on, hide halos + smoke volumes
sc.render.use_compositing = True
for o in sc.objects:
    if o.name.startswith(("halo_", "smoke_", "haze_")):
        o.hide_render = True
sc.render.filepath = r"D:\Craft\projects\shot-replica\shots\x05_ignition\notes\r2\debug_nosmoke.png"
bpy.ops.render.render(write_still=True)
print("[dbg] done")
