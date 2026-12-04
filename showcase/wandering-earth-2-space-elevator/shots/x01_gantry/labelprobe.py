import bpy, sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
sc=bpy.context.scene; sc.frame_set(0); cam=sc.camera
for o in sc.objects:
    if o.name.startswith('label_'):
        bb=[o.matrix_world @ __import__('mathutils').Vector(c) for c in o.bound_box]
        pts=[sr.proj.project(cam,0,tuple(v)) for v in bb]
        xs=[p[0] for p in pts if p[2]>0]; ys=[p[1] for p in pts if p[2]>0]
        print(o.name, 'loc', tuple(round(v,2) for v in o.location), 'screen x', round(min(xs)), round(max(xs)), 'y', round(min(ys)), round(max(ys)), 'depth', round(pts[0][2],1))
