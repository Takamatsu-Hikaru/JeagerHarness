import sys, os; sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
sc=bpy.context.scene
e=sc.eevee
def rend(tag):
    sc.frame_set(870)
    sc.render.filepath=os.path.join(r"D:\Craft\projects\shot-replica\shots\x07_topdown\tools", f"bis_{tag}.png")
    bpy.ops.render.render(write_still=True)
    print('rendered',tag)
sr.scene.quality('preview')
rend('preview')
e.taa_render_samples=64
rend('s64')
e.ray_tracing_options.resolution_scale='1'
rend('rt1')
e.shadow_resolution_scale=1.0
rend('shadow1')
