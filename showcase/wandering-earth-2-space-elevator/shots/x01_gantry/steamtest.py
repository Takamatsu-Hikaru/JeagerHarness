import bpy, sys, os
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
sc = bpy.context.scene; sc.frame_set(0)
out = r"D:\Craft\projects\shot-replica\shots\x01_gantry\out\test"
os.makedirs(out, exist_ok=True)
steam = [o for o in sc.objects if o.name.startswith('steam_')]
print("steam objs", [(o.name, tuple(round(v,1) for v in o.dimensions), tuple(round(v,1) for v in o.location)) for o in steam])
for o in sc.objects:
    if o.type=='MESH' and not o.name.startswith('steam_'):
        o.hide_render=True
# also hide the compositor? keep, to see grade
sc.render.filepath = os.path.join(out, "F_steam_only.png")
bpy.ops.render.render(write_still=True)
# print material node info of one steam
o = steam[0]
m = o.data.materials[0]
for n in m.node_tree.nodes:
    if n.type=='VOLUME_PRINCIPLED':
        for inp in ('Density','Color','Emission Strength','Emission Color','Anisotropy'):
            s=n.inputs[inp]
            print('VOL', inp, 'linked' if s.is_linked else s.default_value)
print("done")
