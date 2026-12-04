import bpy, sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
sc = bpy.context.scene
sc.frame_set(270)
o = bpy.data.objects.get("steam_R1")
print("OBJ", o, "hide_render", o.hide_render, "hide_viewport", o.hide_viewport,
      "visible_camera", o.visible_camera, "loc", tuple(o.matrix_world.translation), "scale", tuple(o.scale))
m = o.data.materials[0]
print("MAT", m.name, "nodes:")
for n in m.node_tree.nodes:
    print("  ", n.type, n.name)
out = [n for n in m.node_tree.nodes if n.type == 'OUTPUT_MATERIAL'][0]
print("volume linked:", out.inputs['Volume'].is_linked, [l.from_node.type for l in out.inputs['Volume'].links])
vol = [n for n in m.node_tree.nodes if n.type == 'PRINCIPLED_VOLUME']
if vol:
    v = vol[0]
    print("density linked", v.inputs['Density'].is_linked, "emission strength linked", v.inputs['Emission Strength'].is_linked)
# brute test: make steam huge + dense and turn off compositing
for ob in bpy.data.objects:
    if ob.name.startswith("steam"):
        ob.scale = (4, 4, 4)
        mat = ob.data.materials[0]
        pv = [n for n in mat.node_tree.nodes if n.type == 'PRINCIPLED_VOLUME'][0]
        for inp, val in (("Density", 8.0), ("Emission Strength", 8.0)):
            if not pv.inputs[inp].is_linked:
                pv.inputs[inp].default_value = val
sc.render.use_compositing = False
sc.frame_set(270)
sc.render.filepath = r"D:\Craft\projects\shot-replica\shots\x03_platform\out\debug\steam2.png"
bpy.ops.render.render(write_still=True)
