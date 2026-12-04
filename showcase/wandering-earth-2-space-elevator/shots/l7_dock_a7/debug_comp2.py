import os, sys
import bpy
HERE = os.path.dirname(os.path.abspath(__file__))
sc = bpy.context.scene
sc.frame_set(2740)
sr_quality = None
# import sr for quality
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
sr.scene.quality("preview")
nt = sc.node_tree
for tag, mute in (("nograin", ["grain"]), ("novig", ["vignette"]), ("noglow", ["glow"])):
    for n in nt.nodes:
        n.mute = n.name in mute or False
    sc.render.filepath = os.path.join(HERE, "out", "test", "2740_%s.png" % tag)
    bpy.ops.render.render(write_still=True)
for n in nt.nodes:
    n.mute = False
