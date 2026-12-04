"""Lighting A/B on the built scene: reload look with different params, render 1280x564.
usage: bash tools/bl.sh --blend shots/x01_gantry/scene.blend shots/x01_gantry/lightgrid.py"""
import os
import bpy
import sys

sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out", "test")
os.makedirs(OUT, exist_ok=True)

sc = bpy.context.scene
for n in ("front_fill", "steam_sun"):
    o = bpy.data.objects.get(n)
    if o:
        bpy.data.objects.remove(o, do_unlink=True)

sc.render.resolution_x = 1280
sc.render.resolution_y = 564
sc.render.resolution_percentage = 100
sc.render.use_motion_blur = False
sc.eevee.taa_render_samples = 16

VARIANTS = [
    # name, key, haze, sky, fog, exposure, glow
    ("A_old", 7.2, 0.90, 1.70, 0.0020, 0.10, 0.55),
    ("B", 6.0, 0.55, 0.45, 0.0012, 0.00, 0.45),
    ("C", 5.0, 0.40, 0.30, 0.0008, 0.00, 0.40),
    ("D", 4.5, 0.50, 0.22, 0.0006, -0.10, 0.40),
    ("E", 5.5, 0.65, 0.35, 0.0010, -0.05, 0.45),
]
sc.frame_set(0)
for name, key, haze, sky, fog, exp, glow in VARIANTS:
    sr.look.day(sc, sun_rot_deg=(44, 0, 34), key=key, haze=haze, sky_strength=sky,
                fog=fog, exposure=exp, glow=glow, vignette=0.18, grain=0.012,
                grade_strength=1.0)
    sc.render.filepath = os.path.join(OUT, f"LT_{name}.png")
    bpy.ops.render.render(write_still=True)
    print("[lt] wrote", name)
