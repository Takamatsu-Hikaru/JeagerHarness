"""l4_car01 - space elevator car 01: approach from above, orbit down its side, look up at the belly.

Frames 2130-2309. Built in car-local metres (car centred at the origin, long axis X,
+Y = detailed long side, roof +Z). Camera keys come from shots/l4_car01/cameras.json
(SfM model 0 for 2200-2309, hand descent for 2130-2199); see make_cameras.py.

    bash tools/bl.sh shots/l4_car01/build.py
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
from mathutils import Euler, Matrix, Vector

import sr

# ----------------------------------------------------------------------------- parameters
SHOT = "l4_car01"
HERE = r"D:\Craft\projects\shot-replica\shots\l4_car01"
SEED = 11
rnd = random.Random(SEED)

# sun: direction from the car towards the sun, car-local (mostly +X, high, some +Y)
SUN_DIR = (-0.90, 0.20, 0.38)
KEY, FILL, RIM = 7.0, 0.12, 0.14
EXPOSURE = -0.35
GLOW, VIGNETTE, GRAIN = 0.32, 0.30, 0.02

# guide cables (through the four corner sleeves, car-local x,y); radius m
GUIDE_R = 0.20
CABLE_Z0, CABLE_Z1 = -2600.0, 2600.0

# second car passed at 2185-2199 (foreground roof), car-local pose
CAR2_LOC = (75.0, -430.0, 62.0)  # foreground deck anchor (roof level)
CAR2_ROT = (0.0, 0.0, 96.0)

# big dark column that slides past on the left at 2170-2199
COL_LOC = (10.0, -260.0, -120.0)
COL_R, COL_H = 40.0, 1200.0

# background shaft wall (behind the car, +Y)
WALL_Y = 760.0

# moon-like light seen late (placed by unprojection at frame 2305)
MOON_PX, MOON_DEPTH, MOON_R = (1072, 233), 1300.0, 11.0

# ----------------------------------------------------------------------------- scene
sc = sr.scene.reset(SHOT)


root = sr.asset.load("car")


def mat(name, fallback="car_white"):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.get(fallback)
    return m


# ----------------------------------------------------------------------------- relabel 02 -> 01
def hide_objs(prefixes):
    for ob in bpy.context.scene.objects:
        base = ob.name.split(".")[0]
        if base in prefixes:
            ob.hide_render = True
            ob.hide_viewport = True


def decal(text, height, loc, rot, matname, font=None, sx=1.0, extrude=0.012):
    ob = sr.geo.label(text, height, loc=loc, rot=rot, mat=mat(matname),
                      font=font or r"C:\Windows\Fonts\bahnschrift.ttf", extrude=extrude)
    if sx != 1.0:
        for v in ob.data.vertices:
            v.co.x *= sx
    return ob


TILT = math.degrees(math.atan(0.6))
B = 16.0  # hull half width at the band (asset constant)


def slope_y(z):
    return B - 0.6 * (z - 6.0)


# pods: hide the built-in "02" marks and put "01" on all four pods
hide_objs({"pod_markings_A", "pod_markings_B", "pod_markings_C", "pod_markings_D"})
for (x, y, rotz) in ((36.8, 17.24, 180.0), (-36.8, 17.24, 180.0),
                     (-36.8, -17.24, 0.0), (36.8, -17.24, 0.0)):
    decal("01", 1.9, (x, y, 7.3), (90.0, 0.0, rotz), "car_ink",
          font=r"C:\Windows\Fonts\arialbd.ttf", sx=1.35)

# roof pad: cover the big "02" with a pad-coloured patch and paint "01"
sr.geo.box("pad_patch", (13.5, 8.5, 0.06), loc=(0.5, -1.5, 13.03), mat=mat("car_pad"))
decal("01", 6.5, (0.5, -7.4, 13.10), (0, 0, 0), "car_mark_white", sx=1.0)

# SEV plate on the +Y side: cover the text and re-letter
sr.geo.box("sev_patch", (5.2, 0.06, 1.5), loc=(13.6, 15.22, 2.0), mat=mat("car_plate_white"))
decal("SEV-01", 0.6, (13.6, 15.27, 2.05), (90.0, 0.0, 180.0), "car_ink",
      font=r"C:\Windows\Fonts\arialbd.ttf")

# upper band markings: rebuild UEG / 01 (the "02" would be wrong on this car)
hide_objs({"upper_band_markings_py", "upper_band_markings_ny"})
decal("UEG", 1.0, (14.8, slope_y(9.0) + 0.02, 9.0), (90.0 - TILT, 0.0, 180.0), "car_ink",
      font=r"C:\Windows\Fonts\arialbd.ttf", sx=1.45)
decal("01", 1.2, (-15.0, slope_y(9.05) + 0.02, 9.05), (90.0 - TILT, 0.0, 180.0), "car_ink",
      font=r"C:\Windows\Fonts\bahnschrift.ttf", sx=1.4)

# ----------------------------------------------------------------------------- roof additions
def roof_box(name, size, loc, matname, bevel=0.12, rot=(0, 0, 0)):
    return sr.geo.box(name, size, loc=loc, rot=rot, bevel=bevel, mat=mat(matname))


# raised dark equipment housing on the pad (the film's central roof box)
roof_box("roof_equip", (7.6, 9.6, 2.5), (-1.2, 4.8, 13.0 + 1.25), "car_metal_dark", bevel=0.18)
roof_box("roof_equip_top", (5.4, 7.2, 0.7), (-1.2, 4.8, 13.0 + 2.85), "car_pad", bevel=0.10)
# thin corner posts + top rail (the light cage seen from the approach)
for sx in (-1, 1):
    for sy in (-1, 1):
        sr.geo.tube(f"roof_post_{sx}{sy}", (-1.2 + sx * 3.4, 4.8 + sy * 4.2, 13.0 + 2.9),
                    (-1.2 + sx * 3.4, 4.8 + sy * 4.2, 13.0 + 5.2), 0.09, mat=mat("car_chrome"))
for (p0, p1) in (((-4.6, 0.6, 18.2), (2.2, 0.6, 18.2)), ((-4.6, 9.0, 18.2), (2.2, 9.0, 18.2)),
                 ((-4.6, 0.6, 18.2), (-4.6, 9.0, 18.2)), ((2.2, 0.6, 18.2), (2.2, 9.0, 18.2))):
    sr.geo.tube("roof_rail", p0, p1, 0.08, mat=mat("car_chrome"))
# dark hatch slabs and ribs on the pad
for (x, y, sxx, syy) in ((-9.0, -4.5, 4.2, 5.0), (7.6, -4.4, 3.6, 4.4), (7.8, 5.6, 3.0, 4.0)):
    sr.geo.box(f"pad_slab_{x}", (sxx, syy, 0.35), loc=(x, y, 13.2), bevel=0.05, mat=mat("car_metal_dark"))
    for k in range(5):
        sr.geo.box(f"pad_rib_{x}_{k}", (sxx * 0.86, 0.10, 0.12),
                   loc=(x, y - syy * 0.35 + k * syy * 0.17, 13.42), mat=mat("car_pad"))

# small detail greebles around the roof edge
for i in range(14):
    a = rnd.uniform(0, math.tau)
    rr = rnd.uniform(12.0, 15.5)
    sr.geo.box(f"roof_greb_{i}", (rnd.uniform(0.5, 1.6), rnd.uniform(0.5, 1.4), rnd.uniform(0.2, 0.6)),
               loc=(math.cos(a) * rr * 0.55, math.sin(a) * rr * 0.75 + 0.4, 13.3),
               rot=(0, 0, math.degrees(a)), mat=mat("car_grey"))

# the film's roof deck is dark almost to the pod edges: skin the white deck with a dark plate
sr.geo.box("roof_deck_dark", (49.0, 30.5, 0.30), loc=(0, 0, 11.25), bevel=0.15, mat=mat("car_pad"))

# semi-gloss deck skin: catches the sun as a broad glare sweeping the pad 2230-2262 (the film look)
_deck_gloss = sr.mat.paint("l4_deck_gloss", (0.055, 0.058, 0.06), rough=0.30, wear=0.1)
sr.geo.box("deck_gloss", (25.0, 13.0, 0.06), loc=(0.0, -2.0, 13.08), bevel=0.0, mat=_deck_gloss)

# ----------------------------------------------------------------------------- cables
CABLES = []
CABLE_MATS = {}
def cable_mat():
    if not CABLE_MATS:
        CABLE_MATS["lit"] = sr.mat.emit("l4_cable_lit", (0.42, 0.47, 0.48), 0.55)
        CABLE_MATS["dim"] = sr.mat.emit("l4_cable_dim", (0.16, 0.20, 0.21), 0.40)
        CABLE_MATS["warm"] = sr.mat.emit("l4_cable_warm", (0.55, 0.25, 0.20), 0.5)
    return CABLE_MATS


def cable(name, x, y, r, matname="car_chrome", z0=CABLE_Z0, z1=CABLE_Z1, verts=8):
    m = CABLE_MATS.get(matname) or mat(matname)
    ob = sr.geo.tube(name, (x, y, z0), (x, y, z1), r, verts=verts, mat=m)
    CABLES.append(ob)
    return ob


cable_mat()

# four guide cables through the corner sleeves
for i, (gx, gy) in enumerate(((27.2, 10.8), (-27.2, 10.8), (-27.2, -10.8), (27.2, -10.8))):
    cable(f"guide_{i}", gx, gy, GUIDE_R, "car_chrome", verts=10)

# background shaft cables (seeded, varied thickness; most read as thin bright lines)
for i in range(64):
    a = rnd.uniform(0, math.tau)
    rr = rnd.uniform(40.0, 460.0)
    x, y = math.cos(a) * rr, math.sin(a) * rr
    if abs(x) < 34 and abs(y) < 40:
        continue
    r = rnd.choice([0.07, 0.10, 0.15, 0.20, 0.30, 0.45, 0.65])
    m = rnd.choices(["lit", "dim", "warm", "car_chrome"], [5, 3, 1, 3])[0]
    cable(f"bgcable_{i}", x, y, r, m, z0=-2000.0, z1=2400.0)

# a regular row of cables along the far side of the shaft (the parallel comb in the film)
for i in range(14):
    cable(f"rowcable_{i}", -260 + i * 40, 300 + rnd.uniform(-15, 15), rnd.choice([0.18, 0.22, 0.28]),
          "lit", z0=-1600.0, z1=2200.0)

# cables very close to the descent (between camera and car) for parallax
for i in range(14):
    x = rnd.uniform(-380, 380)
    y = rnd.uniform(-640, -240)
    cable(f"nearcable_{i}", x, y, rnd.uniform(0.18, 0.5), rnd.choice(["lit", "dim", "car_chrome"]),
          z0=-400.0, z1=1800.0)

# ----------------------------------------------------------------------------- foreground deck (the car skimmed at 2185-2199)
# full car asset not needed at this distance and blur: a deck card with a white rim, a dark pad
# and a few hatch slabs reads exactly like the film's motion-blurred roof edge.
deck_c = Vector((CAR2_LOC[0], CAR2_LOC[1], 62.0))
deck_objs = [sr.geo.box("deck_rim", (150.0, 96.0, 1.6), loc=deck_c, bevel=0.4, mat=mat("car_plate_white")),
             sr.geo.box("deck_pad", (128.0, 74.0, 0.5), loc=deck_c + Vector((0, 0, 0.9)), bevel=0.2,
                        mat=mat("car_pad"))]
for i in range(4):
    deck_objs.append(sr.geo.box(f"deck_slab_{i}", (26.0, 14.0, 1.4),
                                loc=deck_c + Vector((-40 + i * 30, -18 + (i % 2) * 24, 1.3)),
                                rot=(0, 0, 8.0 * (i - 1)), mat=mat("car_metal_dark")))
for i in range(4):
    gx, gy = ((27.2, 10.8), (-27.2, 10.8), (-27.2, -10.8), (27.2, -10.8))[i]
    deck_objs.append(cable(f"guide02_{i}", deck_c.x + gx, deck_c.y + gy, GUIDE_R, "car_chrome", verts=10))
# the deck belongs to the car passed at 2185-2200 only: hide it afterwards
for ob in deck_objs:
    ob.hide_render = False
    ob.keyframe_insert("hide_render", frame=2130)
    ob.keyframe_insert("hide_render", frame=2201)
    ob.hide_render = True
    ob.keyframe_insert("hide_render", frame=2202)
    for fc in ob.animation_data.action.fcurves:
        if fc.data_path == "hide_render":
            for kp in fc.keyframe_points:
                kp.interpolation = 'CONSTANT'

# ----------------------------------------------------------------------------- big dark column
col = sr.geo.cyl("column", COL_R, COL_H, loc=COL_LOC, verts=48, bevel=1.0, mat=mat("car_pad"))
for i in range(16):
    a = math.radians(i * 22.5)
    sr.geo.box(f"col_rib_{i}", (3.0, 1.4, COL_H * 0.98),
               loc=(COL_LOC[0] + math.cos(a) * (COL_R + 0.4), COL_LOC[1] + math.sin(a) * (COL_R + 0.4),
                    COL_LOC[2] + COL_H * 0.5),
               rot=(0, 0, math.degrees(a) + 90.0), mat=mat("car_grey"))

# ----------------------------------------------------------------------------- background shaft structure
wall_mat = sr.mat.paint("l4_wall_dark", (0.012, 0.016, 0.017), rough=0.8, wear=0.3)
wall_mat2 = sr.mat.hull_grey("l4_wall_grey", value=0.055, wear=0.7)
for i in range(9):
    x = -320 + i * 80
    h = rnd.uniform(90, 180)
    z = rnd.uniform(-40, 120)
    sr.geo.box(f"wall_panel_{i}", (74.0, 22.0, h),
               loc=(x, WALL_Y + rnd.uniform(-40, 40), z), bevel=0.5,
               mat=wall_mat2 if i % 3 == 0 else wall_mat)
    for k in range(4):
        sr.geo.box(f"wall_strip_{i}_{k}", (70.0, 1.0, 2.2),
                   loc=(x, WALL_Y - 11.5, z - h / 2 + 20 + k * h / 4.5), mat=mat("car_pad"))
# a distant lit stack (pale blocks above the car early in the orbit)
for i in range(6):
    sr.geo.box(f"stack_{i}", (rnd.uniform(30, 55), rnd.uniform(20, 40), rnd.uniform(15, 30)),
               loc=(rnd.uniform(-80, 120), WALL_Y + rnd.uniform(60, 160), -60 + i * 42),
               mat=mat("car_plate_white"))
# emissive strip lights in the shaft
for i in range(3):
    em = sr.mat.emit(f"shaft_lamp_{i}", (0.85, 0.9, 0.95), 2.0)
    sr.geo.box(f"shaft_lamp_box_{i}", (2.0, 2.0, 60.0),
               loc=(-260 + i * 300, WALL_Y - 20.0, rnd.uniform(-40, 80)), mat=em)
# faint pool of light on the wall to suggest the lit shaft beyond
wall_light = sr.light.area("wall_fill", (0, WALL_Y - 260, 40), (0, WALL_Y, 40), 220.0, 12000.0,
                           rgb=(0.72, 0.82, 0.86))

# ----------------------------------------------------------------------------- lighting
sun_dir = Vector(SUN_DIR).normalized()
sun_rot = tuple(math.degrees(a) for a in sun_dir.to_track_quat('Z', 'Y').to_euler('XYZ'))
sr.look.space(sc, sun_rot_deg=sun_rot, key=KEY, fill=FILL, rim=RIM,
              glow=GLOW, vignette=VIGNETTE, grain=GRAIN, exposure=EXPOSURE)
sr.comp.setup(sc, glow=GLOW, grade="teal_dark", vignette=VIGNETTE, grain=GRAIN,
              exposure=EXPOSURE, saturation=0.86)
# film blacks are lifted (haze in the shaft): soften the high-contrast crush and lift the shadows
sc.view_settings.look = 'AgX - Base Contrast'
_cb = sc.node_tree.nodes.get("grade_teal_dark")
if _cb is not None:
    _cb.inputs["Color Lift"].default_value = (1.045, 1.055, 1.06, 1.0)

# ----------------------------------------------------------------------------- camera
cam = sr.cam.make("cam", lens=52.45, sensor=36.0)
keys = json.load(open(os.path.join(HERE, "cameras.json")))
sr.cam.set_keys(cam, keys)
sr.cam.shake(cam, 2186, 2202, amp_loc=0.5, amp_rot_deg=0.25, freq=7.0, seed=5)
sr.cam.shake(cam, 2130, 2185, amp_loc=0.25, amp_rot_deg=0.10, freq=4.0, seed=2)

# cool fill under the car for the final look-up (shaft glow below)
under = sr.light.area("under_fill", (-20.0, 120.0, -120.0), (0, 0, -10), 180.0, 0.0,
                      rgb=(0.55, 0.72, 0.78))
under.data.energy = 0.0
under.data.keyframe_insert("energy", frame=2270)
under.data.energy = 60000.0
under.data.keyframe_insert("energy", frame=2295)
under.data.energy = 60000.0
under.data.keyframe_insert("energy", frame=2309)

# moon-like dot, placed on the camera ray at 2305
sc.frame_set(2305)
moon_pos = sr.proj.unproject(cam, 2305, MOON_PX, MOON_DEPTH)
bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=MOON_R, location=moon_pos)
moon = bpy.context.object
moon.name = "moon_dot"
moon.data.materials.append(sr.mat.emit("moon_emit", (0.92, 0.95, 1.0), 30.0))

# exposure fade into the stitch at the end
sc.view_settings.exposure = EXPOSURE
sc.keyframe_insert("view_settings.exposure", frame=2301)
sc.view_settings.exposure = EXPOSURE - 1.6
sc.keyframe_insert("view_settings.exposure", frame=2309)
sc.view_settings.exposure = EXPOSURE

# ----------------------------------------------------------------------------- save
sr.scene.save(os.path.join(HERE, "scene.blend"))
print("l4_car01: built", len(bpy.context.scene.objects), "objects")
