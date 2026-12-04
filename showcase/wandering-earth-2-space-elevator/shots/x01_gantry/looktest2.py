"""Isolate why the frame is washed out: steam bloom vs look exposure."""
import os
import bpy
import sys

sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out", "test")
os.makedirs(OUT, exist_ok=True)
sc = bpy.context.scene
sc.render.resolution_x = 1280
sc.render.resolution_y = 564
sc.render.resolution_percentage = 100
sc.render.use_motion_blur = False
sc.eevee.taa_render_samples = 24
sc.frame_set(0)

steam = [o for o in sc.objects if o.name.startswith("steam_")]


def shot(name, look_over, hide_steam=False):
    for o in steam:
        o.hide_render = hide_steam
    kw = dict(LOOK)
    kw.update(look_over)
    sr.look.day(sc, sun_rot_deg=(44, 0, 34), **kw)
    sc.render.filepath = os.path.join(OUT, f"V_{name}.png")
    bpy.ops.render.render(write_still=True)
    print("[v] wrote", name)


LOOK = dict(key=7.0, haze=0.85, sky_strength=1.55, fog=0.0026,
            grade_strength=0.72, glow=0.60, vignette=0.17, grain=0.013, exposure=0.10,
            haze_rgb=(0.58, 0.66, 0.63))

shot("1_steamoff", {}, hide_steam=True)
shot("2_glow0", dict(glow=0.0))
shot("3_glow03", dict(glow=0.3, exposure=0.0))
shot("4_dim", dict(key=6.0, sky_strength=1.15, exposure=0.0, glow=0.3, haze=0.85))
shot("5_dim2", dict(key=6.0, sky_strength=1.15, exposure=0.0, glow=0.3, haze=0.55))
