import bpy, sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
from mathutils import Vector
sc = bpy.context.scene
sc.frame_set(0)
cam = sc.camera
dg = bpy.context.evaluated_depsgraph_get()
def first_hit(px, py):
    p = sr.proj.unproject(cam, 0, (px, py), 1.0)
    fwd = (cam.matrix_world.to_3x3() @ Vector((0,0,-1))).normalized()
    # direction from camera to that unprojected point
    d = (p - cam.matrix_world.translation).normalized()
    o = cam.matrix_world.translation
    hits=[]
    for _ in range(6):
        hit, loc, nor, idx, obj, mat = sc.ray_cast(dg, o, d)
        if not hit: break
        hits.append((obj.name, round((loc-o).length,1)))
        o = loc + d*0.02
    return hits
for py in (40, 100, 160, 200, 260, 320, 400, 480):
    row=[]
    for px in (100, 300, 500, 700, 900, 1100, 1250):
        h = first_hit(px, py)
        row.append(f'{px}:{h[0][0] if h else "-"}')
    print(f'y={py}: ' + ' | '.join(row))
print()
for nm in ('ped_bridge','far_wall','hangar_big','space_elev_module','boom_pylon','sev_hull','overhead_truss'):
    o = bpy.data.objects.get(nm)
    if o:
        bb=[o.matrix_world @ Vector(c) for c in o.bound_box]
        xs=[v.x for v in bb]; ys=[v.y for v in bb]; zs=[v.z for v in bb]
        print(nm, 'x', round(min(xs),1), round(max(xs),1), 'y', round(min(ys),1), round(max(ys),1), 'z', round(min(zs),1), round(max(zs),1))
