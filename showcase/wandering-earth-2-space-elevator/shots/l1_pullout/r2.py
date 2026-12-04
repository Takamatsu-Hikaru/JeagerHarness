"""Round-2 builders for l1_pullout (lead fix list FIX_1.md): pod faces, belly + machinery platform,
smoke curtains, dark mass at 1750-1757, macro details. Imported by build.py (tunables passed in)."""
import math
import random

import bpy
from mathutils import Vector

import sr

ZC = 0.95


def _obj(name):
    o = bpy.context.scene.objects.get(name)
    if o is None:
        raise RuntimeError(f"[l1] missing object {name}")
    return o


def _cutter(name, size, loc, rot_z):
    c = sr.geo.box(name, size, loc=loc, rot=(0, 0, rot_z))
    c.hide_render = True
    c.hide_viewport = True
    return c


def _bool(o, cutter, name):
    m = o.modifiers.new(name, 'BOOLEAN')
    m.operation = 'DIFFERENCE'
    m.solver = 'EXACT'
    m.object = cutter


# ----------------------------------------------------------------------------- pods (film 1733 trace)
def build_pod_faces(P):
    """Film pod face (1733 line trace, plane y=17.2): white face from |x| 40.7 inward (the outer 2.5 m is a
    chamfer), dark base band z -5.6..-3.2 with a light lower rim, arched pill port |x| 35.8-37.8 z -2.75..3.3
    with a pale cylinder, recess |x| 26-32.5 z -3.3..7 with chrome pistons and dark actuators."""
    white = bpy.data.materials.get("l1_car_white") or sr.mat.hull_white("l1_car_white")
    dark = sr.mat.hull_grey("l1_pod_base", value=0.06, wear=0.6)
    rim = sr.mat.hull_white("l1_pod_rim", wear=0.7, panel=2.0)
    chrome = sr.mat.metal_bright("l1_chrome", rough=0.22)
    mdark = sr.mat.metal_dark("l1_pod_mech", rough=0.45)
    red = sr.mat.paint("l1_mark_red", (0.42, 0.03, 0.02), wear=0.3)
    yel = sr.mat.paint("car_yellow", (0.80, 0.55, 0.08))
    out = []
    for tag, sx in (("A", 1), ("B", -1)):
        y = P["POD_Y"]
        parts = []
        # outer front edge reads as a 2.5 m darker chamfer in the film (face starts at |x| 40.7): a shaded strip
        xa, xb = sorted((sx * 40.7, sx * 43.25))
        parts.append(sr.geo.box("l1_pod_chamfer", (xb - xa, 0.08, 14.8), loc=((xa + xb) / 2, y + 0.05, 3.9),
                                mat=sr.mat.hull_grey("l1_pod_chamfer_m", value=0.3, wear=0.6)))
        # dark base band with a light lower rim and a few marks
        x0, x1 = sorted((sx * 23.2, sx * 40.6))
        parts.append(sr.geo.box("l1_pod_band", (x1 - x0, 0.3, 2.4), loc=((x0 + x1) / 2, y + 0.1, -4.4), mat=dark))
        parts.append(sr.geo.box("l1_pod_rim", (x1 - x0 + 0.2, 0.45, 0.35), loc=((x0 + x1) / 2, y + 0.12, -5.55), mat=rim))
        for k, xm in enumerate((25.5, 28.0, 38.5)):
            parts.append(sr.geo.box("l1_pod_mark", (0.9, 0.02, 0.12), loc=(sx * xm, y + 0.27, -4.0 - 0.3 * k),
                                    mat=red if k != 1 else yel))
        # arched pill port frame + pale cylinder
        px = sx * 36.8
        ring_o = [(px + a, y + 0.06, -0.2 + b) for a, b in _pill(2.3, 6.6, 1.15)]
        ring_i = [(px + a, y + 0.06, -0.2 + b) for a, b in _pill(1.7, 6.0, 0.85)]
        ring_ib = [(px + a, y - 0.5, -0.2 + b) for a, b in _pill(1.7, 6.0, 0.85)]
        parts.append(_ring_mesh("l1_port_frame", ring_o, ring_i, ring_ib, rim))
        parts.append(sr.geo.cyl("l1_port_can", 0.62, 2.6, loc=(px, y - 0.55, -1.6), verts=24,
                                mat=sr.mat.hull_white("l1_port_can_m", wear=0.4, panel=3.0)))
        parts.append(sr.geo.box("l1_port_back", (1.8, 0.1, 6.0), loc=(px, y - 0.95, -0.2), mat=mdark))
        # recess machinery
        for k, (xm, r) in enumerate(((31.6, 0.38), (30.6, 0.3), (29.3, 0.45))):
            parts.append(sr.geo.cyl("l1_piston", r, 6.5, loc=(sx * xm, y - 1.3, 1.6 + 0.4 * k), verts=16, mat=chrome))
            parts.append(sr.geo.cyl("l1_piston_rod", r * 0.45, 3.0, loc=(sx * xm, y - 1.3, -2.2 + 0.4 * k), verts=12, mat=chrome))
        for z in (5.8, 1.5, -2.6):
            parts.append(sr.geo.box("l1_actuator", (3.2, 1.4, 1.0), loc=(sx * 30.7, y - 1.2, z), bevel=0.1, mat=mdark))
        parts.append(sr.geo.box("l1_rec_shade", (6.5, 0.2, 10.5), loc=(sx * 29.2, y - 2.85, 1.9), mat=mdark))
        # film recess is narrower (|x| 26-32.5): close the inner part with a darker frame panel
        xa, xb = sorted((sx * 22.6, sx * 26.2))
        parts.append(sr.geo.box("l1_rec_fill", (xb - xa, 0.4, 10.6), loc=((xa + xb) / 2, y - 0.2, 1.9),
                                mat=sr.mat.hull_grey("l1_rec_fill_m", value=0.035, wear=0.6)))
        # pod underside closed with a dark plate (asset base box removed by trim_pod_bottoms)
        xa, xb = sorted((sx * 22.6, sx * 43.2))
        parts.append(sr.geo.box("l1_pod_floor", (xb - xa, 11.7, 0.3), loc=((xa + xb) / 2, 11.35, -5.65), mat=mdark))
        j = sr.geo.join(parts, f"l1_pod_face_{tag}")
        out.append(j)
    return out


