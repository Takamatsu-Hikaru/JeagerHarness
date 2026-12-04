import bpy, os
sc=bpy.context.scene; sc.frame_set(0)
out=r"D:\Craft\projects\shot-replica\shots\x01_gantry\out\test"
sc.render.use_compositing=False
sc.render.filepath=os.path.join(out,"Q1_nocomp.png"); bpy.ops.render.render(write_still=True)
print('done')
