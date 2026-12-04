"""Layout study of car extents, sleeve axes, and moving shaft illumination."""
from pathlib import Path
import sys
import math
import bpy
here=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(here),str(here.parents[1])]
import sr, lighting_r2, wisps_r2
scene=sr.scene.reset('l4_car01')
path=here/'cameras_r2.json'
cam=sr.cam.make(lens=52.45)
sr.cam.set_keys(cam,sr.cam.load_keys(path if path.exists() else here/'cameras.json'))
root=bpy.data.objects.new("Blockout vehicle",None)
scene.collection.objects.link(root)
root.location=(2.41,-10.76,-1.11)
root.scale=(.991,1.728,.926)
root.rotation_euler=tuple(math.radians(a) for a in (1.09,-.60,1.23))
light=sr.mat.paint("ivory",(.67,.69,.66),rough=.50)
grey=sr.mat.hull_grey('shaft collar',value=.05)
dark=sr.mat.paint("non-slip rubber",(.035,.045,.044),rough=.42)
def box(name,size,loc,mat,bev):
    ob=sr.geo.box(name,size,loc=loc,mat=mat,bevel=bev)
    ob.parent=root
    return ob
box("front band",(49,31,14),(0,0,2.4),light,1.6)
box("belly",(45,29,8),(0,0,-7.5),dark,2.8)
box("raised deck",(43,23,3.1),(0,0,10.9),dark,1.3)
box("coupling",(14,9,3.4),(0,0,14.2),dark,.5)
for sx in (-1,1):
    for sy in (-1,1):
        box("end pod",(20.5,10.1,17.5),(sx*32.8,sy*12.,2),light,1.4)
        sleeve=sr.geo.cyl('guide collar',2.8,4.6,(sx*27.2,sy*10.8,12.9),mat=grey)
        sleeve.parent=root
        rope=sr.geo.cyl('tether',.42,1600,(sx*27.2,sy*10.8,0),mat=grey)
        rope.parent=root
wisps_r2.build(root)
lighting_r2.lighting(scene)
lighting_r2.soft_point(scene,cam)
scene.frame_set(2245)
sr.scene.save(here/'align'/'blockout_r2.blend')
