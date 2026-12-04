import sys
from pathlib import Path
sys.path.insert(0,r"D:\Craft\projects\shot-replica")
import sr
import bpy
shot=Path(__file__).resolve().parents[1];sys.path.insert(0,str(shot))
import shaft_r2
sc=sr.scene.reset("l4_car01")
cam=sr.cam.make(lens=52.45)
sr.cam.set_keys(cam,shaft_r2.read("cameras_r2.json"))
shaft_r2.build(sc,cam)
import math
for sf,trace in shaft_r2.read("shaft_lines.json")["frames"].items():
    f=int(sf);sc.frame_set(f)
    for name,uv in trace["anchors"].items():
        ob=bpy.data.objects["anchor:"+name]
        p=sr.proj.project(cam,f,ob.matrix_world.translation)
        print(f,name,tuple(round(v,1) for v in p[:2]),round(math.dist(p[:2],uv),2))
