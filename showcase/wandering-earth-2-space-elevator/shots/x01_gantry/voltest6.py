import bpy, os
sc=bpy.context.scene; sc.frame_set(0)
out=r"D:\Craft\projects\shot-replica\shots\x01_gantry\out\test"; os.makedirs(out, exist_ok=True)
steam=[o for o in sc.objects if o.name.startswith('steam_')]
for o in steam: o.hide_render=True
bpy.data.objects['fog_mid'].hide_render=True
ob=bpy.data.objects['steam_base']; ob.hide_render=False
m=ob.data.materials[0]; nt=m.node_tree
for n in nt.nodes:
    if n.bl_idname=='ShaderNodeVolumePrincipled':
        for sock in (n.inputs['Density'], n.inputs['Emission Strength']):
            for l in list(sock.links):
                nt.links.remove(l)
        n.inputs['Density'].default_value=0.5
        n.inputs['Emission Strength'].default_value=0.5
        print("overrode")
sc.render.filepath=os.path.join(out,"N1_const_base.png"); bpy.ops.render.render(write_still=True)
# now also set emission 0
for n in nt.nodes:
    if n.bl_idname=='ShaderNodeVolumePrincipled':
        n.inputs['Emission Strength'].default_value=0.0
sc.render.filepath=os.path.join(out,"N2_const_base_noemit.png"); bpy.ops.render.render(write_still=True)
print('done')
