import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
import sr

sc = bpy.context.scene
cam = sc.camera
for f in (2790, 2804):
    sc.frame_set(f)
    bpy.context.view_layer.update()
    print("=== frame", f)
    for o in sc.objects:
        if o.type != 'MESH':
            continue
        bb = [o.matrix_world @ __import__("mathutils").Vector(c) for c in o.bound_box]
        c = sum(bb, __import__("mathutils").Vector()) / 8
        px, py, d = sr.proj.project(cam, f, c)
        # bbox pixel extent
        xs, ys, ds = [], [], []
        for p in bb:
            x, y, dd = sr.proj.project(cam, f, p)
            xs.append(x); ys.append(y); ds.append(dd)
        if max(ds) < 0 or min(ds) > 0 and (px < -300 or px > 1580 or py < -300 or py > 864):
            continue
        print(f"  {o.name:18s} c=({px:7.0f},{py:6.0f}) d={d:6.1f}  x[{min(xs):6.0f},{max(xs):6.0f}] y[{min(ys):6.0f},{max(ys):6.0f}]")
