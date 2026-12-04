"""Blender side of tools/asset_preview.py (do not call directly).
args after --: --asset NAME --out DIR   -> DIR/view_<name>.png + DIR/views.json"""
import argparse
import json
import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--asset", required=True)
ap.add_argument("--out", required=True)
a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
os.makedirs(a.out, exist_ok=True)

sc = sr.scene.reset("_asset_preview", 1, 1)
sr.scene.quality("final")
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 640, 360, 100
sc.eevee.taa_render_samples = 32
sc.render.use_motion_blur = False
root = sr.asset.load(a.asset)
bpy.context.view_layer.update()

mn = Vector((1e30,) * 3)
mx = Vector((-1e30,) * 3)
n = 0
for o in sc.objects:
    if o.type in {'MESH', 'CURVE', 'FONT', 'SURFACE', 'META'}:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            mn = Vector(map(min, mn, w))
            mx = Vector(map(max, mx, w))
            n += 1
if n == 0:
    raise RuntimeError(f"[sr] asset_preview: asset '{a.asset}' has no geometry")
ctr = (mn + mx) / 2
size = mx - mn
R = max(size.length / 2, 1e-3)

# neutral three-light rig scaled to the bounding sphere (key / fill / rim), plus dim ambient
d = 4.0 * R
def light(name, direction, power, size_f):
    p = ctr + Vector(direction).normalized() * d
    sr.light.area(name, p, ctr, size_f * R, power * d * d)
light("key", (-1.0, -1.2, 1.1), 30.0, 1.2)
light("fill", (1.3, -0.6, 0.2), 8.0, 2.0)
light("rim", (0.4, 1.3, 0.9), 25.0, 1.0)
sc.world.color = (0.02, 0.02, 0.022)

cam = sr.cam.make("cam", lens=50)
cam.data.clip_start = max(0.01, R * 0.01)
cam.data.clip_end = R * 50
vfov = 2 * math.atan((36.0 * 360 / 640) / 2 / 50.0)
dist = R / math.sin(vfov / 2) * 1.08
views = [
    ("front (-Y)", (0, -1, 0)), ("back (+Y)", (0, 1, 0)),
    ("left (-X)", (-1, 0, 0)), ("right (+X)", (1, 0, 0)),
    ("top (+Z)", (0, 0, 1)), ("bottom (-Z)", (0, 0, -1)),
    ("3/4 front-left", (-1, -1, 0.7)), ("3/4 back-right", (1, 1, 0.7)),
]
sr.comp.setup(sc, glow=0.2, grade="neutral", vignette=0.0, grain=0.0)
files = []
for i, (label, v) in enumerate(views):
    p = ctr + Vector(v).normalized() * dist
    up = (0, 1, 0) if abs(v[2]) > 0.99 else (0, 0, 1)
    sr.cam.set_keys(cam, [{"f": 1, "loc": list(p), "look": list(ctr), "up": up}])
    fn = os.path.join(a.out, f"view_{i}.png")
    sc.render.filepath = fn
    bpy.ops.render.render(write_still=True)
    files.append({"label": label, "file": fn})
with open(os.path.join(a.out, "views.json"), "w") as f:
    json.dump({"asset": a.asset, "bbox_min": list(mn), "bbox_max": list(mx), "size": list(size),
               "views": files}, f, indent=1)
print(f"[sr] asset_preview rendered {len(files)} views of '{a.asset}', size {tuple(round(x, 3) for x in size)} m")
