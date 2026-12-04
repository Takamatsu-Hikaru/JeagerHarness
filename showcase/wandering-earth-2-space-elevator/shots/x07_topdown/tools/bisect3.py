import sys, os; sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
sc=bpy.context.scene; e=sc.eevee
def rend(tag):
    sc.frame_set(870)
    sc.render.filepath=os.path.join(r"D:\Craft\projects\shot-replica\shots\x07_topdown\tools", f"bis_{tag}.png")
    bpy.ops.render.render(write_still=True)
    print('rendered',tag,'tile',e.volumetric_tile_size,'vs',e.volumetric_samples,'mblur',sc.render.use_motion_blur,'res',sc.render.resolution_percentage,'rt',e.ray_tracing_options.resolution_scale)
sr.scene.quality('final')
e.volumetric_tile_size='16'; e.volumetric_samples=32; e.volumetric_shadow_samples=8
rend('final_volprev')
sr.scene.quality('final')
sc.render.use_motion_blur=False
sc.render.resolution_percentage=100
e.volumetric_tile_size='16'; e.volumetric_samples=32
rend('final_volprev_nomb')
