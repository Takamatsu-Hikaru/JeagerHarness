import os, sys
import bpy
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
HERE = os.path.dirname(os.path.abspath(__file__))
sc = bpy.context.scene
sr.scene.quality("preview")
sc.frame_set(2740)
sc.use_nodes = True
sc.render.use_compositing = True
sr.comp.setup(sc, glow=0.35, grade="teal_dark", vignette=0.34, grain=0.02, exposure=-0.15, saturation=0.85)
sc.render.filepath = os.path.join(HERE, "out", "test", "2740_comp_fresh.png")
bpy.ops.render.render(write_still=True)
print("nodes:", [n.bl_idname for n in sc.node_tree.nodes])
