import bpy, sys, os, math
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
sc = bpy.context.scene; sc.frame_set(0)
out = r"D:\Craft\projects\shot-replica\shots\x01_gantry\out\test"
os.makedirs(out, exist_ok=True)
# hide all meshes except volumes we make
for o in sc.objects:
    if o.type=='MESH': o.hide_render=True
objs=[]
def volbox(name, loc, size, density, emission=0.0):
    o = sr.geo.box(name, size, loc=loc)
    m = bpy.data.materials.new(name+"_m"); m.use_nodes=True
    nt=m.node_tree; nt.nodes.clear()
    outn=nt.nodes.new('ShaderNodeOutputMaterial')
    v=nt.nodes.new('ShaderNodeVolumePrincipled')
    v.inputs['Color'].default_value=(0.97,0.99,0.96,1)
    v.inputs['Density'].default_value=density
    v.inputs['Anisotropy'].default_value=0.15
    v.inputs['Emission Color'].default_value=(0.97,0.99,0.96,1)
    v.inputs['Emission Strength'].default_value=emission
    nt.links.new(v.outputs[0], outn.inputs['Volume'])
    o.data.materials.append(m)
    objs.append(o)
    return o
volbox("vA", (-12, 36, 4), (10,10,8), 0.34, 0.0)
volbox("vB", (0, 36, 4), (10,10,8), 0.34, 1.0)
volbox("vC", (12, 36, 4), (10,10,8), 0.8, 0.0)
for o in sc.objects:
    if o.name.startswith('steam_'):
        o.hide_render=False
sc.render.filepath = os.path.join(out, "I_voltest2.png")
bpy.ops.render.render(write_still=True)
print('done')
