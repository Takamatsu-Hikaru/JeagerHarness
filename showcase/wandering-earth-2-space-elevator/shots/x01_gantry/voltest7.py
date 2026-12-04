import bpy, os, sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
sc=bpy.context.scene; sc.frame_set(0)
out=r"D:\Craft\projects\shot-replica\shots\x01_gantry\out\test"; os.makedirs(out, exist_ok=True)
for o in sc.objects:
    if o.name.startswith('steam_') or o.name=='fog_mid': o.hide_render=True
print("steam_base props", [ (p.identifier, getattr(bpy.data.objects['steam_base'],p.identifier)) for p in bpy.data.objects['steam_base'].bl_rna.properties if p.identifier in ('hide_render','hide_viewport','visible_camera','visible_shadow','display_type','scale')])
print("collections", [c.name for c in bpy.data.objects['steam_base'].users_collection])
# fresh box with steam material
o = sr.geo.box("fresh_steam", (24,14,5.5), loc=(-8,38,2.2))
mat = bpy.data.objects['steam_base'].data.materials[0]
o.data.materials.append(mat)
sc.render.filepath=os.path.join(out,"O1_fresh_same_mat.png"); bpy.ops.render.render(write_still=True)
# fresh box with new constant mat, emission 1
m2=bpy.data.materials.new("const2"); m2.use_nodes=True; nt=m2.node_tree; nt.nodes.clear()
on=nt.nodes.new('ShaderNodeOutputMaterial'); v=nt.nodes.new('ShaderNodeVolumePrincipled')
v.inputs['Color'].default_value=(1,1,1,1); v.inputs['Density'].default_value=0.5; v.inputs['Emission Strength'].default_value=1.0
nt.links.new(v.outputs[0], on.inputs['Volume']); o.data.materials.clear(); o.data.materials.append(m2)
sc.render.filepath=os.path.join(out,"O2_fresh_const.png"); bpy.ops.render.render(write_still=True)
# hide fresh, unhide steam_base
o.hide_render=True; bpy.data.objects['steam_base'].hide_render=False
sc.render.filepath=os.path.join(out,"O3_steam_base.png"); bpy.ops.render.render(write_still=True)
print('done')
