import sys, os; sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
sc=bpy.context.scene
for o in sc.objects:
    if o.name.startswith('x07_glazing_'):
        print(o.name, o.type, tuple(round(v,1) for v in o.location), 'vis', o.visible_camera if hasattr(o,'visible_camera') else '?', 'hide', o.hide_render)
        m=bpy.data.materials.new('dbg_'+o.name); m.use_nodes=True
        nt=m.node_tree; nt.nodes.clear(); out=nt.nodes.new('ShaderNodeOutputMaterial')
        em=nt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value=(1,0,0,1); em.inputs['Strength'].default_value=3
        nt.links.new(em.outputs[0], out.inputs['Surface'])
        o.data.materials.clear(); o.data.materials.append(m)
sc.frame_set(870)
sc.render.filepath=r"D:\Craft\projects\shot-replica\shots\x07_topdown\tools\glztest.png"
bpy.ops.render.render(write_still=True)
