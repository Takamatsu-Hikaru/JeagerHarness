import sys, json, math, os
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
HERE=r"D:\Craft\projects\shot-replica\shots\l4_car01"
d=json.load(open(HERE+r"\align\fit_up.json"))
sc=sr.scene.reset("l4_car01"); sr.scene.quality("preview")
root=sr.asset.load("car", loc=tuple(d['t']), rot=tuple(d['euler_b']), scale=d['scale'])
cam=sr.cam.make("cam",lens=52.45)
keys=sr.cam.load_keys(HERE+r"\sfm\keys_0.json"); sr.cam.set_keys(cam,keys)
sr.look.space(sc, sun_rot_deg=(40,0,-40), key=5)
os.makedirs(HERE+r"\align\testup",exist_ok=True)
for f in (2222,2250,2285,2300,2309):
    sc.frame_set(f); sc.render.filepath=HERE+rf"\align\testup\{f:04d}.png"; bpy.ops.render.render(write_still=True)
print("done")
