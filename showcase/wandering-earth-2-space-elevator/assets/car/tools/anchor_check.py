"""Project the asset's anchor:car.* empties through the matched-view cameras and compare with LINES.json.
run: bash tools/bl.sh assets/car/tools/anchor_check.py
writes assets/car/preview/anchors.json and assets/car/lines/check_<frame>.jpg is drawn by tile step (venv)."""
import json
import os
import re
import sys

sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy  # noqa: E402
from bpy_extras.object_utils import world_to_camera_view  # noqa: E402

import sr  # noqa: E402

H = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L = json.load(open(os.path.join(H, "LINES.json")))
sc = sr.scene.reset("car_anchor", f0=0, f1=3321)
sr.asset.load("car")
bpy.context.view_layer.update()
anchors = {}
for o in sc.objects:
    m = re.match(r"anchor:car\.(.+?)(\.\d{3})?$", o.name)
    if m:
        anchors[m.group(1)] = o
cam = sr.cam.make("cam", sensor=36.0)
keys = json.load(open(os.path.join(H, "sfm", "hull_keys_car.json")))
res = {}
for fs, d in L["frames"].items():
    f = int(fs)
    p = os.path.join(H, "sfm", f"cam_{f}.json")
    if os.path.isfile(p):
        c = json.load(open(p))
        sr.cam.set_keys(cam, [{"f": f, "loc": c["loc"], "rot": c["rot"], "lens": c["lens"]}])
    else:
        sr.cam.set_keys(cam, keys)
    sc.frame_set(f)
    bpy.context.view_layer.update()
    rows = {}
    for n, (u, v) in d["anchors"].items():
        if n not in anchors:
            rows[n] = None
            continue
        q = world_to_camera_view(sc, cam, anchors[n].matrix_world.translation)
        x, y = q.x * 1280, (1 - q.y) * 564
        rows[n] = {"ref": [u, v], "proj": [round(x, 1), round(y, 1)], "err_px": round(((x - u) ** 2 + (y - v) ** 2) ** 0.5, 1)}
    errs = [r["err_px"] for r in rows.values() if r]
    res[fs] = {"anchors": rows, "max": max(errs), "mean": round(sum(errs) / len(errs), 1),
               "within10": sum(e <= 10 for e in errs), "within25": sum(e <= 25 for e in errs), "n": len(errs)}
    print(f"[anchors] frame {fs}: n={len(errs)} mean={res[fs]['mean']} max={res[fs]['max']} "
          f"<=10px {res[fs]['within10']} <=25px {res[fs]['within25']}")
res["_3d"] = {n: [round(v, 4) for v in o.matrix_world.translation] for n, o in anchors.items()}
json.dump(res, open(os.path.join(H, "preview", "anchors.json"), "w"), indent=1)
