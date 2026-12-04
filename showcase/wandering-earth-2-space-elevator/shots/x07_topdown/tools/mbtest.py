import sys, os; sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
sc=bpy.context.scene
sr.scene.quality('final')
sc.render.use_motion_blur=False
sc.frame_set(870)
sc.render.filepath=r"D:\Craft\projects\shot-replica\shots\x07_topdown\tools\mb_off.png"
bpy.ops.render.render(write_still=True)
print('done')
