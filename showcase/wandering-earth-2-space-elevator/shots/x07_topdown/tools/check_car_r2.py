from pathlib import Path
import sys
root=Path(r'D:/Craft/projects/shot-replica')
sys.path[:0]=[str(root),str(root/'shots/x07_topdown')]
import sr
from tools.sfm_scaffold import load
from car_r2 import build_car
sc=sr.scene.reset('x07_topdown');cam,_=load('x07_topdown')
build_car(cam,sc)
import bpy
f=870
for n in ('xroof.pad_port','xroof.fan_hub'):
    sc.frame_set(f); a=bpy.data.objects['anchor:'+n]
    print(n,sr.proj.project(cam,f,a.matrix_world.translation))
