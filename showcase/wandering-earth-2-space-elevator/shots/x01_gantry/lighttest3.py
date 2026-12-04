"""Lighting test: low sky + volume-free surface fills, so the steam gets directional shading."""
import os
import math
import bpy
import sys
from mathutils import Vector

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
sc.eevee.taa_render_samples = 32
sc.frame_set(0)
from sr.util import look_quat, link


def add_sun(name, direction, energy, rgb=(1, 0.98, 0.94), angle=20, volume=0.0,
            diffuse=1.0, spec=0.3, shadow=False):
    d = bpy.data.lights.new(name, 'SUN')
    d.energy = energy
    d.angle = math.radians(angle)
    d.color = rgb
    d.volume_factor = volume
    d.diffuse_factor = diffuse
    d.specular_factor = spec
    d.use_shadow = shadow
    o = bpy.data.objects.new(name, d)
    o.rotation_mode = 'QUATERNION'
    o.rotation_quaternion = look_quat((0, 0, 0), Vector(direction))
    link(o)
    return o


def shot(name, sky, key, fill1, fill2, exposure=0.10, glow=0.40, keyvol=0.5):
    sr.look.day(sc, sun_rot_deg=(44, 0, 34), key=key, haze=0.85, sky_strength=sky,
                fog=0.0018, grade_strength=0.82, glow=glow, vignette=0.17, grain=0.013,
                exposure=exposure, haze_rgb=(0.60, 0.68, 0.65))
    ls = bpy.data.objects.get("look_sun")
    if ls:
        ls.data.volume_factor = keyvol
    for n in ("tst_f1", "tst_f2"):
        o = bpy.data.objects.get(n)
        if o:
            ld = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if ld.users == 0:
                bpy.data.lights.remove(ld)
    add_sun("tst_f1", (0.10, 0.90, -0.35), fill1)
    add_sun("tst_f2", (-0.15, 0.55, -0.85), fill2)
    sc.render.filepath = os.path.join(OUT, f"W_{name}.png")
    bpy.ops.render.render(write_still=True)
    print("[w] wrote", name)


shot("1", 0.45, 8.2, 3.2, 1.6)
shot("2", 0.30, 9.0, 3.8, 1.8)
shot("3", 0.60, 7.5, 2.8, 1.4)
shot("4", 0.30, 9.0, 3.8, 1.8, glow=0.2)
