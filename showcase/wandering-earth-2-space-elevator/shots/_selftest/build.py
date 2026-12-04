# Framework self-test shot (not in shots.json). Frames 660..670.
# bash tools/bl.sh shots/_selftest/build.py && bash tools/render.sh _selftest --frames 660,670
import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
import os
import bpy

F0, F1 = 660, 670
SUN_ROT = (55.0, 0.0, 35.0)
HERE = os.path.join(sr.ROOT, "shots", "_selftest")

sc = sr.scene.reset("_selftest", F0, F1)

# lights + sky
sr.light.sun("sun", SUN_ROT, 4.0, rgb=(1.0, 0.95, 0.88), angle_deg=1.0)
sr.sky.daylight(SUN_ROT, haze=0.4, strength=1.0)
sr.light.area("fill", (-12, -14, 6), (0, 0, 2), 4.0, 3000, rgb=(0.8, 0.9, 1.0))
sr.light.point("spot", (3, -4, -1), 400, rgb=(1.0, 0.7, 0.4), radius=0.2)

# white hull box with a label
hw = sr.mat.hull_white(wear=0.4, panel=1.2)
assert sr.mat.hull_white() is hw, "material cache broken"
hull = sr.geo.box("hull", (8.0, 4.0, 3.0), loc=(0, 0, 1.5), bevel=0.06, mat=hw)
sr.geo.label("UEG 02", 0.7, loc=(0, -2.003, 2.2), rot=(90, 0, 0), mat=sr.mat.paint("red", (0.55, 0.04, 0.03)))
sr.geo.label("领航员号", 0.5, loc=(0, -2.003, 1.2), rot=(90, 0, 0), mat=sr.mat.paint("ink", (0.03, 0.03, 0.03)),
             font=r"C:\Windows\Fonts\msyhbd.ttc")
sr.geo.box("window", (2.0, 0.05, 0.6), loc=(-2.5, -2.0, 2.2), mat=sr.mat.glass_dark())
sr.geo.box("screen", (1.6, 0.9, 0.02), loc=(2.6, -2.03, 0.9), rot=(90, 0, 0),
           mat=sr.mat.image("screen", os.path.join(sr.ROOT, "ref", "frames_1fps", "f_001.jpg"), emit=2.0))

# structure: truss tower, tubes, rings, arrays, join
sr.geo.truss("tower", (7, 3, -6), (7, 3, 14), 1.4, 14, mat=sr.mat.metal_bright())
legs = [sr.geo.tube(f"leg{i}", (x, -1.5, 0), (x, -1.5, -5), 0.15, mat=sr.mat.metal_dark()) for i, x in enumerate((-3, 3))]
beam = sr.geo.join(legs, "legs")
nozzle = sr.geo.cyl("nozzle", 0.7, 1.0, loc=(0, 0, -0.5), verts=32, bevel=0.05, mat=sr.mat.hull_grey())
sr.geo.ring("collar", 1.0, 0.1, loc=(0, 0, -1.0), mat=sr.mat.foil_gold())
fin = sr.geo.box("fin", (0.3, 0.1, 1.0), loc=(5.0, 0, 1.0), mat=sr.mat.paint("yellow", (0.8, 0.6, 0.05)))
sr.geo.array_radial(fin, 6, 'Z', center=(5.0, 1.5, 0))
lamp = sr.geo.box("lamps", (0.15, 0.15, 0.15), loc=(-3.5, -2.1, 3.1), mat=sr.mat.emit("led", (1.0, 0.1, 0.05), 20.0))
sr.geo.array_linear(lamp, 8, (1.0, 0, 0))
sr.geo.collection("structure", [hull, beam, nozzle])

# assets: load the same asset twice
a1 = sr.asset.load("_selftest_box", loc=(-9, 4, 0), rot=(0, 0, 20))
a2 = sr.asset.load("_selftest_box", name="box_b", loc=(-14, 10, 0), rot=(0, 0, -30), scale=1.5)

# fx
sr.fx.plume("plume", (0, 0, -1.0), (0, 0, -1), 10.0, 0.6, strength=40, seed=1)
sr.fx.smoke_volume("smoke", (2, 6, -4), (36, 24, 9), 0.4, noise_scale=1.0, drift=(0.5, 0, 1.0))

# camera: two look-at keys (+ lens/focus), small shake
cam = sr.cam.make("cam", lens=35)
sr.cam.set_keys(cam, [
    {"f": F0, "loc": [-22, -30, 3], "look": [0, 0, 3], "lens": 32, "focus": 35, "fstop": 8},
    {"f": F1, "loc": [-18, -27, 6], "look": [0, 0, 4], "lens": 36, "focus": 33},
])
sr.cam.shake(cam, F0, F1, amp_loc=0.05, amp_rot_deg=0.2, freq=5, seed=3)

# layout anchors (checked by tools/anchors.py against shots/_selftest/LINES.json)
sr.proj.anchor("hull.top_front_left", (-4, -2, 3), parent=hull)
sr.proj.anchor("tower.top", (7, 3, 14))
sr.proj.anchor("plume.nozzle", bpy.data.objects["plume"])

sr.comp.setup(sc, glow=0.4, grade="day_haze", vignette=0.3, grain=0.02)
sr.scene.save(os.path.join(HERE, "scene.blend"))
