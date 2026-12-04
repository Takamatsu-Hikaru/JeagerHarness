import sys, os; sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
sc=bpy.context.scene
e=sc.eevee
def rend(tag):
    sc.frame_set(870)
    sc.render.filepath=os.path.join(r"D:\Craft\projects\shot-replica\shots\x07_topdown\tools", f"bis_{tag}.png")
    bpy.ops.render.render(write_still=True)
    print('rendered',tag, 'mblur', sc.render.use_motion_blur, 'vol', e.volumetric_tile_size, e.volumetric_samples, sc.render.resolution_percentage)
sr.scene.quality('preview')
sc.render.use_motion_blur=True
rend('mblur_on')
sr.scene.quality('final')
sc.render.use_motion_blur=False
rend('final_nomb')
