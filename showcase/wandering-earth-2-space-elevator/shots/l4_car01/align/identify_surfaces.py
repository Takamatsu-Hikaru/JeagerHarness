"""Identify visible surfaces at the late-frame discrepancies using evaluated geometry."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import bpy, sr
from mathutils import Vector
sc=bpy.context.scene
sc.frame_set(2300)
dg=bpy.context.evaluated_depsgraph_get()
cam=sc.camera
def surface(x,y):
    at=sr.proj.unproject(cam,2300,(x,y),12)
    origin=cam.matrix_world.translation
    direction=(at-origin).normalized()
    for i in range(8):
        hit,pos,n,idx,ob,mx=sc.ray_cast(dg,origin,direction)
        if not hit: return '-'
        if 'wisp' not in ob.name.lower() and not ob.hide_render:
            slots=ob.material_slots
            mat=slots[ob.evaluated_get(dg).data.polygons[idx].material_index].name if len(slots) else '-'
            return (ob.name,mat)
        origin=pos+.01*direction
for xy in [(348,256),(389,315),(423,342),(500,330),(1151,303),(718,298),(839,312),(890,237),(404,75),(450,57),(1210,113)]:
 print(xy,surface(*xy))
