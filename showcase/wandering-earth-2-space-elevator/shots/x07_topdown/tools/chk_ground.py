import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
sc=bpy.context.scene
g=bpy.data.objects['ground']
print('ground anim', g.animation_data is not None)
if g.animation_data:
    for fc in g.animation_data.action.fcurves:
        print(fc.data_path, fc.array_index, [(round(k.co.x),round(k.co.y,1)) for k in fc.keyframe_points])
for f in (829,930):
    sc.frame_set(f)
    print('frame',f,'ground loc',tuple(round(v,1) for v in g.matrix_world.translation))
    for n in ('pier_a','deck'):
        o=bpy.data.objects[n]
        print('  ',n,'mw t',tuple(round(v,1) for v in o.matrix_world.translation),'parent',o.parent.name if o.parent else None)
