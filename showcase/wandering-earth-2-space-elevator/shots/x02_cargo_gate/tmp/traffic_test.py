import sys
from pathlib import Path
r=Path(r"D:/Craft/projects/shot-replica"); s=r/"shots/x02_cargo_gate"
sys.path[:0]=[str(r),str(s)]
import bpy,sr
from traffic_r2 import build_traffic
sc=bpy.context.scene
for ob in list(sc.objects):
    if ob.name.startswith(("truck","rack_","lift_","crew_","wcrew_","lcrew_","drum_","apron_patch","apron_band","apron_line","apron_cross","right_","left_")):
        ob.hide_render=True
ap=bpy.data.objects.get("apron")
if ap: ap.rotation_euler.x=-abs(ap.rotation_euler.x)
build_traffic(dict(cam=sc.camera,APRON_SLOPE=.0468,apron_z=lambda y:.1-.0468*(y-16.8)))
sr.scene.quality("preview")
for f in (54,94,122):
    sc.frame_set(f)
    sc.render.filepath=str(s/"tmp"/f"traffic_{f:04}.png")
    bpy.ops.render.render(write_still=True)
