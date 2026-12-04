import sys, os; sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
sc=bpy.context.scene
o=bpy.data.objects.get('launch_smoke_l1')
m=o.data.materials[0]
# find the principled volume node and print density input
for n in m.node_tree.nodes:
    if n.type=='PRINCIPLED_VOLUME':
        print('density linked', n.inputs['Density'].is_linked, 'val', n.inputs['Density'].default_value)
        print('color', n.inputs['Color'].default_value[:], 'aniso', n.inputs['Anisotropy'].default_value)
        print('emission str linked', n.inputs['Emission Strength'].is_linked)
# render a small test at frame 870
sr.scene.quality('preview')
sc.frame_set(870)
sc.render.filepath=os.path.join(r"D:\Craft\projects\shot-replica\shots\x07_topdown\tools",'testvol.png')
bpy.ops.render.render(write_still=True)
print('rendered')
