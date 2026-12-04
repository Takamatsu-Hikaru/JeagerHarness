import sys; sys.path.insert(0,r"D:\Craft\projects\shot-replica"); import sr
from pathlib import Path
import json,math
from mathutils import Vector
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
import rings
s=sr.scene.reset("l8_spine");rings.build()
for key,row in json.loads((rings.SHOT/'rings_lines.json').read_text())['frames'].items():
 f=int(key);s.frame_set(f);p,R=rings.camera_pose(f)
 for name,uv in row['anchors'].items():
  anchor=bpy.data.objects['anchor:'+name]
  q=R.transposed()@(anchor.matrix_world.translation-p); pix=(640-rings.FOCAL*q.x/q.z,282+rings.FOCAL*q.y/q.z)
  print(f, name, 'reference',uv,'vertex',tuple(round(i,1) for i in pix),'error',round(math.dist(uv,pix),1))
