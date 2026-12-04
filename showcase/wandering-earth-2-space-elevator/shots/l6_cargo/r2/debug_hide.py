import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
import os

sc = bpy.context.scene
sc.frame_set(2490)
sc.render.resolution_percentage = 50
sc.eevee.taa_render_samples = 8
out = r"D:\Craft\projects\shot-replica\shots\l6_cargo\out\debug"
os.makedirs(out, exist_ok=True)
for group in ("railbeam", "ceiling", "floor", "ss_block", "crate"):
    for ob in bpy.data.objects:
        if ob.type == 'MESH':
            ob.hide_render = group in ob.name
    sc.render.filepath = os.path.join(out, f"h_{group}.png")
    bpy.ops.render.render(write_still=True)
    print("[dbg] wrote", group)
