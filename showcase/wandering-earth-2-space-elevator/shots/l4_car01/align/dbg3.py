import bpy, sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
bpy.ops.wm.open_mainfile(filepath=r"D:\Craft\projects\shot-replica\shots\l4_car01\scene.blend")
sc=bpy.context.scene
sc.frame_set(2240)
g=bpy.data.objects.get("glare")
g.hide_render=False
for fc in g.animation_data.action.fcurves: fc.mute=True
g.location=(-3,0,30); g.scale=(4,4,1)
sc.render.filepath=r"D:\Craft\projects\shot-replica\shots\l4_car01\align\dbg_glare.png"
bpy.ops.render.render(write_still=True)
print("done")
