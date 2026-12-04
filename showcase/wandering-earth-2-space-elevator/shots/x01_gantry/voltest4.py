import bpy, sys, os, math
from mathutils import Vector
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
from sr.util import look_quat, link
sc=bpy.context.scene; sc.frame_set(0)
out=r"D:\Craft\projects\shot-replica\shots\x01_gantry\out\test"; os.makedirs(out, exist_ok=True)
for o in sc.objects:
    if o.type=='MESH': o.hide_render=True
def mkvol(loc):
    o=sr.geo.box("probe",(12,12,10),loc=loc)
    m=bpy.data.materials.new("pm"); m.use_nodes=True; nt=m.node_tree; nt.nodes.clear()
    on=nt.nodes.new('ShaderNodeOutputMaterial'); v=nt.nodes.new('ShaderNodeVolumePrincipled')
    v.inputs['Color'].default_value=(1,1,1,1); v.inputs['Density'].default_value=0.5
    nt.links.new(v.outputs[0],on.inputs['Volume']); o.data.materials.append(m); return o
mkvol((0,35,4))
sc.world.use_nodes=False; sc.world.color=(0,0,0); sc.render.use_compositing=False
for l in [x for x in sc.objects if x.type=='LIGHT']:
    l.hide_render=True
# sun with high volume factor
ld=bpy.data.lights.new("tsun",'SUN'); ld.energy=6.0; ld.angle=math.radians(3); ld.use_shadow=True; ld.volume_factor=1.0
so=bpy.data.objects.new("tsun",ld); so.rotation_mode='QUATERNION'
so.rotation_quaternion=look_quat((0,0,0), Vector((-0.2,-0.6,-0.75))); link(so)
sc.render.filepath=os.path.join(out,"L1_sun_vf1.png"); bpy.ops.render.render(write_still=True)
ld.volume_factor=8.0
sc.render.filepath=os.path.join(out,"L2_sun_vf8.png"); bpy.ops.render.render(write_still=True)
# point light inside
ld.energy=0
pd=bpy.data.lights.new("pp",'POINT'); pd.energy=20000; pd.shadow_soft_size=0.5
po=bpy.data.objects.new("pp",pd); po.location=(0,35,4); link(po)
sc.render.filepath=os.path.join(out,"L3_point.png"); bpy.ops.render.render(write_still=True)
print('done')
