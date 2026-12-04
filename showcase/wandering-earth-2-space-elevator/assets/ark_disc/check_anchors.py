import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
import json
import math
from pathlib import Path
from mathutils import Vector
import bpy
from assets.ark_disc.build import polar

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
trace = json.loads((HERE/'LINES.json').read_text())
world = {'well.spindle':Vector((0,0,-19)),'west.tip':polar(1037,36,107,-30)}
# Centres of the first transverse tie on the north/middle/south dock rails.
for name,angle in zip(('north','middle','south'),(-33.4,-23.8,-13.7)):
    world['outer_pier.'+name] = polar(807,angle,5)
rows = []
for shot in ('l9_sweep','l10_ark_reveal'):
    bpy.ops.wm.open_mainfile(filepath=str(ROOT/'shots'/shot/'scene.blend'))
    cam = bpy.context.scene.camera
    for frame,spec in trace['frames'].items():
        f=int(frame)
        if not bpy.context.scene.frame_start<=f<=bpy.context.scene.frame_end: continue
        for name,xy in spec['anchors'].items():
            point = sr.proj.project(cam, f, world[name])[:2]
            rows.append(dict(shot=shot,f=f,name=name,ref=xy,render=[round(x,2) for x in point],
                             error_px=round(math.dist(point,xy),2)))
(HERE/'lines/anchor_errors.json').write_text(json.dumps(rows,indent=2)+'\n')
for row in rows: print('[ark]',row['f'],row['name'],row['error_px'])
