import sys; sys.path.insert(0,r"D:\Craft\projects\shot-replica")
import bpy, sr, os
HERE=os.path.dirname(os.path.abspath(__file__))
sc=bpy.context.scene
sr.scene.quality("preview")
for ob in list(sc.objects):
    if ob.type=='MESH' and ob.name!='backdrop': ob.hide_render=True
    if ob.type=='LIGHT': ob.hide_render=True
bpy.data.objects['backdrop'].hide_render=False
m=bpy.data.materials.get('x05_backdrop')
nt=m.node_tree
# find mixsky (MIX) and force Color2 pure green, Fac 1
for n in nt.nodes:
    if n.type=='MIX_RGB':
        n.inputs['Fac'].default_value=1.0
        n.inputs['Color2'].default_value=(0,1,0,1)
sc.render.filepath=os.path.join(HERE,'dbg','bgtest.png')
bpy.ops.render.render(write_still=True)
print('done')
