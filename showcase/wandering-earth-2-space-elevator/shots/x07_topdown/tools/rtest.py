import sys, os; sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
sc=bpy.context.scene
sr.scene.quality('final')
sc.render.resolution_percentage=50
sc.frame_set(870)
sc.render.filepath=r"D:\Craft\projects\shot-replica\shots\x07_topdown\tools\rt_50.png"
bpy.ops.render.render(write_still=True)
print('done50')
sc.render.resolution_percentage=100
for n in ('smoke_L','smoke_LC','steam_C','smoke_R'):
    o=bpy.data.objects.get(n)
    if o: print(n, o.type, 'hide',o.hide_render,'vis_cam',o.visible_camera, 'in viewlayer', o.name in [x.name for x in bpy.context.view_layer.objects])
sc.render.filepath=r"D:\Craft\projects\shot-replica\shots\x07_topdown\tools\rt_100.png"
bpy.ops.render.render(write_still=True)
print('done100')
