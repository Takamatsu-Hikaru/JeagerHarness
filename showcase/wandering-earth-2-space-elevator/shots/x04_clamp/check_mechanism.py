"""Read back the rig, including jaw/crosspin contact, against independent in-between frames."""
import json
import math
import sys
from pathlib import Path
sys.path.insert(0,r"D:\Craft\projects\shot-replica")
import sr
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE=Path(__file__).resolve().parent
sc=bpy.context.scene
root=next(o for o in sc.objects if o.name=="Docking gripper")
g={o["joint"]:o for o in root.children_recursive if "joint" in o}
def piece(prefix):
    return next(o for o in root.children_recursive if o.name.startswith(prefix))

def geometry(obj):
    ev=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=ev.to_mesh()
    verts=[ev.matrix_world @ v.co for v in mesh.vertices]
    tree=BVHTree.FromPolygons(verts,[p.vertices[:] for p in mesh.polygons])
    ev.to_mesh_clear()
    return tree,verts

pin=piece("Working crosspin")
fork=piece("Drop fork saddle")
wrist=bpy.data.objects["anchor:wrist"]
hold={300:197,304:258,306:307,310:346,314:340,317:340,323:342}
distances={}
checks=[]
other_contacts={}
held={}
for f in range(sc.frame_start,sc.frame_end+1):
    sc.frame_set(f)
    def pos(ob): return ob.matrix_world.translation
    for name,ob,other in [("heel-pickup",g["chord"],g["pickup"]),("eye-pickup",g["rod"],g["pickup"]),
             ("wrist-upper",wrist,g["guide"]),("wrist-eye",wrist,g["rod"]),("wrist-heel",wrist,g["chord"])]:
        distances.setdefault(name,[]).append((pos(ob)-pos(other)).length)
    a,av=geometry(pin); b,bv=geometry(fork)
    separated=not a.overlap(b)
    clearance=min([a.find_nearest(v)[3] for v in bv]+[b.find_nearest(v)[3] for v in av])
    checks.append((f,separated,clearance if separated else 0.))
    for part in ("Inset jaw journal","Journal thrust ring","Journal nose split collar","Locking tongue upper land"):
        other,_=geometry(piece(part))
        if a.overlap(other):
            other_contacts.setdefault(part,[]).append(f)
    if f in hold:
        px=sr.proj.project(sc.camera,f,pos(wrist))
        held[f]=round(float(px[1]-hold[f]),2)
result={
    "rigid_spans_m":{k:[round(min(v),6),round(max(v),6)] for k,v in distances.items()},
    "crosspin_fork_surface_intersection_frames":[f for f,clear,d in checks if not clear],
    "crosspin_journal_or_tongue_intersections":other_contacts,
    "crosspin_fork_surface_gap_m":{f:round(d,4) for f,_,d in checks if f in (296,305,311,318,330,340)},
    "held_out_wrist_y_residual_px":held,
}
(HERE/"cmp"/"mechanism_check.json").write_text(json.dumps(result,indent=2))
print(json.dumps(result,indent=2))

