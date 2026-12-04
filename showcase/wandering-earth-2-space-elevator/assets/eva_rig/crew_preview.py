import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
from pathlib import Path
import bpy
from mathutils import Vector
from assets.eva_rig.crew import crew

HERE = Path(__file__).resolve().parent
scene = sr.scene.reset()
sr.scene.quality("preview")
scene.render.resolution_x = 540
scene.render.resolution_y = 540
scene.render.resolution_percentage = 100
cam = sr.cam.make(lens=56)
sr.cam.set_keys(cam,[dict(f=1,loc=(1.0,-5.08,.60),look=(-.44,-.22,1.04))])
sr.look.space(scene,(39,-32,-22),key=5,fill=.18)
objs=crew("crew inspection",(0,0,0),(0,0,1),(0,-1,0),1.90)
for o in objs:
    bounds=[o.matrix_world @ Vector(v) for v in o.bound_box]
    print("COMPONENT",o.name,len(o.data.polygons),[tuple(round(fn(v[a] for v in bounds),3) for a in range(3)) for fn in (min,max)])
print("TEXTURES",[(n.image.name, bool(n.image.packed_file),n.image.filepath) for n in objs[0].data.materials[0].node_tree.nodes if n.type=="TEX_IMAGE"])
path=HERE/"preview"/"crew_close.png"
path.parent.mkdir(exist_ok=True)
scene.render.filepath=str(path)
bpy.ops.render.render(write_still=True)
sr.cam.set_keys(cam,[dict(f=1,loc=(4.6,-2.2,.72),look=(-.11,-.38,1.02))])
scene.frame_set(1)
scene.render.filepath=str(path.with_name("crew_side.png"))
bpy.ops.render.render(write_still=True)
sr.cam.set_keys(cam,[dict(f=1,loc=(.4,-1.45,-2.9),look=(0,.01,.42))])
scene.frame_set(1)
scene.render.filepath=str(path.with_name("crew_underside.png"))
bpy.ops.render.render(write_still=True)
for obj in objs:
    obj.hide_render=True
crew("following crew inspection",(0,0,0),(0,0,1),(0,-1,0),1.90,1)
sr.cam.set_keys(cam,[dict(f=1,loc=(4.6,-2.2,.72),look=(-.11,-.38,1.02))])
scene.frame_set(1)
scene.render.filepath=str(path.with_name("crew_follow.png"))
bpy.ops.render.render(write_still=True)
