"""Check the quay perspective and surface response under the shot lighting."""
import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
import bpy
import math
from pathlib import Path
from mathutils import Matrix
from tools.sfm_scaffold import load


out=Path(__file__).parent
sc=sr.scene.reset("x03_platform",255,293)
cam,_=load("x03_platform",0)
cam.data.clip_start=1.0
sc.frame_set(271)
harbor=sr.asset.load("x03_harbor")
harbor.matrix_world=cam.matrix_world @ Matrix.Rotation(-math.pi/2,4,'X')
nt=sr.look.day(sc,sun_rot_deg=(46,0,132),key=4.4,sky_strength=.7,
            fog=.00013,haze_rgb=(.30,.48,.46),glow=.18,exposure=-.09,grain=.006)
nt.nodes["saturation"].inputs["Saturation"].default_value=1.03
sr.scene.quality("preview")
for f in (255,271,293):
    sc.frame_set(f)
    sc.render.filepath=str(out/f"harbor_{f}.png")
    bpy.ops.render.render(write_still=True)
