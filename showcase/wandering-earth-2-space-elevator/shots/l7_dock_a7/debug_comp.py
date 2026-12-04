import bpy
sc = bpy.context.scene
nt = sc.node_tree
print("use_nodes", sc.use_nodes, "compositing", sc.render.use_compositing)
for n in nt.nodes:
    print(n.name, n.bl_idname, "mute", n.mute)
    if n.bl_idname == "CompositorNodeTexture":
        print("   texture:", n.texture, getattr(n.texture, "name", None))
    for i, s in enumerate(n.inputs):
        if s.is_linked or (hasattr(s, "default_value")):
            try:
                dv = s.default_value
            except Exception:
                dv = None
            if dv is not None and not hasattr(dv, "__len__"):
                dv = float(dv)
            print("   in", i, s.name, "linked" if s.is_linked else dv)
for l in nt.links:
    print("LINK", l.from_node.name, l.from_socket.name, "->", l.to_node.name, l.to_socket.name)
