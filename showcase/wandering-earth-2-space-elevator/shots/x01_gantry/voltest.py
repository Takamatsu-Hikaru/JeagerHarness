import bpy, sys, os
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
sc = bpy.context.scene; sc.frame_set(0)
out = r"D:\Craft\projects\shot-replica\shots\x01_gantry\out\test"
os.makedirs(out, exist_ok=True)
# hide everything mesh
for o in sc.objects:
    if o.type=='MESH':
        o.hide_render=True
def fogbox(name, loc, size, density):
    o = sr.geo.box(name, size, loc=loc)
    m = bpy.data.materials.new(name+"_m"); m.use_nodes=True
    nt=m.node_tree; nt.nodes.clear()
    outn=nt.nodes.new('ShaderNodeOutputMaterial')
    vol=nt.nodes.new('ShaderNodeVolumePrincipled')
    vol.inputs['Color'].default_value=(1,1,1,1)
    vol.inputs['Density'].default_value=density
    vol.inputs['Anisotropy'].default_value=0.2
    nt.links.new(vol.outputs[0], outn.inputs['Volume'])
    o.data.materials.append(m)
    return o
for i,(d) in enumerate((0.05,0.15,0.4)):
    fogbox(f"testvol{i}", (-12+ i*10, 34, 4), (8,8,8), d)
sc.render.filepath = os.path.join(out, "G_voltest.png")
bpy.ops.render.render(write_still=True)
print("done")