def _pill(w, h, r, seg=8):
    """Arch-topped slot outline (x, z), round top and bottom (pill), CCW."""
    pts = []
    for cz, a0 in ((h / 2 - r, 0), (-h / 2 + r, 180)):
        for k in range(seg + 1):
            a = math.radians(a0 + 180 * k / seg)
            pts.append((r * math.cos(a) * (w / (2 * r)), cz + r * math.sin(a)))
    return pts


def _ring_mesh(name, outer, inner, inner_back, mat):
    n = len(outer)
    verts = outer + inner + inner_back
    faces = []
    for k in range(n):
        k2 = (k + 1) % n
        faces.append((k, k2, n + k2, n + k))
        faces.append((n + k, n + k2, 2 * n + k2, 2 * n + k))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.validate()
    me.update()
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


# ----------------------------------------------------------------------------- belly + platform
def build_belly(P, loft_loops):
    """Shorter, darker belly (film 1733-1757) ending at z P['BELLY_BOT'], faint '02' / 'UEG'."""
    for n in ("belly", "belly_seams", "belly_markings_py", "belly_markings_ny", "underside_machinery"):
        _obj(n).hide_render = True
    bm_ = sr.mat.hull_grey("l1_belly", value=P["BELLY_VALUE"], wear=0.6)
    zb = P["BELLY_BOT"]
    rings = []
    for (a, b, c, z) in ((24.4, 15.0, 7.6, -1.85), (24.0, 14.3, 7.4, -3.5), (22.0, 10.8, 6.3, zb + 1.6),
                         (21.0, 9.6, 5.8, zb + 0.3), (20.0, 8.8, 5.2, zb)):
        rings.append([(a, b - c, z), (a - c, b, z), (-(a - c), b, z), (-a, b - c, z), (-a, -(b - c), z),
                      (-(a - c), -b, z), ((a - c), -b, z), (a, -(b - c), z)])
    out = [loft_loops("l1_belly", rings, bm_, cap_last=True, smooth=False)]
    mk = sr.mat.paint("l1_belly_mark", (0.11, 0.11, 0.11), wear=0.5)
    tilt = math.degrees(math.atan2(14.3 - 10.8, -3.5 - (zb + 1.6)))
    zl = (-3.5 + zb + 1.6) / 2 - 0.6
    yl = 14.3 - 3.5 * (-3.5 - zl) / (-3.5 - (zb + 1.6)) + 0.04
    for txt, x in (("UEG", 14.2), ("02", -15.0)):
        L = sr.geo.label(txt, 1.1, loc=(x, yl, zl), mat=mk)
        L.rotation_euler = (math.radians(90 + tilt), 0, math.radians(180))
        L.scale = (1.35, 1, 1)
        out.append(L)
    return out


