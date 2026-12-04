import bpy, sys, os
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
sc=bpy.context.scene; sc.frame_set(701)
out=r"D:\Craft\projects\shot-replica\shots\x01_gantry\out\test"
os.makedirs(out, exist_ok=True)
# add a constant-density box 25 m in front of camera
cam=sc.camera
loc = cam.matrix_world.translation + (cam.matrix_world.to_3x3().normalized() @ __import__('mathutils').Vector((0,0,-1)))*35
o = sr.geo.box("probe", (10,10,8), loc=tuple(loc))
m = bpy.data.materials.new("probe_m"); m.use_nodes=True
nt=m.node_tree; nt.nodes.clear()
on=nt.nodes.new('ShaderNodeOutputMaterial'); v=nt.nodes.new('ShaderNodeVolumePrincipled')
v.inputs['Color'].default_value=(1,1,1,1); v.inputs['Density'].default_value=0.34
v.inputs['Anisotropy'].default_value=0.15
nt.links.new(v.outputs[0], on.inputs['Volume']); o.data.materials.append(m)
sc.render.filepath=os.path.join(out,"J_fxprobe.png")
bpy.ops.render.render(write_still=True)
print("done", tuple(round(x,1) for x in loc))
