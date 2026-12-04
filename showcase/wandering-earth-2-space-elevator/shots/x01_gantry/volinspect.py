import bpy
o = bpy.data.objects['steam_base']
m = o.data.materials[0]
nt = m.node_tree
print("nodes:", [(n.name, n.bl_idname) for n in nt.nodes])
for n in nt.nodes:
    if n.bl_idname == 'ShaderNodeVolumePrincipled':
        for inp in n.inputs:
            if inp.name in ('Density','Color','Emission Strength','Emission Color','Anisotropy'):
                v = None if inp.is_linked else (tuple(inp.default_value) if hasattr(inp.default_value,'__len__') else inp.default_value)
                src = inp.links[0].from_node.bl_idname if inp.is_linked else None
                print('  VOL', inp.name, 'linked' if inp.is_linked else v, src)
# follow density chain
def walk(sock, depth=0):
    node = sock.node
    print('   '*depth, node.bl_idname, node.name, [ (i.name, (i.default_value if not i.is_linked else 'LINK')) for i in node.inputs if i.name in ('Value','A','B','Fac','Color1','Color2')])
    if depth>3: return
    for i in node.inputs:
        if i.is_linked: walk(i.links[0].from_socket, depth+1)
for n in nt.nodes:
    if n.bl_idname=='ShaderNodeVolumePrincipled':
        walk(n.inputs['Density'])
        break
