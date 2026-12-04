import os
import sys

import bpy

sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr

HERE = os.path.dirname(os.path.abspath(__file__))
sr.scene.reset("test", 1, 1)
sc = bpy.context.scene
sr.scene.quality("preview")
sr.light.sun("s", [45, 0, 30], 5.0)
mats = [sr.mat.hull_white("t_hull"), sr.mat.metal_dark("t_dark"), sr.mat.hull_grey("t_grey", 0.1),
        sr.mat.paint("t_paint", (0.7, 0.2, 0.1)), sr.mat.emit("t_emit", (0.8, 0.9, 1.0), 5)]
for i, m in enumerate(mats):
    sr.geo.box("b%d" % i, (1, 1, 1), loc=(-3 + 1.5 * i, 0, 0), mat=m)
cam = sr.cam.make("c", lens=50)
sr.cam.set_keys(cam, [{"f": 1, "loc": (0, -9, 0.5), "look": (0, 0, 0)}])
os.makedirs(os.path.join(HERE, "out", "test"), exist_ok=True)
sc.render.filepath = os.path.join(HERE, "out", "test", "mat.png")
bpy.ops.render.render(write_still=True)
sr.comp.setup(sc, glow=0.35, grade="teal_dark", vignette=0.34, grain=0.02, exposure=-0.15, saturation=0.85)
sc.render.filepath = os.path.join(HERE, "out", "test", "mat_comp.png")
bpy.ops.render.render(write_still=True)
# also print material node issue hints
for m in bpy.data.materials:
    if m.use_nodes:
        bad = [n.name for n in m.node_tree.nodes if n.type == 'ERROR']
        print("MAT", m.name, "nodes", len(m.node_tree.nodes), "bad", bad)
