import bpy, os, sys, math
from mathutils import Vector
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
from sr.util import look_quat, link
sc=bpy.context.scene; sc.frame_set(0)
out=r"D:\Craft\projects\shot-replica\shots\x01_gantry\out\test"; os.makedirs(out, exist_ok=True)
for o in sc.objects:
    if o.type=='MESH': o.hide_render=True
mat=bpy.data.materials.new("vg"); mat.use_nodes=True; nt=mat.node_tree; nt.nodes.clear()
on=nt.nodes.new('ShaderNodeOutputMaterial'); v=nt.nodes.new('ShaderNodeVolumePrincipled')
v.inputs['Color'].default_value=(1,1,1,1); v.inputs['Density'].default_value=2.0
v.inputs['Emission Color'].default_value=(1,1,1,1); v.inputs['Emission Strength'].default_value=5.0
nt.links.new(v.outputs[0], on.inputs['Volume'])
o=sr.geo.box("bigvol",(16,16,12),loc=(0,25,4)); o.data.materials.append(mat)
sc.render.use_compositing=False
sc.render.filepath=os.path.join(out,"P1_strong_comp_off.png"); bpy.ops.render.render(write_still=True)
sc.render.use_compositing=True
sc.render.filepath=os.path.join(out,"P2_strong_comp_on.png"); bpy.ops.render.render(write_still=True)
# move to where steam_base is
o.location=(-8,38,2.2); o.dimensions=(24,14,5.5)
sc.render.filepath=os.path.join(out,"P3_strong_at_base.png"); bpy.ops.render.render(write_still=True)
print('done')
