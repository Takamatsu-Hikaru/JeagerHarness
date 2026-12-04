import sys; sys.path.insert(0,r'D:\Craft\projects\shot-replica'); import sr
import bpy
from pathlib import Path
from tools.sfm_scaffold import load
folder=Path(__file__).resolve().parent
sc=sr.scene.reset('x06_liftoff',660,746)
sr.scene.quality('preview')
cam,_=load('x06_liftoff',model=0)
sr.asset.load('launch_towers')
sr.look.day(sc,sun_rot_deg=(46,0,-61),key=5.4,haze=.43,sky_strength=.4,fog=.00075,grain=.005)
for f in (660,732,746):
    sc.frame_set(f)
    sc.render.filepath=str(folder/'preview'/f'camera_{f}.png')
    bpy.ops.render.render(write_still=True)
