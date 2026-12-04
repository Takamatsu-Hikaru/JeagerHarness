import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr

import json
from pathlib import Path
from runpy import run_path

import bpy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
key = json.loads((HERE / "preview/oblique_camera.json").read_text())
frame = key["frame"]
sc = sr.scene.reset("ark_oblique_check", frame, frame)
sr.scene.quality("final")
sr.asset.load("ark_disc")
cam = sr.cam.make("3040 aligned sweep camera", lens=key["lens"])
sr.cam.set_keys(cam, [dict(f=frame, loc=key["loc"], rot=key["rot"])])
run_path(str(ROOT / "shots/l10_ark_reveal/build.py"))["lighting"](sc)
sc.frame_set(frame)
sc.render.filepath = str(HERE / "preview/render_3040.png")
from mathutils import Vector
bpy.context.view_layer.update()
ray = cam.matrix_world.to_quaternion() @ Vector((0,0,-1))
hit = sc.ray_cast(bpy.context.evaluated_depsgraph_get(), cam.matrix_world.translation, ray)
print("camera",cam.matrix_world.translation,cam.data.lens,"hit",hit[4],hit[1])
# This inspection camera is static.
sc.render.use_motion_blur = False
bpy.ops.render.render(write_still=True)
