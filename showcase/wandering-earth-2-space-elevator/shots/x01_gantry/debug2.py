import bpy, math
from mathutils import Vector
sc = bpy.context.scene
sc.frame_set(0)
for o in sc.objects:
    if o.type=='LIGHT' and o.name.startswith('look'):
        d = o.matrix_world.to_3x3() @ Vector((0,0,-1))
        print(o.name, "shine dir", tuple(round(v,3) for v in d), "energy", o.data.energy)
print("world", sc.world.name, sc.world.get('sr_sky'))
print("view", sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure)
# sample the sky by rendering a tiny strip? print world background node values
w=sc.world
if w and w.use_nodes:
    for n in w.node_tree.nodes:
        if n.type=='BACKGROUND':
            print("bg strength", n.inputs['Strength'].default_value, tuple(n.inputs['Color'].default_value))
