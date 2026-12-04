import sys, json
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr, numpy as np
HERE=r"D:\Craft\projects\shot-replica\shots\l4_car01"
sc=bpy.ops.wm.open_mainfile(filepath=HERE+r"\scene.blend") or bpy.context.scene
sc=bpy.context.scene
cam=sc.camera
car=np.load(HERE+r"\align\car_verts.npy"); rng=np.random.default_rng(1); car=car[rng.choice(len(car),4000,replace=False)]
out={}
for f in (2200,2225,2250,2275,2285,2300):
    sc.frame_set(f)
    out[str(f)]=[sr.proj.project(cam,f,tuple(p)) for p in car]
json.dump(out,open(HERE+r"\align\proj_now.json","w"))
print("ok")