def build_platform(P):
    """Dense machinery platform right under the belly (film 1739-1757): octagonal frame of box beams,
    radial beams, central hub, boxes, tanks, pipe runs, a long front beam and a box at -X."""
    dk = sr.mat.hull_grey("l1_under_grey", value=0.075, wear=0.6)
    lt = sr.mat.hull_grey("l1_under_light", value=0.16, wear=0.6)
    mt = sr.mat.metal_dark("l1_under_metal", rough=0.45)
    zt = P["BELLY_BOT"]
    zr = zt - 2.2
    o = []
    oct_ = [(23, 6.5), (16.5, 13), (-16.5, 13), (-23, 6.5), (-23, -6.5), (-16.5, -13), (16.5, -13), (23, -6.5)]
    for i in range(8):
        p, q = Vector((*oct_[i], 0)), Vector((*oct_[(i + 1) % 8], 0))
        mid, d = (p + q) / 2, (q - p)
        ang = math.degrees(math.atan2(d.y, d.x))
        o.append(sr.geo.box("l1_oct", (d.length + 1.0, 1.4, 1.6), loc=(mid.x, mid.y, zr), rot=(0, 0, ang), mat=lt))
        o.append(sr.geo.box("l1_oct_low", (d.length, 0.6, 0.6), loc=(mid.x, mid.y, zr - 1.4), rot=(0, 0, ang), mat=mt))
    for i in range(8):
        p = Vector((*oct_[i], 0))
        mid = p / 2
        ang = math.degrees(math.atan2(p.y, p.x))
        o.append(sr.geo.box("l1_radial", (p.length, 1.0, 1.2), loc=(mid.x, mid.y, zr + 0.2), rot=(0, 0, ang), mat=dk))
    o.append(sr.geo.box("l1_hub", (10, 7.5, 3.5), loc=(0, 0, zr - 1.2), bevel=0.25, mat=dk))
    o.append(sr.geo.box("l1_hub_low", (6, 4.5, 2.5), loc=(0, 0, zr - 3.6), bevel=0.2, mat=mt))
    o.append(sr.geo.box("l1_sidebox", (7.5, 4.5, 3.0), loc=(-13, 8.5, zr - 0.2), bevel=0.25, mat=lt))
    o.append(sr.geo.box("l1_sidebox2", (4.5, 3.0, 2.0), loc=(-9.5, 10.5, zr + 1.5), bevel=0.2, mat=dk))
    o.append(sr.geo.box("l1_front_beam", (48, 1.8, 1.4), loc=(0, 12.0, zr - 0.9), mat=lt))
    o.append(sr.geo.box("l1_back_beam", (48, 1.8, 1.4), loc=(0, -12.0, zr - 0.9), mat=dk))
    for (x, y) in ((8, 6), (-6, 6), (8, -6), (-8, -6), (14, 0), (-14, 0)):
        o.append(sr.geo.cyl("l1_tank", 1.2, 5, loc=(x, y, zr - 1.0), rot=(0, 90, 0), verts=18, mat=mt))
    rnd = random.Random(7)
    for i in range(140):
        x, y = rnd.uniform(-21, 21), rnd.uniform(-12, 12)
        s = (rnd.uniform(0.5, 2.8), rnd.uniform(0.5, 2.8), rnd.uniform(0.3, 1.5) * (3.0 if i % 5 == 0 else 1.0))
        o.append(sr.geo.box("l1_ublk", s, loc=(x, y, zr - 0.8 - s[2] / 2), mat=(dk, lt, mt)[i % 3]))
    for i in range(16):      # pipe runs along X
        y = rnd.uniform(-11, 11)
        z = zr - rnd.uniform(0.3, 2.2)
        x0 = rnd.uniform(-20, 0)
        o.append(sr.geo.tube("l1_pipe", (x0, y, z), (x0 + rnd.uniform(8, 20), y, z), rnd.uniform(0.15, 0.35), 8, mat=mt))
    # lower deck hanging under the frame (film 1757: the platform reads ~10 m deep from below)
    o.append(sr.geo.box("l1_low_deck", (30, 16, 1.0), loc=(0, 0, zr - 5.5), mat=dk))
    for (x, y) in ((12, 7), (-12, 7), (12, -7), (-12, -7), (0, 7), (0, -7)):
        o.append(sr.geo.box("l1_low_post", (1.0, 1.0, 4.5), loc=(x, y, zr - 3.4), mat=mt))
    for i in range(40):
        x, y = rnd.uniform(-14, 14), rnd.uniform(-7.5, 7.5)
        sz = (rnd.uniform(0.6, 3.0), rnd.uniform(0.6, 3.0), rnd.uniform(0.4, 1.8))
        o.append(sr.geo.box("l1_low_blk", sz, loc=(x, y, zr - 6.0 - sz[2] / 2), mat=(dk, lt, mt)[i % 3]))
    for (x, y) in ((14, 8), (-14, 8), (14, -8), (-14, -8)):
        o.append(sr.geo.tube("l1_hanger", (x, y, zt + 0.5), (x, y, zr), 0.5, 8, mat=mt))
    return [sr.geo.join(o, "l1_underside")]


