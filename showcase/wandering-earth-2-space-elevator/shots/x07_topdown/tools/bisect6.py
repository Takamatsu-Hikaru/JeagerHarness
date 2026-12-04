import sys, os; sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
sc=bpy.context.scene
sc.render.use_compositing=False
bpy.data.objects['sea'].hide_render=True
sc.render.resolution_percentage=100
sr.scene.quality('preview')
sc.render.resolution_percentage=100
sc.frame_set(870)
sc.render.filepath=r"D:\Craft\projects\shot-replica\shots\x07_topdown\tools\bis_nosea.png"
bpy.ops.render.render(write_still=True)
print('done')
# also project card bbox centre at this camera
o=bpy.data.objects['smoke_L']
print('smoke_L', tuple(round(v,1) for v in o.matrix_world.translation), 'dims', tuple(round(v,1) for v in o.dimensions))
u,v,d=sr.proj.project(sc.camera,870,tuple(o.matrix_world.translation)); print('proj',round(u),round(v),'depth',round(d))
