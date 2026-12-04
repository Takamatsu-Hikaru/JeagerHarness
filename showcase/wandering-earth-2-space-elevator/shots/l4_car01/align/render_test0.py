import sys, json
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
HERE = r"D:\Craft\projects\shot-replica\shots\l4_car01"
sc = sr.scene.reset("l4_car01")
sr.scene.quality("preview")
root = sr.asset.load("car")
cam = sr.cam.make("cam", lens=52.45)
d = json.load(open(HERE + r"\align\cam_keys_car.json"))
keys = d["0"]["keys"]
sr.cam.set_keys(cam, keys)
sr.look.space(sc, sun_rot_deg=(40, 0, -40), key=5)
outdir = HERE + r"\align\test0"
import os; os.makedirs(outdir, exist_ok=True)
for f in (2200, 2222, 2244, 2266, 2288, 2305):
    sc.frame_set(f)
    sc.render.filepath = outdir + f"\{f:04d}.png"
    bpy.ops.render.render(write_still=True)
print("done")