# ----------------------------------------------------------------------------- macro details
def build_macro_details(P):
    """1595-1631: bezel fasteners and worn rim, hull labels left of the porthole ('NO STEP' on the chamfer,
    'C-121' and a hatch outline lower down; film 1619/1631)."""
    out = []
    bolt = sr.mat.metal_dark("l1_bolt", rough=0.35)
    worn = sr.mat.hull_grey("l1_bezel_worn", value=0.09, wear=0.8)
    mx, mz, yf = P["MOD_X"], P["MOD_Z"], P["MOD_YF"]
    bw, bh = P["BEZ_W"] + 0.16, P["BEZ_H"] + 0.16
    n = 0
    for k in range(9):          # top / bottom rows
        x = mx - bw / 2 + bw * k / 8
        for z in (mz + bh / 2 + 0.06, mz - bh / 2 - 0.06):
            out.append(sr.geo.cyl("l1_bolt", 0.022, 0.02, loc=(x, yf + 0.01, z), rot=(90, 0, 0), verts=8, mat=bolt))
            n += 1
    for k in range(1, 4):
        z = mz - bh / 2 + bh * k / 4
        for x in (mx - bw / 2 - 0.06, mx + bw / 2 + 0.06):
            out.append(sr.geo.cyl("l1_bolt", 0.022, 0.02, loc=(x, yf + 0.01, z), rot=(90, 0, 0), verts=8, mat=bolt))
    # worn lighter lip of the bezel mouth
    lip_o = [(mx + a, yf + 0.004, mz + b) for a, b in _rr(P["BEZ_W"] + 0.03, P["BEZ_H"] + 0.03, P["BEZ_R"] + 0.01)]
    lip_i = [(mx + a, yf + 0.004, mz + b) for a, b in _rr(P["BEZ_W"] - 0.02, P["BEZ_H"] - 0.02, P["BEZ_R"] - 0.01)]
    lip_b = [(mx + a, yf - 0.03, mz + b) for a, b in _rr(P["BEZ_W"] - 0.04, P["BEZ_H"] - 0.04, P["BEZ_R"] - 0.01)]
    out.append(_ring_mesh("l1_bezel_lip", lip_o, lip_i, lip_b, worn))
    ink = sr.mat.paint("l1_stencil_ink", (0.05, 0.05, 0.05), wear=0.5)
    rot_ch = (90, 0, 135)        # faces the chamfer normal (+X+Y)/sqrt2
    for txt, (x, y, z), h in (("NO", (21.68, 11.40, 5.55), 0.13), ("STEP", (21.68, 11.40, 5.35), 0.13),
                              ("C-121", (19.62, 13.46, 4.10), 0.16)):
        out.append(sr.geo.label(txt, h, loc=(x + 0.01, y + 0.01, z), rot=rot_ch, mat=ink, extrude=0.002))
    # hatch outline on the chamfer (thin dark frame)
    cx, cz, w, h = 19.6, 3.55, 2.3, 1.6
    u = Vector((-1, 1, 0)).normalized()
    c = Vector((cx, 33.0 - cx, cz)) + Vector((1, 1, 0)).normalized() * 0.012
    for (du, dz, lw, lh) in ((0, h / 2, w, 0.03), (0, -h / 2, w, 0.03), (-w / 2, 0, 0.03, h), (w / 2, 0, 0.03, h)):
        p = c + u * du + Vector((0, 0, dz))
        out.append(sr.geo.box("l1_hatch", (lw, 0.01, lh), loc=tuple(p), rot=(0, 0, 135), mat=ink))
    return [sr.geo.join(out, "l1_macro_details")]


