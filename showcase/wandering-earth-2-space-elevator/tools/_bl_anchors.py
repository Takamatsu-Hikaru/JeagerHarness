"""Blender side of tools/anchors.py (do not call directly).
args after --: --frames 660,670 --out <json>  -> {"camera": name, "anchors": {name: {frame: [px, py, depth]}}}"""
import argparse
import json
import sys

import bpy

sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--frames", required=True)
ap.add_argument("--out", required=True)
a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
frames = [int(x) for x in a.frames.split(",") if x.strip()]
sc = bpy.context.scene
cam = sc.camera
if cam is None:
    raise RuntimeError("[sr] anchors: scene has no camera")
anchors = [o for o in sc.objects if o.name.startswith("anchor:")]
res = {"camera": cam.name, "anchors": {}}
for f in frames:
    sc.frame_set(f)
    pos = {o.name[len("anchor:"):]: o.matrix_world.translation.copy() for o in anchors}
    for n, p in pos.items():
        px = sr.proj.project(cam, f, p)
        res["anchors"].setdefault(n, {})[str(f)] = [round(px[0], 2), round(px[1], 2), round(px[2], 3)]
with open(a.out, "w") as fh:
    json.dump(res, fh, indent=1)
print(f"[sr] anchors: {len(anchors)} anchor empties projected at {len(frames)} frames through '{cam.name}'")
