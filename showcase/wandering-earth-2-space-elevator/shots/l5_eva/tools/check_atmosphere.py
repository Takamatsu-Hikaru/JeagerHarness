import sys
sys.path.insert(0,r"D:\Craft\projects\shot-replica")
import sr,bpy
from pathlib import Path
from assets.eva_rig import atmosphere as fx
from tools.sfm_scaffold import load
sc=sr.scene.reset("l5_eva")
cam,_=load("l5_eva",model=0)
sr.cam.set_keys(cam,sr.cam.load_keys(str(fx.SHOT/"cam_dense.json")))
sr.look.space(sc)
obs=fx.spindle()+fx.build_atmosphere()
sr.scene.quality("preview")
for f in [2314,2324,2360,2431,2444]:
 sc.frame_set(f)
 sc.render.filepath=str(fx.SHOT/"tools"/f"fxcheck_{f}.png")
 bpy.ops.render.render(write_still=True)
print("OBJ",[(o.name,o.type) for o in obs])
