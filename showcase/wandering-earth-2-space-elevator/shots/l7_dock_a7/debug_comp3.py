import os, sys
import bpy
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
HERE = os.path.dirname(os.path.abspath(__file__))
sc = bpy.context.scene
sr.scene.quality("preview")
sc.frame_set(2740)
for i in range(2):
    sc.render.filepath = os.path.join(HERE, "out", "test", "2740_all%d.png" % i)
    bpy.ops.render.render(write_still=True)
# lower the slot emission and re-render
m = bpy.data.materials.get("a7_slot")
for n in m.node_tree.nodes:
    if n.type == 'EMISSION':
        n.inputs['Strength'].default_value = 1.5
sc.render.filepath = os.path.join(HERE, "out", "test", "2740_slotdim.png")
bpy.ops.render.render(write_still=True)
