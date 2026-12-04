import sys;sys.path.insert(0,r"D:\Craft\projects\shot-replica");import sr
from pathlib import Path
import bpy
from mathutils import Vector
p=Path(__file__).resolve().parent
sys.path.insert(0,str(p.parents[2]/'assets/eva_rig'))
import rail
sr.scene.reset("l5_eva")
objs=rail.build_rail()
print("RAIL BUILD",len(objs),"objects",sum(len(o.data.vertices) for o in objs if o.type=="MESH"),"vertices")
for f,fr in rail.TRACES.items():
 bpy.context.scene.frame_set(int(f))
 for n,target in fr["anchors"].items():
  p=bpy.data.objects["anchor:"+n].matrix_world.translation
  uv=rail.VIEW.project(int(f),list(p))[:2]
  print("RAIL ANCHOR",f,n,uv.round(1).tolist(),round(sum((uv-target)**2)**.5,1))

if '--inspect' in sys.argv:
 from math import degrees
 from pathlib import Path
 sc=bpy.context.scene
 cam=sr.cam.make('rail_check',lens=35.71)
 sr.cam.set_keys(cam,list(rail.VIEW.keys.values()))
 _,q=rail.VIEW.pose(2380)
 rot=Vector(-(q@Vector((-.64,-.85,-.96)))).to_track_quat('-Z','Y').to_euler()
 sr.look.space(sc,sun_rot_deg=tuple(degrees(a) for a in rot),key=4.5,fill=.08,rim=.10,grade_strength=.85,exposure=-.18,glow=.14,vignette=.16,grain=.012)
 sr.scene.quality('preview');sc.render.resolution_percentage=37
 dest=Path(__file__).resolve().parent.parent/'cmp'/'rail_study'
 dest.mkdir(exist_ok=True)
 for f in [2320,2340,2380,2400,2430,2452,2460,2474]:
  sc.frame_set(f);sc.render.filepath=str(dest/f'{f}.png')
  bpy.ops.render.render(write_still=True)
