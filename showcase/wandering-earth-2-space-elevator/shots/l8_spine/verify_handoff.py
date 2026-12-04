"""Project the transferred bearing, camera and pylon coordinates on the two handoff frames."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import bpy,sr
from mathutils import Vector
sc=bpy.context.scene
for f in (2805,2984):
    sc.frame_set(f)
    for pref in (("A7 bearing registration","A7 dock solve","anchor:chain.bore","Shared top","Shared Near transit","Opening bearing") if f==2805 else ("Sweep undercroft source camera","Sweep undercroft registration","Shared undercroft deep pylon","Shared pylon stepped skirt")):
        o=next((ob for ob in sc.objects if ob.name.startswith(pref)),None)
        if o:
            print(o.name,"world",tuple(round(k,3) for k in o.matrix_world.translation),"scale",tuple(round(k,3) for k in o.matrix_world.to_scale()),"projection",sr.proj.project(sc.camera,f,o.matrix_world.translation),"hidden",o.hide_render)
            if o.type=="MESH":
                print([tuple(round(v,1) for v in sr.proj.project(sc.camera,f,o.matrix_world@Vector(co))) for co in (o.bound_box[0],o.bound_box[6])])
