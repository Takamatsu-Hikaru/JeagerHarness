import sys
sys.path.insert(0,r"D:\Craft\projects\shot-replica")
import bpy, sr
from pathlib import Path
from assets.ring.fire import fire_front
sc=sr.scene.reset('flash_test',1979,1983)
cam=sr.cam.make('cam',lens=52)
sr.look.space(sc,(-132,30,41),key=6.5,fill=.06,rim=.34,exposure=.05,glow=.36,grain=.014)
card=fire_front('test',cam)
for t,x,y,r in [(1979,704,176,104),(1983,715,266,162)]:
    d=20
    conv=d*36/(52*1280)
    card.location=(conv*(x-640),conv*(282-y),-d)
    card.scale=(conv*r,)*3
    sc.frame_set(t)
    sc.render.filepath=str(Path(__file__).parent / f"flash_test_{t}.png")
    bpy.ops.render.render(write_still=True)
