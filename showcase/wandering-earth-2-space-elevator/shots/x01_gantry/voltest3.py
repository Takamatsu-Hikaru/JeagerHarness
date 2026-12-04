import bpy, sys, os, math
from mathutils import Vector
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
from sr.util import look_quat, link
sc = bpy.context.scene; sc.frame_set(0)
out = r"D:\Craft\projects\shot-replica\shots\x01_gantry\out\test"
os.makedirs(out, exist_ok=True)
for o in sc.objects:
    if o.type=='MESH': o.hide_render=True
# fresh volume
o = sr.geo.box("probe", (12,12,10), loc=(0,35,4))
m = bpy.data.materials.new("probe_m"); m.use_nodes=True
nt=m.node_tree; nt.nodes.clear()
on=nt.nodes.new('ShaderNodeOutputMaterial'); v=nt.nodes.new('ShaderNodeVolumePrincipled')
v.inputs['Color'].default_value=(1,1,1,1); v.inputs['Density'].default_value=0.5
v.inputs['Anisotropy'].default_value=0.15
nt.links.new(v.outputs[0], on.inputs['Volume']); o.data.materials.append(m)
# custom sun
ld=bpy.data.lights.new("tsun",'SUN'); ld.energy=6.0; ld.angle=math.radians(3); ld.use_shadow=True
so=bpy.data.objects.new("tsun",ld); so.rotation_mode='QUATERNION'
so.rotation_quaternion=look_quat((0,0,0), Vector((-0.2,-0.6,-0.75))); link(so)
keep_lights=[x for x in sc.objects if x.type=='LIGHT' and x.name!='tsun']
def render(name, comp, sky, keep):
    sc.render.use_compositing=comp
    if sky:
        sc.world.use_nodes=True
    else:
        sc.world.use_nodes=False; sc.world.color=(0,0,0)
    for l in keep_lights: l.hide_render=not keep
    sc.render.filepath=os.path.join(out,name+".png")
    bpy.ops.render.render(write_still=True); print("wrote",name)
render("K1_black_nocomp", False, False, False)
render("K2_black_comp", True, False, False)
render("K3_sky_nocomp", False, True, True)
render("K4_sky_comp", True, True, True)
print('done')
