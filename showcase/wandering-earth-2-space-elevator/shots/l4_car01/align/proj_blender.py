import sys, json
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr, numpy as np
sc = sr.scene.reset("l4_car01")
cam = sr.cam.make("cam", lens=52.45)
keys = sr.cam.load_keys(r"D:\Craft\projects\shot-replica\shots\l4_car01\sfm\keys_0.json")
sr.cam.set_keys(cam, keys)
car = np.load(r"D:\Craft\projects\shot-replica\shots\l4_car01\align\car_verts.npy")
rng=np.random.default_rng(1); car=car[rng.choice(len(car),4000,replace=False)]
cands=json.load(open(r"D:\Craft\projects\shot-replica\shots\l4_car01\align\candidates.json"))
frames=[2200,2222,2250,2266,2285,2305]
out={}
for ci,c in enumerate(cands):
    s=c['scale']; R=np.array(c['R']); t=np.array(c['t'])
    Ps=(s*(R@car.T).T)+t
    for f in frames:
        sc.frame_set(f)
        res=[sr.proj.project(cam, f, tuple(p)) for p in Ps]
        out[f"{ci}_{f}"]=res
json.dump(out, open(r"D:\Craft\projects\shot-replica\shots\l4_car01\align\proj_blender.json","w"))
print("written", len(out))
