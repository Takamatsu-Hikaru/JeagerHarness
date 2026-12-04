import sys, json, math
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr, numpy as np
sc=sr.scene.reset("l4_car01"); cam=sr.cam.make("cam",lens=52.45)
keys=sr.cam.load_keys(r"D:\Craft\projects\shot-replica\shots\l4_car01\sfm\keys_0.json")
sr.cam.set_keys(cam,keys)
out={}
for f in (2285,2300,2222):
    sc.frame_set(f)
    out[f]=[sr.proj.project(cam,f,p) for p in [(0,0,0),(10,0,5),(0,10,5),(0,0,10),(43,17,10)]]
json.dump(out,open(r"D:\Craft\projects\shot-replica\shots\l4_car01\align\conv_test.json","w"))
print("ok")
