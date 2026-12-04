"""l6_cargo — round 2: cargo transfer area long take, frames 2475-2609.

Round 2 uses the solved SFM camera (shots/l6_cargo/sfm) and builds all geometry in the
module-local frame fitted to the SFM point cloud (sfm/frame.json): X = module long axis
(towards the near/right end), Y = width (near side +Y), Z = up, roof top at Z=0.

    bash tools/bl.sh shots/l6_cargo/build.py

All tunable numbers are in the PARAMETERS block.
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
import numpy as np
from mathutils import Matrix, Vector

import sr
from tools.sfm_scaffold import load as sfm_load

# ----------------------------------------------------------------------------- parameters
SHOT = "l6_cargo"
SEED = 7
rnd = random.Random(SEED)
HERE = r"D:\Craft\projects\shot-replica\shots\l6_cargo"

# module in the solved frame (metres; 1 unit ~ 0.8 m of film space)
L0, L1 = -262.0, 66.0          # far end .. near end
W0, W1 = -24.0, 12.0           # roof far edge .. roof near edge
Z0 = -40.0                     # hull bottom
GRID_L0, GRID_L1 = -260.0, 44.0
GRID_W0, GRID_W1 = -22.0, 10.0

# far vertical drum
CYL_L, CYL_W = -288.0, 10.0
CYL_R, CYL_Z0, CYL_Z1 = 25.0, -20.0, 88.0

# gold solar wing under the far half of the module
WING_LOC = (-158.0, 36.0, -34.0)
WING_SIZE = (195.0, 66.0)
WING_ROT = (-24.0, 0.0, 6.0)

# sun: light travels this way in module-local coords (from -X +Y high: roof lit, near side dark)
SUN_SHINE_LOCAL = (-0.28, 0.68, -0.66)
KEY, FILL, RIM = 5.0, 0.035, 0.06
EXPOSURE = -0.95
GLOW, VIGNETTE, GRAIN = 0.34, 0.34, 0.02

# close-up bay (2475-2495): objects in module-local metres
CAM0 = (82.7, -3.5, -2.6)      # local camera position at 2475 (sanity reference)

# ----------------------------------------------------------------------------- scene
sc = sr.scene.reset(SHOT)
M = sr.kit.mats()

M["body"] = sr.mat.hull_grey("l6_body", value=0.105, wear=0.75)
M["body2"] = sr.mat.hull_grey("l6_body2", value=0.20, wear=0.65)
M["panel_dark"] = sr.mat.paint("l6_panel_dark", (0.055, 0.065, 0.068), rough=0.55, wear=0.35)
M["suit"] = sr.mat.paint("l6_suit", (0.60, 0.62, 0.60), rough=0.55, wear=0.25)
M["redline"] = sr.mat.paint("l6_redline", (0.42, 0.035, 0.02), rough=0.5, wear=0.2)
M["wall"] = sr.mat.hull_grey("l6_wall", value=0.24, wear=0.8)
M["wall2"] = sr.mat.hull_grey("l6_wall2", value=0.34, wear=0.7)
M["cylmetal"] = sr.mat.paint("l6_cylmetal", (0.115, 0.13, 0.135), rough=0.62, wear=0.4)
M["cyllid"] = sr.mat.emit("l6_cyllid", (0.020, 0.024, 0.026), 1.0)
try:
    _bs = M["cyllid"].node_tree.nodes["Principled BSDF"]
    _bs.inputs["Specular IOR Level"].default_value = 0.05
except Exception:
    pass
M["cylband"] = sr.mat.paint("l6_cylband", (0.13, 0.145, 0.15), rough=0.5, wear=0.3)
M["lit"] = sr.mat.emit("l6_lit", (1.0, 0.82, 0.58), 3.0)
M["steam"] = sr.mat.emit("l6_steammat", (0.55, 0.62, 0.66), 0.5)
M["green"] = sr.mat.paint("l6_green", (0.04, 0.13, 0.07), rough=0.55, wear=0.2)

FRAME = json.loads(open(os.path.join(HERE, "sfm", "frame.json"), encoding="utf-8").read())
C0 = Vector(FRAME["origin"])
AX = Vector(FRAME["x_axis"]).normalized()
AY = Vector(FRAME["y_axis"]).normalized()
AZ = Vector(FRAME["z_axis"]).normalized()

RIG = bpy.data.objects.new("l6_world", None)
bpy.context.scene.collection.objects.link(RIG)
RIG.matrix_world = Matrix((
    (AX.x, AY.x, AZ.x, C0.x),
    (AX.y, AY.y, AZ.y, C0.y),
    (AX.z, AY.z, AZ.z, C0.z),
    (0.0, 0.0, 0.0, 1.0),
))


def at(ob):
    """Parent an object built in module-local coordinates to the world rig."""
    ob.parent = RIG
    ob.matrix_parent_inverse = Matrix.Identity(4)
    return ob


# ----------------------------------------------------------------------------- helpers
def sphere(name, radius, loc, mat, segs=16, rings=10):
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=float(radius))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    bpy.context.collection.objects.link(ob)
    if mat:
        me.materials.append(mat)
    return ob


def bar(name, p0, p1, w, h, mat):
    from mathutils import Vector as V
    a, b = V(p0), V(p1)
    d = b - a
    ob = sr.geo.box(name, (d.length, w, h), loc=tuple((a + b) / 2), mat=mat)
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = d.to_track_quat('X', 'Z')
    return ob


def tube_l(name, p0, p1, r, mat, verts=10):
    return sr.geo.tube(name, p0, p1, r, verts=verts, mat=mat)


def hide_until(objs, frame):
    for ob in objs:
        ob.hide_render = True
        ob.keyframe_insert("hide_render", frame=2475)
        ob.keyframe_insert("hide_render", frame=frame - 1)
        ob.hide_render = False
        ob.keyframe_insert("hide_render", frame=frame)
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                if fc.data_path == "hide_render":
                    for kp in fc.keyframe_points:
                        kp.interpolation = 'CONSTANT'


def hide_after(objs, frame):
    for ob in objs:
        ob.hide_render = False
        ob.keyframe_insert("hide_render", frame=frame - 2)
        ob.hide_render = True
        ob.keyframe_insert("hide_render", frame=frame)
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                if fc.data_path == "hide_render":
                    for kp in fc.keyframe_points:
                        kp.interpolation = 'CONSTANT'


# ----------------------------------------------------------------------------- module
def build_module():
    xmid = (L0 + L1) / 2.0
    wmid = (W0 + W1) / 2.0
    at(sr.geo.box("mod_core", (L1 - L0, W1 - W0, -Z0), loc=(xmid, wmid, Z0 / 2.0),
                  bevel=0.6, mat=M["body"]))
    # keel / underside spine
    at(sr.geo.box("mod_keel", (L1 - L0, 12.0, 4.0), loc=(xmid, wmid - 2.0, Z0 - 1.2), mat=M["panel_dark"]))
    at(sr.geo.box("mod_keel2", (L1 - L0, 5.0, 2.5), loc=(xmid, wmid + 5.0, Z0 + 1.0), mat=M["body2"]))

    # roof panel grid (kit) over the long body
    gx = (GRID_L0 + GRID_L1) / 2.0
    gw = (GRID_W0 + GRID_W1) / 2.0
    grid = sr.kit.panel_roof((GRID_L1 - GRID_L0, GRID_W1 - GRID_W0), 30, 4, seed=22,
                             name="roof_grid", loc=(gx, gw, 0.0))
    silver = sr.mat.paint("l6_roof_silver", (0.46, 0.50, 0.51), rough=0.38, wear=0.22)
    for slot in grid.material_slots:
        if slot.material and slot.material.name == "kit_hull":
            slot.material = silver
    at(grid)
    # dark roof borders and the strip in front of the superstructure
    at(sr.geo.box("roof_border_far", (L1 - L0, 2.4, 0.7), loc=(xmid, GRID_W0 - 1.1, 0.05), mat=M["panel_dark"]))
    at(sr.geo.box("roof_border_near", (L1 - L0, 2.4, 0.7), loc=(xmid, GRID_W1 + 1.1, 0.05), mat=M["panel_dark"]))
    at(sr.geo.box("roof_nearstrip", (L1 - L0, 4.0, 0.35), loc=(xmid, W1 - 2.0, 0.1), mat=M["body2"]))

    # panel roof handrails along both roof edges
    for tag, wy in (("near", W1 - 3.0), ("far", W0 + 3.0)):
        for i in range(3):
            a = GRID_L0 + i * (GRID_L1 - GRID_L0) / 3.0
            b = GRID_L0 + (i + 1) * (GRID_L1 - GRID_L0) / 3.0
            o = sr.kit.railing([(a, wy, 0.1), (b, wy, 0.1)], height=1.1, spacing=3.5,
                               name=f"roofrail_{tag}{i}")
            at(o)

    # roof equipment along the far panel field: vents, boxes
    rr = random.Random(41)
    gree = []
    for i in range(10):
        x = rr.uniform(GRID_L0 + 8, GRID_L1 - 24)
        y = rr.uniform(GRID_W0 + 2, GRID_W1 - 2)
        if i % 3 == 0:
            gree.append(sr.geo.cyl(f"roof_vent{i}", rr.uniform(1.2, 2.0), rr.uniform(1.0, 2.4),
                                   loc=(x, y, 1.0), mat=M["body2"], verts=16, bevel=0.15))
        elif i % 3 == 1:
            gree.append(sr.geo.box(f"roof_box{i}", (rr.uniform(3, 7), rr.uniform(2, 4), rr.uniform(0.6, 1.4)),
                                   loc=(x, y, 0.6), bevel=0.15, mat=M["dark"]))
        else:
            gree.append(sr.kit.antenna(rr.uniform(3, 6), seed=100 + i, loc=(x, y, 1.0)))
    for g in gree:
        at(g)
    # greebles along the near roof strip
    try:
        at(sr.kit.greebles(((GRID_L0 + 6, GRID_W0 + 1, 0.0), (GRID_L1, GRID_W1 - 0.5, 0.0)),
                           0.010, seed=72, scale=1.4, name="roof_greebles"))
    except Exception as e:
        print("[l6] roof greebles skipped:", e)

    # near-side decks: two long dark ledges with a thin bright lip; recessed dark band between
    for i, (z, th) in enumerate(((-4.6, 1.2), (-16.2, 1.4))):
        at(sr.geo.box(f"ledger{i}", (L1 - L0, 7.0, th), loc=(xmid, W1 + 1.0, z), bevel=0.10,
                      mat=M["body"]))
        at(sr.geo.box(f"ledgelip{i}", (L1 - L0, 0.45, 0.18), loc=(xmid, W1 + 4.45, z + th / 2 - 0.1),
                      mat=M["truss"]))
        at(sr.geo.box(f"ledgeshadow{i}", (L1 - L0, 6.8, 0.5), loc=(xmid, W1 + 1.0, z - th / 2 - 0.25),
                      mat=M["panel_dark"]))
    at(sr.geo.box("side_recess", (L1 - L0, 1.2, 20.0), loc=(xmid, W1 + 0.2, -10.0), mat=M["panel_dark"]))
    # recessed deck machinery between the ledges
    rr = random.Random(43)
    for i in range(26):
        x = rr.uniform(L0 + 10, L1 - 6)
        z = rr.choice((-7.0, -8.5, -13.5))
        s = (rr.uniform(2, 6), rr.uniform(1, 3), rr.uniform(0.6, 2.4))
        at(sr.geo.box(f"deckgear{i}", s, loc=(x, W1 + 1.4, z), bevel=0.06,
                      mat=rr.choice((M["dark"], M["panel_dark"], M["body2"]))))
    # vertical ribs on the near side
    ribs = []
    n = 32
    for i in range(n + 1):
        x = L0 + 3 + i * (L1 - L0 - 6) / n
        ribs.append(sr.geo.box(f"rib{i}", (1.1, 2.0, -Z0 + 1.0), loc=(x, W1 - 0.6, Z0 / 2.0),
                               mat=M["dark"]))
    at(sr.geo.join(ribs, "side_ribs"))
    # long horizontal pipes along the near side
    for i, (z, r) in enumerate(((-3.0, 0.18), (-11.0, 0.22), (-19.0, 0.16))):
        at(tube_l(f"sidepipe{i}", (L0 + 2, W1 + 4.6, z), (L1 - 2, W1 + 4.6, z), r, M["truss"], 8))
    # a few bright patch plates / hatches to break the rhythm
    rr = random.Random(44)
    for i in range(12):
        x = rr.uniform(L0 + 8, L1 - 10)
        w = rr.uniform(2.0, 5.5)
        at(sr.geo.box(f"sidehatch{i}", (w, 0.3, rr.uniform(1.2, 2.6)),
                      loc=(x, W1 + 4.55, rr.choice((-8.0, -10.0, -14.0))), mat=M["body2"]))
    for i in range(5):
        x = rr.uniform(L0 + 20, L1 - 20)
        at(sr.geo.box(f"sidemark{i}", (rr.uniform(1.0, 2.2), 0.15, 0.7),
                      loc=(x, W1 + 4.75, -6.2), mat=M["yellow"]))

    # dense small machinery in the recessed deck rows (seeded)
    rr = random.Random(45)
    detail = []
    for i in range(48):
        x = rr.uniform(L0 + 6, L1 - 8)
        z = rr.choice((-7.2, -8.8, -12.4, -14.2))
        w0 = rr.uniform(0.8, 2.6)
        if rr.random() < 0.6:
            detail.append(sr.geo.box(f"deck_det{i}", (w0, rr.uniform(0.6, 1.6), rr.uniform(0.4, 1.3)),
                                     loc=(x, W1 + 1.2, z), mat=rr.choice((M["body"], M["panel_dark"], M["truss"]))))
        else:
            detail.append(sr.geo.cyl(f"deck_det{i}", rr.uniform(0.2, 0.5), rr.uniform(0.8, 2.2),
                                     loc=(x, W1 + 1.4, z), mat=rr.choice((M["truss"], M["dark"])), verts=10))
    at(sr.geo.join(detail, "side_detail"))
    for i in range(20):
        x = rr.uniform(L0 + 6, L1 - 10)
        at(sr.geo.box(f"side_mark{i}", (rr.uniform(0.8, 2.0), 0.12, rr.uniform(0.25, 0.6)),
                      loc=(x, W1 + 4.55, rr.choice((-6.0, -9.4, -15.0))),
                      mat=rr.choice((M["yellow"], M["red"], M["truss"]))))
    # far end face: machinery + a couple of beams
    at(sr.geo.box("far_endplate", (0.8, W1 - W0 + 2, 12.0), loc=(L0 - 0.4, W1 - 2.0, -12.0),
                  mat=M["body2"]))
    for i in range(3):
        for j in range(3):
            at(sr.geo.box(f"far_panel{i}_{j}", (0.35, 6.0, 4.0),
                          loc=(L0 - 0.9, W0 + 4 + j * 8, -4 - i * 8),
                          mat=rr.choice((M["wall"], M["panel_dark"], M["body2"]))))
    at(sr.geo.box("far_cross", (2.0, W1 - W0 + 6, 1.6), loc=(L0 - 1.5, W1 - 2, -Z0 + 2), mat=M["dark"]))


# ----------------------------------------------------------------------------- near-end superstructure
def build_superstructure():
    # dark stepped mass at the module's near end (frame 2535 left 35%); top ~8 m over the roof
    ssb = sr.kit.hull_block((24.0, 30.0, 6.0), seed=31, plating=True, markings=False,
                            name="ss_block", loc=(48.0, -6.0, 3.0), dirty=True)
    try:
        g = sr.kit.greebles(ssb, 0.020, seed=311, scale=1.6, name="ss_greebles")
        at(g)
    except Exception as e:
        print("[l6] ss greebles skipped:", e)
    at(ssb)
    at(sr.kit.hull_block((16.0, 16.0, 3.6), seed=32, plating=True, markings=False,
                         name="ss_block2", loc=(49.0, -4.0, 7.8), dirty=True))
    at(sr.geo.box("ss_deck", (22.0, 26.0, 0.8), loc=(48.0, -5.0, 6.3), mat=M["body"]))
    # pale quilted pads on the deck (seen at 2499/2535)
    for i, (x, y, s) in enumerate(((43.0, -16.0, (8.0, 7.0, 2.4)),
                                   (51.0, -14.0, (7.0, 8.0, 3.0)),
                                   (57.0, -17.0, (5.5, 6.0, 2.2)))):
        at(sr.geo.box(f"ss_pad{i}", s, loc=(x, y, 6.7 + s[2] / 2.0), bevel=0.5, mat=M["hull_dirty"]))
        at(sr.geo.box(f"ss_padseam{i}", (s[0] * 0.92, 0.3, 0.15),
                      loc=(x, y - s[1] * 0.22, 6.7 + s[2] + 0.05), mat=M["dark"]))
    # small domes / short cylinders on top (no tall pale cylinder)
    dom = sphere("ss_dome0", 3.0, (45.0, -14.5, 6.8), M["body2"], 24, 12)
    dom.scale = (1.0, 1.0, 0.55)
    at(dom)
    at(sr.geo.cyl("ss_tank0", 1.8, 3.0, loc=(53.5, -11.0, 6.9), mat=M["body2"], verts=24, bevel=0.12))
    at(sr.geo.ring("ss_tank0band", 1.9, 0.14, loc=(53.5, -11.0, 7.4), mat=M["dark"], segs=24))
    at(sr.geo.cyl("ss_tank1", 0.9, 2.4, loc=(56.0, -2.0, 6.7), mat=M["body2"], verts=16))
    at(sr.geo.cyl("ss_mast_dark", 0.22, 6.0, loc=(37.0, -4.0, 8.5), mat=M["dark"], verts=8))
    # roof equipment just ahead of the superstructure (the dome/mast pair in the ref)
    dome = sphere("roof_dome", 3.6, (21.0, -6.0, 1.0), M["body2"], 24, 12)
    dome.scale = (1.0, 1.0, 0.6)
    at(dome)
    at(sr.geo.cyl("roof_column", 1.2, 8.0, loc=(13.0, -1.0, 4.0), mat=M["hull_dirty"], verts=18))
    for z in (1.0, 3.2, 6.0):
        at(sr.geo.ring(f"roof_colband{z}", 1.26, 0.16, loc=(13.0, -1.0, z), mat=M["dark"], segs=18))
    at(sr.geo.box("roof_cluster", (4.0, 3.0, 2.0), loc=(4.0, 1.0, 1.2), bevel=0.15, mat=M["dark"]))
    # gantry frames over the roof boundary
    at(sr.kit.truss_beam((33.0, -19.0, 1.2), (33.0, 7.0, 1.2), 2.0, seed=36))
    at(sr.geo.cyl("ss_bigpipe", 0.4, 26.0, loc=(36.0, 6.2, 6.0), rot=(0, 90, 0), mat=M["truss"], verts=10))
    # railings around the upper deck
    at(sr.kit.railing([(40.0, 7.0, 6.8), (58.0, 7.0, 6.8)], height=1.1, spacing=5.0, name="ss_rail"))


# ----------------------------------------------------------------------------- far drum + gold wing
def darken_solar(ob):
    """Swap the kit's bright solar cells for the film's dark brown-gold cells."""
    gold = sr.mat.paint("l6_wing_cell", (0.24, 0.13, 0.035), rough=0.55, wear=0.30)
    for slot in ob.material_slots:
        if slot.material and slot.material.name.startswith("kit_solar"):
            slot.material = gold


def build_far():
    zc = (CYL_Z0 + CYL_Z1) / 2.0
    cyl_objs = []
    cyl_objs.append(sr.geo.cyl("cyl_body", CYL_R, CYL_Z1 - CYL_Z0, loc=(CYL_L, CYL_W, zc),
                               mat=M["cylmetal"], verts=64, bevel=0.8))
    for i, z in enumerate((CYL_Z0 + 12, CYL_Z0 + 34, CYL_Z0 + 58, CYL_Z0 + 84)):
        cyl_objs.append(sr.geo.ring(f"cyl_band{i}", CYL_R + 0.4, 1.0, loc=(CYL_L, CYL_W, z),
                                    mat=M["cylband"], segs=72))
    cyl_objs.append(sr.geo.cyl("cyl_lid", CYL_R + 0.4, 1.2, loc=(CYL_L, CYL_W, CYL_Z1 - 0.2),
                               mat=M["cyllid"], verts=64))
    cyl_objs.append(sr.geo.ring("cyl_goldring", CYL_R - 1.2, 1.5, loc=(CYL_L, CYL_W, CYL_Z1 + 0.6),
                                mat=sr.mat.emit("l6_goldring", (0.60, 0.42, 0.10), 0.6), segs=64))
    cyl_objs.append(sr.geo.cyl("cyl_cap", CYL_R * 0.62, 4.0, loc=(CYL_L, CYL_W, CYL_Z1 + 2.0),
                               mat=M["cyllid"], verts=32))
    # support structure between drum and module far end
    for i, (dx, dz) in enumerate(((-4, -14), (2, 4), (-1, 20), (5, -24))):
        cyl_objs.append(tube_l(f"cyl_strut{i}", (CYL_L + 12, CYL_W + dx, zc + dz),
                               (L0 + 10, W1 - 6, zc + dz + 4), 0.55, M["truss"], 8))
    for ob in cyl_objs:
        at(ob)
    hide_until(cyl_objs, 2571)
    # gold-secondary piece near the drum top (fix list 3); only visible once the camera is out
    gold2 = sr.kit.solar_wing((48.0, 26.0), seed=13, name="gold2",
                              loc=(CYL_L + 30.0, CYL_W + 18.0, 30.0), rot=(0, 34, 18))
    darken_solar(gold2)
    at(gold2)
    gold2.hide_render = True
    gold2.keyframe_insert("hide_render", frame=2475)
    gold2.keyframe_insert("hide_render", frame=2564)
    gold2.hide_render = False
    gold2.keyframe_insert("hide_render", frame=2565)
    # main gold wing under the far half of the module
    wing = sr.kit.solar_wing(WING_SIZE, seed=12, name="solar_wing", loc=WING_LOC, rot=WING_ROT)
    darken_solar(wing)
    at(wing)
    boom = sr.geo.box("wing_boom", (150.0, 2.0, 2.4), loc=(-175.0, 10.0, -25.0), rot=(0, 0, 4),
                      mat=M["body2"])
    at(boom)
    hide_until([wing, boom], 2576)


# ----------------------------------------------------------------------------- background
def build_background():
    # vertical tethers/cables: rejected away from the solved camera path so no clamp ever
    # passes close to the lens (fix list 5: many thin cables with clamps)
    keys = json.loads(open(os.path.join(HERE, "sfm", "keys_0.json"), encoding="utf-8").read())
    cam_lw = []
    for k in keys:
        v = Vector(k["loc"]) - C0
        cam_lw.append((v.dot(AX), v.dot(AY)))
    rr = random.Random(51)
    cable_parts = []
    count = 0
    tries = 0
    while count < 44 and tries < 4000:
        tries += 1
        zone = rr.random()
        if zone < 0.42:
            l0, w0 = rr.uniform(-380, 170), rr.uniform(-340, -70)
        elif zone < 0.72:
            l0, w0 = rr.uniform(-360, -40), rr.uniform(-30, 140)
        else:
            l0, w0 = rr.uniform(-340, 150), rr.uniform(300, 420)
        if any((l0 - cl) ** 2 + (w0 - cw) ** 2 < 90.0 ** 2 for cl, cw in cam_lw):
            continue
        r = rr.uniform(0.35, 2.0) * (1.0 if rr.random() > 0.12 else 2.2)
        cable_parts.append(sr.geo.cyl(f"cab{count}", r, 1000.0, loc=(l0, w0, 0.0),
                                      mat=M["cable"], verts=8 if r > 0.1 else 6))
        for _ in range(rr.randint(1, 3)):
            z = rr.uniform(-380, 380)
            cable_parts.append(sr.geo.cyl(f"cab{count}_clamp{_}", r * 2.0, r * 3.5,
                                          loc=(l0, w0, z), mat=rr.choice((M["truss"], M["dark"])), verts=8))
        count += 1
    at(sr.geo.join(cable_parts, "cables"))
    # three brighter structural tethers behind the module
    for i, (x, y) in enumerate(((-160.0, -140.0), (-40.0, -180.0), (70.0, -120.0))):
        at(sr.geo.cyl(f"tether{i}", 0.55, 900.0, loc=(x, y, 120.0), mat=M["truss"], verts=10))
    # white pod on a cable (left of frame 2560-2595) — plain boxes, no invented lettering
    at(sr.geo.box("pod_white", (7.0, 5.5, 8.5), loc=(-35.0, 100.0, 40.0), bevel=0.25, mat=M["hull"]))
    at(sr.geo.box("pod_white_edge", (7.2, 5.7, 0.5), loc=(-35.0, 100.0, 36.0), mat=M["body2"]))
    at(sr.geo.cyl("pod_cable", 0.28, 300.0, loc=(-35.0, 100.0, 150.0), mat=M["cable"], verts=8))
    at(sr.geo.box("pod_small", (5.0, 4.0, 4.5), loc=(-120.0, 120.0, 55.0), bevel=0.15, mat=M["hull_dirty"]))

    at(sr.geo.cyl("pod_small_cable", 0.2, 300.0, loc=(-120.0, 120.0, 205.0), mat=M["cable"], verts=8))
    # a couple of loose boxes near the module
    at(sr.geo.box("pod_b", (4.0, 3.0, 3.4), loc=(12.0, 30.0, 6.0), bevel=0.1, mat=M["hull_dirty"]))
    # faint stars far behind (module-local shell, attached to the rig)
    rr = random.Random(64)
    star = sr.mat.emit("l6_star", (0.78, 0.85, 0.92), 1.5)
    stars = []
    for i in range(90):
        # shell far outside the camera path so no star ever passes close to the lens
        v = Vector((rr.gauss(0, 1), rr.gauss(0, 1), rr.gauss(0, 1))).normalized()
        r = rr.uniform(1700.0, 2800.0)
        p3 = (v.x * r, v.y * r, v.z * r)
        stars.append(sphere(f"star{i}", rr.uniform(1.4, 3.0), p3, star, 6, 4))
    at(sr.geo.join(stars, "stars"))



# ----------------------------------------------------------------------------- opening bay (2475-2495)
CLOSE = []


def keep_close(*objs):
    for o in objs:
        CLOSE.append(o)
        at(o)
    return objs


def build_close_set():
    """Dark service bay at the module's near end, seen in the opening close-up.
    Layout unprojected from reference 2475 (module-local metres)."""
    kc = keep_close
    # deck / floor
    kc(sr.geo.box("bay_floor", (24.0, 20.0, 0.8), loc=(70.0, -2.0, -4.2), mat=M["panel_dark"]))
    kc(sr.geo.box("bay_floor_lip", (24.0, 20.0, 0.4), loc=(70.0, -2.0, -3.8), mat=M["body"]))
    # overhead structure closing the top of the frame
    kc(sr.geo.box("bay_ceiling", (12.0, 22.0, 0.6), loc=(70.0, -1.0, 2.0), mat=M["panel_dark"]))
    for i in range(6):
        kc(sr.geo.cyl(f"bay_ceiling_pipe{i}", 0.12, 20.0,
                      loc=(70.0 + i * 1.6, -2.0, 1.6), rot=(90, 0, 0), mat=M["dark"], verts=8))
    # end-face wall machinery on the module end (l=66) stays for the whole shot
    wx = L1 + 0.08
    rr = random.Random(71)
    for i in range(5):
        for j in range(7):
            if rr.random() < 0.15:
                continue
            at(sr.geo.box(f"bay_panel{i}_{j}", (0.3, 3.6, 2.4),
                          loc=(wx + 0.15, -11.0 + j * 3.6, -9.0 + i * 2.3),
                          mat=rr.choice((M["wall2"], M["wall"], M["body2"]))))
    for i, (yy, zz, r) in enumerate(((-1.9, -2.3, 0.8), (1.0, -3.4, 1.0), (-0.2, -5.4, 0.75),
                                    (-6.4, -7.0, 0.7), (7.6, -4.0, 0.9))):
        at(sr.geo.cyl(f"bay_port{i}", r, 0.4, loc=(wx + 0.3, yy, zz), rot=(0, 90, 0),
                      mat=M["dark"], verts=20))
        at(sr.geo.ring(f"bay_portring{i}", r * 1.16, 0.14, loc=(wx + 0.5, yy, zz),
                       rot=(0, 90, 0), mat=M["truss"], segs=24))
    for i, (y, z, h) in enumerate(((-7.0, -1.0, 9.0), (-6.2, -2.0, 5.0), (4.6, -0.5, 8.0),
                                   (9.0, -6.0, 9.0))):
        at(sr.geo.cyl(f"bay_pipe{i}", 0.28, h, loc=(wx + 0.25, y, z), mat=M["truss"], verts=10))
    at(sr.geo.box("bay_litstrip", (0.15, 5.0, 0.16), loc=(wx + 0.2, -2.6, 0.8), mat=M["lit"]))
    # facade panels on the superstructure's near face (l=60), visible 2490-2530
    for i in range(4):
        for j in range(6):
            if rr.random() < 0.2:
                continue
            at(sr.geo.box(f"ss_facade{i}_{j}", (0.3, 3.4, 1.4),
                          loc=(60.1, -16.5 + j * 4.2, 0.9 + i * 1.5),
                          mat=rr.choice((M["wall"], M["body2"], M["panel_dark"]))))
    for i, (y, z) in enumerate(((-12.0, 3.5), (-2.0, 4.5), (5.0, 2.5))):
        at(sr.geo.cyl(f"ss_facadepipe{i}", 0.18, 5.0, loc=(60.3, y, z), mat=M["truss"], verts=8))
    for i in range(3):
        for j in range(5):
            if rr.random() < 0.2:
                continue
            at(sr.geo.box(f"ss_sidepanel{i}_{j}", (3.6, 0.3, 1.5),
                          loc=(39.0 + j * 4.6, 9.1, 0.9 + i * 1.6),
                          mat=rr.choice((M["wall"], M["body2"], M["panel_dark"]))))
    for i, x in enumerate((40.0, 48.0, 56.0)):
        at(sr.geo.cyl(f"ss_sidepipe{i}", 0.16, 6.0, loc=(x, 9.3, 3.0), mat=M["truss"], verts=8))
    # tall pale ribbed tank, upper left, standing against the end wall
    kc(sr.geo.cyl("bay_tank", 1.0, 5.4, loc=(66.05, -3.1, -0.6), mat=M["hull_dirty"], verts=28, bevel=0.08))
    for z in (-2.4, 0.2, 1.9):
        kc(sr.geo.ring(f"bay_tankband{z}", 1.05, 0.12, loc=(66.05, -3.1, z), mat=M["dark"], segs=28))
    kc(sr.geo.cyl("bay_tankcap", 0.95, 0.35, loc=(66.05, -3.1, 2.2), mat=M["truss"], verts=28))
    kc(sr.geo.cyl("bay_pump", 0.55, 1.6, loc=(69.0, -5.4, -3.0), mat=M["body2"], verts=18))
    # insulated cargo pads / crates lower left with round ports
    for i, (x, y, z, s) in enumerate(((71.95, -3.6, -3.35, (4.6, 3.4, 1.7)),
                                       (72.4, -5.2, -3.5, (3.2, 2.4, 1.2)),
                                       (70.7, -2.8, -3.6, (2.6, 2.0, 1.0)))):
        kc(sr.geo.box(f"bay_crate{i}", s, loc=(x, y, z), bevel=0.3, mat=M["hull_dirty"]))
        kc(sr.geo.cyl(f"bay_crateport{i}", 0.34, 0.24, loc=(x + 0.2, y - s[1] / 2 - 0.02, z - 0.05),
                      rot=(90, 0, 0), mat=M["dark"], verts=16))
        kc(sr.geo.ring(f"bay_crateportring{i}", 0.4, 0.07,
                       loc=(x + 0.2, y - s[1] / 2 - 0.1, z - 0.05), rot=(90, 0, 0),
                       mat=M["body2"], segs=18))
    # deck rail beam across the frame above the crates
    kc(sr.geo.box("bay_railbeam", (2.2, 14.0, 0.55), loc=(73.4, -2.0, -1.62), rot=(0, 8, 0), mat=M["dark"]))
    kc(sr.geo.box("bay_railbeam2", (1.2, 12.0, 0.35), loc=(73.3, -2.2, -1.98), rot=(0, 8, 0), mat=M["body2"]))
    # white manipulator arm: thick upper arm with joints, dark forearm
    joints = [(78.54, -2.35, -0.9), (78.81, -1.44, -1.29), (79.05, -0.62, -1.66)]
    for i in range(len(joints) - 1):
        kc(tube_l(f"arm_white{i}", joints[i], joints[i + 1], 0.20 if i == 0 else 0.17,
                  M["suit"], 14))
    for i, p in enumerate(joints):
        kc(sphere(f"arm_joint{i}", 0.26, p, M["truss"], 16, 10))
    dark_joints = [(77.1, -2.8, -2.27), (77.43, -1.97, -2.35), (77.9, -1.2, -2.6)]
    for i in range(len(dark_joints) - 1):
        kc(tube_l(f"arm_dark{i}", dark_joints[i], dark_joints[i + 1], 0.13, M["dark"], 12))
    kc(sphere("arm_darkjoint", 0.18, dark_joints[1], M["dark"], 12, 8))
    # white box behind the worker
    kc(sr.geo.box("bay_whitebox", (1.7, 1.9, 2.2), loc=(76.1, 2.2, -2.0), bevel=0.06, mat=M["hull_dirty"]))
    kc(sr.geo.box("bay_whitebox_edge", (1.8, 0.2, 1.5), loc=(76.1, 3.15, -2.0), mat=M["body2"]))
    # worker suit hanging on a harness
    build_worker((77.08, 0.07, -3.15))
    for i, dx in enumerate((-0.25, 0.25)):
        kc(tube_l(f"wk_harness{i}", (77.08 + dx, 0.07, -1.2), (76.6 + dx, 0.8, 1.9), 0.03, M["dark"], 6))
    # rack of vents upper middle
    for i in range(4):
        kc(sr.geo.box(f"bay_vent{i}", (0.5, 2.4, 0.6), loc=(66.6, -0.8 + i * 2.6, 1.2),
                      mat=M["dark"]))
    # tall grey tank with hazard bands on the right of the bay (ref 2490)
    kc(sr.geo.cyl("bay_haztank", 2.0, 11.0, loc=(62.5, 5.5, 1.2), mat=M["wall"], verts=28, bevel=0.1))
    for z in (-3.2, 0.2, 3.0):
        kc(sr.geo.ring(f"bay_hazband{z}", 2.06, 0.35, loc=(62.5, 5.5, z), mat=M["yellow"], segs=32))
    kc(sr.geo.cyl("bay_hazcap", 1.9, 0.5, loc=(62.5, 5.5, 6.9), mat=M["body2"], verts=28))
    # machinery cabinets and pipe runs between the camera and the end wall
    rr = random.Random(73)
    for i in range(9):
        kc(sr.geo.box(f"bay_machine{i}", (rr.uniform(1.2, 2.6), rr.uniform(1.2, 2.6), rr.uniform(1.0, 2.6)),
                      loc=(rr.uniform(65.5, 70.0), rr.uniform(-7.5, 3.5), rr.uniform(-3.2, 0.8)),
                      bevel=0.05, mat=rr.choice((M["wall"], M["body2"], M["panel_dark"]))))
    for i in range(4):
        kc(tube_l(f"bay_piperun{i}", (65.6, -7.6 + i * 2.4, 0.9), (74.0, -7.6 + i * 2.4, 0.9),
                  0.12, M["truss"], 8))


def build_worker(loc):
    x, y, z = loc
    kc = keep_close
    # torso, pelvis, backpack
    kc(sr.geo.box("wk_torso", (0.72, 0.5, 0.92), loc=(x, y, z + 1.02), bevel=0.14, mat=M["suit"]))
    kc(sr.geo.box("wk_pelvis", (0.6, 0.42, 0.34), loc=(x, y, z + 0.50), bevel=0.1, mat=M["suit"]))
    kc(sr.geo.box("wk_pack", (0.52, 0.34, 0.70), loc=(x, y + 0.42, z + 1.10), bevel=0.07, mat=M["body2"]))
    # helmet
    kc(sphere("wk_helmet", 0.27, (x, y - 0.02, z + 1.72), M["suit"], 20, 12))
    kc(sr.geo.box("wk_visor", (0.33, 0.12, 0.22), loc=(x, y - 0.24, z + 1.73), bevel=0.05, mat=M["glass"]))
    # legs with red stripes
    for sx, tag in ((-1, "L"), (1, "R")):
        kc(tube_l(f"wk_thigh{tag}", (x + 0.17 * sx, y, z + 0.42), (x + 0.20 * sx, y - 0.06, z + 0.02),
                  0.115, M["suit"], 10))
        kc(tube_l(f"wk_shin{tag}", (x + 0.20 * sx, y - 0.06, z + 0.02), (x + 0.23 * sx, y - 0.28, z - 0.42),
                  0.10, M["suit"], 10))
        kc(sr.geo.box(f"wk_boot{tag}", (0.20, 0.36, 0.18), loc=(x + 0.23 * sx, y - 0.38, z - 0.50),
                      mat=M["body2"]))
        kc(sr.geo.box(f"wk_thighstripe{tag}", (0.24, 0.24, 0.07),
                      loc=(x + 0.19 * sx, y - 0.03, z + 0.18), mat=M["redline"]))
        kc(tube_l(f"wk_uarm{tag}", (x + 0.40 * sx, y, z + 1.36), (x + 0.52 * sx, y - 0.20, z + 1.00),
                  0.085, M["suit"], 10))
        kc(tube_l(f"wk_farm{tag}", (x + 0.52 * sx, y - 0.20, z + 1.00), (x + 0.42 * sx, y - 0.50, z + 0.82),
                  0.075, M["suit"], 10))
    # red waist band + green chest patch
    kc(sr.geo.box("wk_waistband", (0.65, 0.45, 0.12), loc=(x, y, z + 0.66), mat=M["redline"]))
    kc(sr.geo.box("wk_patch", (0.30, 0.04, 0.26), loc=(x, y - 0.27, z + 1.14), mat=M["green"]))
    kc(sr.geo.box("wk_backpatch", (0.30, 0.04, 0.26), loc=(x, y + 0.26, z + 1.14), mat=M["redline"]))


# ----------------------------------------------------------------------------- steam puff (2505)
def build_steam():
    objs = []
    try:
        v = sr.fx.smoke_volume("steam_jet", (42.0, 20.0, -1.0), (16.0, 12.0, 10.0), 0.40,
                               rgb=(0.82, 0.87, 0.90), noise_scale=1.1, drift=(1.2, 0.8, 1.6),
                               kind="steam", seed=5, ms=0.9)
        objs.append(v)
        v.rotation_euler = (0.0, 0.0, math.radians(-35))
    except Exception as e:
        print("[l6] steam failed:", e)
    # vent nozzle at the module side (world/locals)
    nz = sr.geo.box("steam_vent", (1.6, 1.2, 1.4), loc=(44.0, W1 + 1.5, -1.2), mat=M["dark"])
    nob = sr.geo.tube("steam_nozzle", (44.0, W1 + 2.0, -1.2), (44.0, W1 + 6.0, 0.2), 0.28, verts=10, mat=M["truss"])
    for o in (nz, nob):
        at(o)
    for v in objs:
        at(v)
    # animate: grow and fade 2498-2528 (only visible 2498-2527)
    for i, o in enumerate(objs):
        for f, sc_, loc in ((2497, (0.04, 0.04, 0.04), (42.0, 20.0, -1.0)),
                            (2505, (0.42, 0.38, 0.38), (42.0, 20.0, -1.0)),
                            (2513, (0.72, 0.65, 0.65), (38.0, 24.0, 1.5)),
                            (2527, (1.05, 0.9, 0.9), (32.0, 30.0, 5.0))):
            o.scale = sc_
            o.location = loc
            o.keyframe_insert("scale", frame=f)
            o.keyframe_insert("location", frame=f)
        o.hide_render = True
        o.keyframe_insert("hide_render", frame=2475)
        o.keyframe_insert("hide_render", frame=2496)
        o.hide_render = False
        o.keyframe_insert("hide_render", frame=2497)
        o.keyframe_insert("hide_render", frame=2528)
        o.hide_render = True
        o.keyframe_insert("hide_render", frame=2529)


# ----------------------------------------------------------------------------- end hull (2596-2609)
HULL_RIG = [None]


def build_end_hull():
    """Camera-space dark hull mass sweeping across the lens at the end (fix list 4).
    A camera-facing curved card at 2 m from the lens: the coming tower hull sliding past the
    camera, with a broad pale blade along its edge and a dim gold band low on it."""
    cam = CAM[0]
    rig = bpy.data.objects.new("end_hull_rig", None)
    bpy.context.scene.collection.objects.link(rig)
    rig.parent = cam
    rig.matrix_parent_inverse = Matrix.Identity(4)
    rig.rotation_mode = 'XYZ'

    D = 2.0          # card distance from the lens
    FPX = 31.04 / 36.0 * 1280.0

    def cxy(px, py):
        return ((px - 640.0) / FPX * D, -(py - 282.0) / FPX * D)

    # top edge of the hull, a gentle curve; card fills everything below it
    edge_px = [(0, 268), (220, 232), (480, 180), (760, 118), (1040, 52), (1280, -10)]
    top = [cxy(px, py) for px, py in edge_px]
    bot = [cxy(1280, 900), cxy(0, 900)]
    verts = [(x, y, -D) for x, y in top + bot]
    n = len(top)
    faces = []
    for i in range(n - 1):
        faces.append((i, i + 1, n + 1, n))  # first bottom vertex index n
    # fan from the last top vertex through the bottom corners
    faces = []
    for i in range(n - 1):
        faces.append((i, i + 1, n))
    faces.append((n - 1, n, n + 1))
    me = bpy.data.meshes.new("end_hull")
    me.from_pydata(verts, [], faces)
    me.update()
    hull = bpy.data.objects.new("end_hull", me)
    bpy.context.scene.collection.objects.link(hull)
    _hmat = sr.mat.paint("l6_endhull", (0.030, 0.040, 0.043), rough=0.42, wear=0.25)
    _hmat.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (0.05, 0.065, 0.07, 1.0)
    _hmat.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0.35
    hull.data.materials.append(_hmat)

    # broad pale blade along the edge (soft after DOF + bloom + motion blur)
    blade_verts = []
    for x, y in top:
        blade_verts.append((x, y - 0.045, -D + 0.001))
    for x, y in top:
        blade_verts.append((x, y + 0.060, -D + 0.001))
    bfaces = [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)]
    bme = bpy.data.meshes.new("end_blade")
    bme.from_pydata(blade_verts, [], bfaces)
    bme.update()
    blade = bpy.data.objects.new("end_blade", bme)
    bpy.context.scene.collection.objects.link(blade)
    blade.data.materials.append(sr.mat.emit("l6_endblade", (0.50, 0.57, 0.62), 0.24))

    # dim gold band low on the hull (bottom left)
    gp = [cxy(0, 470), cxy(420, 540), cxy(420, 592), cxy(0, 522)]
    gme = bpy.data.meshes.new("end_gold")
    gme.from_pydata([(x, y, -D + 0.002) for x, y in gp], [], [(0, 1, 2, 3)])
    gme.update()
    gold = bpy.data.objects.new("end_gold", gme)
    bpy.context.scene.collection.objects.link(gold)
    gold.data.materials.append(sr.mat.emit("l6_endgold", (0.42, 0.30, 0.06), 0.22))

    for ob in (hull, blade, gold):
        ob.parent = rig
        ob.matrix_parent_inverse = Matrix.Identity(4)
    # sweep in from below-left, edge rising across the frame
    for f, ey, rz in ((2594, -0.95, 6.0), (2599, -0.76, 5.0), (2603, -0.40, 3.0),
                      (2607, -0.06, 3.0), (2609, -0.13, 0.0)):
        rig.location = (0.0, ey, 0.0)
        rig.rotation_euler = (0.0, 0.0, math.radians(rz))
        rig.keyframe_insert("location", frame=f)
        rig.keyframe_insert("rotation_euler", frame=f)
    for ob, fvis in ((hull, 2594), (blade, 2599), (gold, 2599)):
        ob.hide_render = True
        ob.keyframe_insert("hide_render", frame=2475)
        ob.keyframe_insert("hide_render", frame=fvis - 1)
        ob.hide_render = False
        ob.keyframe_insert("hide_render", frame=fvis)
    HULL_RIG[0] = rig


# ----------------------------------------------------------------------------- camera + lighting
def sun_rot_for(d_local):
    d = (AX * d_local[0] + AY * d_local[1] + AZ * d_local[2]).normalized()
    q = d.to_track_quat('-Z', 'Y')
    e = q.to_euler('XYZ')
    return tuple(math.degrees(v) for v in e)


def lighting():
    sun_rot = sun_rot_for(SUN_SHINE_LOCAL)
    sr.look.space(sc, sun_rot_deg=sun_rot, key=KEY, fill=FILL, rim=RIM,
                  glow=GLOW, vignette=VIGNETTE, grain=GRAIN, exposure=EXPOSURE,
                  grade_strength=1.0)
    print("[l6] sun rot", tuple(round(v, 1) for v in sun_rot))
    # bay light for the opening (fades out with the close set)
    key = sr.light.area("bay_key", (79.0, -8.0, 1.6), (74.0, -1.0, -2.0), 10.0, 0.0,
                        rgb=(0.85, 0.94, 1.0))
    kd = key.data
    at(key)
    for f, e in ((2475, 700.0), (2495, 700.0), (2504, 0.0)):
        kd.energy = e
        kd.keyframe_insert("energy", frame=f)
    # warm practical deep in the bay
    pr = sr.light.point("bay_practical", (69.5, -0.5, 0.8), 0.0, rgb=(1.0, 0.78, 0.5), radius=0.5)
    at(pr)
    for f, e in ((2475, 260.0), (2495, 260.0), (2504, 0.0)):
        pr.data.energy = e
        pr.data.keyframe_insert("energy", frame=f)
    # cool fill inside the bay so the dark side is not black
    bf = sr.light.area("bay_fill", (81.0, 4.0, -1.0), (74.0, 0.0, -2.0), 12.0, 0.0,
                       rgb=(0.55, 0.72, 0.85))
    at(bf)
    flr = sr.light.area("bay_floorlight", (74.0, -1.0, 1.4), (72.0, -2.0, -4.0), 6.0, 0.0,
                        rgb=(0.80, 0.90, 1.0))
    at(flr)
    for f, e in ((2475, 200.0), (2495, 200.0), (2504, 0.0)):
        flr.data.energy = e
        flr.data.keyframe_insert("energy", frame=f)
    for f, e in ((2475, 280.0), (2495, 280.0), (2504, 0.0)):
        bf.data.energy = e
        bf.data.keyframe_insert("energy", frame=f)
    # soft edge light for the far drum in the last third
    dr = sr.light.area("drum_fill", (CYL_L + 60.0, CYL_W + 90.0, 60.0), (CYL_L, CYL_W, 40.0),
                       120.0, 0.0, rgb=(0.60, 0.74, 0.84))
    at(dr)
    for f, e in ((2475, 0.0), (2570, 0.0), (2580, 1.2e5), (2609, 1.2e5)):
        dr.data.energy = e
        dr.data.keyframe_insert("energy", frame=f)
    # soft cool fill on the module shadow side so it reads as teal, not black
    fl = sr.light.area("mod_fill", (-120.0, 120.0, 60.0), (0.0, 0.0, -10.0), 260.0, 0.0,
                       rgb=(0.55, 0.72, 0.80))
    at(fl)
    for f, e in ((2475, 0.0), (2510, 0.0), (2530, 5.0e5), (2609, 5.0e5)):
        fl.data.energy = e
        fl.data.keyframe_insert("energy", frame=f)


# ----------------------------------------------------------------------------- build
build_module()
build_superstructure()
build_far()
build_background()
build_close_set()
build_steam()

# camera: solved SFM path (loc/rot/lens), then shake and DOF
cam, _cloud = sfm_load(SHOT, model=0)
CAM = [cam]
cam.data.dof.use_dof = True
FOCUS = ((2475, 5.0, 2.8), (2490, 9.0, 3.2), (2505, 26.0, 4.5), (2520, 55.0, 6.3),
         (2535, 105.0, 8.0), (2555, 150.0, 9.0), (2575, 220.0, 10.0), (2590, 300.0, 11.0),
         (2609, 470.0, 12.0))
for f, fd, fs in FOCUS:
    cam.data.dof.focus_distance = fd
    cam.data.dof.aperture_fstop = fs
    cam.data.dof.keyframe_insert("focus_distance", frame=f)
    cam.data.dof.keyframe_insert("aperture_fstop", frame=f)

sr.cam.shake(cam, 2475, 2609, amp_loc=0.06, amp_rot_deg=0.06, freq=5.0, seed=3)

build_end_hull()

# close set is foreground only: off after the camera has flown past (2510)
hide_after(CLOSE, 2506)

lighting()

sr.scene.quality("preview")
sr.scene.save(os.path.join(HERE, "scene.blend"))
print("[l6] built scene (r2)")
