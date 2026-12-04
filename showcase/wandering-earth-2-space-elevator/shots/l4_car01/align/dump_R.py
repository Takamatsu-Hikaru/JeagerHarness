import sys, json
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr, numpy as np
sc=sr.scene.reset("l4_car01"); cam=sr.cam.make("cam",lens=52.45)
keys=sr.cam.load_keys(r"D:\Craft\projects\shot-replica\shots\l4_car01\sfm\keys_0.json")
sr.cam.set_keys(cam,keys)
out={}
for f in (2285,2300,2222,2200):
    sc.frame_set(f); bpy.context.view_layer.update()
    M=cam.matrix_world
    out[f]={'loc':[M.translation.x,M.translation.y,M.translation.z],
            'R':[[M[i][j] for j in range(3)] for i in range(3)]}
json.dump(out,open(r"D:\Craft\projects\shot-replica\shots\l4_car01\align\R_dump.json","w"))
print("ok")
