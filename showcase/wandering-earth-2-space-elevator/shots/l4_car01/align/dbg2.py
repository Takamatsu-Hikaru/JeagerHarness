import bpy
bpy.ops.wm.open_mainfile(filepath=r"D:\Craft\projects\shot-replica\shots\l4_car01\scene.blend")
sc=bpy.context.scene
sc.frame_set(2240)
g=bpy.data.objects.get("glare")
print("glare",g, "hide",g.hide_render,"hide_view",g.hide_viewport,"visible",g.visible_get())
print("loc",g.location[:],"dims",g.dimensions[:])
print("collections",[c.name for c in g.users_collection])
m=g.active_material
print("mat",m)
if m and m.use_nodes:
    for n in m.node_tree.nodes: print(" node",n.bl_idname,n.name)
    for l in m.node_tree.links: print(" link",l.from_node.name,"->",l.to_node.name, l.to_socket.name)
# check hide_render fcurve values
import bpy
for fc in g.animation_data.action.fcurves:
    print("fc",fc.data_path,"val@2240",fc.evaluate(2240))