def _rr(w, h, r, seg=6):
    r = min(r, w / 2 - 1e-3, h / 2 - 1e-3)
    pts = []
    for cx, cz, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg)
            pts.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    return pts


# ----------------------------------------------------------------------------- dark mass 1750-1757
def build_dark_mass(P, key_visible, cam):
    """Large ragged dark smoke mass in the upper right at 1752-1757 (film). The camera drops ~3 m/frame
    here, so the mass is keyed in screen space (unprojected per frame) to cross the upper right."""
    out = []
    track = P["MASS_TRACK"]          # [(frame, (px, py)), ...]
    depth = P["MASS_DEPTH"]
    for k in range(5):
        off = Vector(((k - 2) * 5.0, (k % 2) * 4.0, ((k * 37) % 5 - 2) * 2.5))
        v = sr.fx.smoke_volume(f"l1_mass_{k}", (0, 0, 0), (16.0, 12.0, 12.0), P["MASS_DENSITY"],
                               rgb=(0.09, 0.1, 0.1), noise_scale=1.5, drift=(-4.0, 0, -6.0), ms=0.04, seed=31 + k * 7)
        for f, px in track:
            v.location = sr.proj.unproject(cam, f, px, depth) + off
            v.keyframe_insert("location", frame=f)
        key_visible(v, track[0][0], track[-1][0])
        out.append(v)
    return out


def trim_pod_bottoms(z_cut):
    """The film's pods end at the dark base band (z ~-5.6); the asset's base box and hood hang 2 m lower.
    Delete those vertices on the scene copies of the four pods."""
    import bmesh
    for tag in "ABCD":
        o = _obj(f"pod_{tag}")
        o.data = o.data.copy()
        bm = bmesh.new()
        bm.from_mesh(o.data)
        mw = o.matrix_world
        kill = [v for v in bm.verts if (mw @ v.co).z < z_cut]
        bmesh.ops.delete(bm, geom=kill, context='VERTS')
        bm.to_mesh(o.data)
        bm.free()
