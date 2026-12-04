import bpy, sys
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
sc = bpy.context.scene
cam = sc.camera
print("SCENE", sc.name, "frames", sc.frame_start, sc.frame_end, "lens", cam.data.lens,
      "cam", tuple(round(v, 3) for v in cam.location))
# screen objects named screen_*
objs = [o for o in bpy.data.objects if o.name.startswith("screen_")]
for f in (int(sc.frame_start), (int(sc.frame_start) + int(sc.frame_end)) // 2, int(sc.frame_end)):
    sc.frame_set(f)
    vis = [o for o in objs if not o.hide_render]
    if not vis:
        print(f, "no visible screen"); continue
    o = vis[0]
    mw = o.matrix_world
    loc, rot, scl = mw.decompose()
    # local size from mesh bounds
    xs = [v.co.x for v in o.data.vertices]; ys = [v.co.y for v in o.data.vertices]
    zs = [v.co.z for v in o.data.vertices]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    pts = []
    for name, p in [("TL", (x0, y1, max(zs))), ("TR", (x1, y1, max(zs))),
                    ("BR", (x1, y0, max(zs))), ("BL", (x0, y0, max(zs)))]:
        v = world_to_camera_view(sc, cam, mw @ Vector(p))
        pts.append((name, round(v.x * 1280, 1), round((1 - v.y) * 564, 1)))
    print(f, o.name, " ".join(f"{n}({x},{y})" for n, x, y in pts))
