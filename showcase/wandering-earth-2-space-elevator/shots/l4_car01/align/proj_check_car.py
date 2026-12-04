import sys, json
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr, numpy as np
sc = sr.scene.reset("l4_car01")
cam = sr.cam.make("cam", lens=52.45)
d = json.load(open(r"D:\Craft\projects\shot-replica\shots\l4_car01\align\cam_keys_car.json"))
keys = d["0"]["keys"]
sr.cam.set_keys(cam, keys)
car = np.load(r"D:\Craft\projects\shot-replica\shots\l4_car01\align\car_verts.npy")
rng=np.random.default_rng(1); car=car[rng.choice(len(car),4000,replace=False)]
out={}
for f in (2200,2222,2244,2266,2288,2305):
    sc.frame_set(f)
    out[str(f)]=[sr.proj.project(cam,f,tuple(p)) for p in car]
json.dump(out, open(r"D:\Craft\projects\shot-replica\shots\l4_car01\align\proj_carcheck.json","w"))
print("ok")
