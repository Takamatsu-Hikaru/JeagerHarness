import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
sc=bpy.context.scene
n=0
for o in sc.objects:
    if o.name.startswith(('steam_','launch_smoke_','sea_cloud_')):
        me=o.data
        vol = me and any(m and m.use_nodes and any(nd.type=='OUTPUT_MATERIAL' and nd.inputs['Volume'].is_linked for nd in m.node_tree.nodes) for m in me.materials)
        print(o.name, type(o).__name__, o.type, tuple(round(v,1) for v in o.location), 'vol',vol, 'dim', tuple(round(v,1) for v in o.dimensions), 'hide_render',o.hide_render)
        n+=1
        if n>30: break
print('total',n)
