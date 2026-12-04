import sys, os; sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
sc=bpy.context.scene; e=sc.eevee
def rend(tag):
    sc.frame_set(870)
    sc.render.filepath=os.path.join(r"D:\Craft\projects\shot-replica\shots\x07_topdown\tools", f"bis_{tag}.png")
    bpy.ops.render.render(write_still=True)
    print('rendered',tag)
sr.scene.quality('preview')
sc.render.resolution_percentage=100
rend('prev100')
sr.scene.quality('preview')
e.taa_render_samples=64; sc.render.use_motion_blur=True
rend('prev_mb64')
