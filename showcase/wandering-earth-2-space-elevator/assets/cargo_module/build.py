"""cargo_module: the long box-girder cargo module of l6_cargo (+ the station parts seen around it).

Built in the l6_cargo module-local frame (shots/l6_cargo/sfm/frame.json, units = sfm units ~0.8 m):
X long axis (+X = superstructure end), Y width (+Y = near side), Z up, roof deck top z = 0.
The shot parents the collection to its frame rig. Every number lives in layout.py and comes from a
traced line / triangulated anchor (shots/l6_cargo/LINES.md). PARTS.md lists every part.

    bash tools/bl.sh assets/cargo_module/build.py
"""
import math
import os
import random
import sys

sys.path.insert(0, r"D:\Craft\projects\shot-replica")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import sr  # noqa: E402
from sr.kit import _B  # noqa: E402  (library mesh builder: box/cyl/tube/bar/sphere -> one object)
import layout as L  # noqa: E402
import polish  # noqa: E402
import importlib  # noqa: E402
importlib.reload(L)

ASSET = "cargo_module"


# ----------------------------------------------------------------------------- materials
def materials():
    M = {}
    M["cushion"] = sr.mat.paint("cm_cushion", (0.70, 0.72, 0.70), rough=0.6, wear=0.45)
    M["cushion_dirty"] = sr.mat.hull_grey("cm_cushion_dirty", value=0.36, wear=0.85)
    M["cushion_bright"] = sr.mat.paint("cm_cushion_bright", (0.80, 0.82, 0.80), rough=0.55, wear=0.30)
    M["rib"] = sr.mat.paint("cm_rib", (0.75, 0.77, 0.75), rough=0.32, wear=0.4)
    M["deck"] = sr.mat.hull_grey("cm_deck", value=0.13, wear=0.7)
    M["side"] = sr.mat.hull_grey("cm_side", value=0.20, wear=0.8)
    M["side_pale"] = sr.mat.hull_grey("cm_side_pale", value=0.34, wear=0.85)
    M["frame"] = sr.mat.hull_grey("cm_frame", value=0.28, wear=0.6)
    M["recess"] = sr.mat.paint("cm_recess", (0.025, 0.032, 0.034), rough=0.6, wear=0.4)
    M["machine"] = sr.mat.metal_dark("cm_machine", rough=0.5)
    M["steel"] = sr.mat.paint("cm_steel", (0.42, 0.45, 0.45), rough=0.38, wear=0.45)
    M["white"] = sr.mat.hull_white("cm_white", wear=0.6, panel=1.0)
    M["pad"] = polish.surface("cm_deck_pads", (.15, .17, .17), .56, .14, .48, .064)
    M["blanket"] = polish.surface("cm_charcoal_quilt", (.072, .092, .099), .53, .08, .56, .034)
    M["strap"] = polish.surface("cm_webbing", (.070, .077, .070), .64)
    M["worn"] = polish.surface("cm_clipped_steel", (.34, .35, .32), .31, .50)
    M["can"] = polish.surface("cm_silver_sleeve", (.46, .49, .50), .29, .49, .31)
    polish.bounced_side(M["can"], (-.96,.27,0), .35)
    M["tower"] = polish.surface("cm_tower_skin", (.105, .134, .139), .45, .25, .43)
    polish.bounced_side(M["tower"], (-.76,.65,0), .40)
    M["cap"] = polish.surface("cm_graphite_lids", (.017,.024,.027), .72, specular=.055)
    M["dull_gold"] = polish.surface("cm_cap_inlay", (.068,.029,.004), .63, specular=.08)
    M["dark_cell"] = polish.surface("cm_dark_cells", (.040, .012, .001), .55, .02, specular=.08)
    M["light_cell"] = polish.surface("cm_amber_cells", (.11, .041, .005), .48, .04, specular=.12)
    M["pump"] = polish.surface("cm_gallery_pumps", (.19,.22,.22), .51,.15)
    polish.bounced_side(M["pump"], (.65,.76,0), .33)
    M["chassis"] = polish.surface("cm_gallery_chassis", (.095,.115,.115), .55,.10)
    polish.bounced_side(M["chassis"], (.65,.76,0), .25)
    M["yellow"] = sr.mat.paint("cm_yellow", (0.62, 0.42, 0.04), rough=0.5, wear=0.4)
    M["red"] = sr.mat.paint("cm_red", (0.42, 0.04, 0.02), rough=0.5, wear=0.3)
    M["ink"] = sr.mat.paint("cm_ink", (0.015, 0.018, 0.02), rough=0.6, wear=0.0)
    M["gold"] = polish.surface("cm_ochre_cells", (.069, .023, .002), .51,.02, specular=.10)
    M["gold_frame"] = sr.mat.paint("cm_gold_frame", (0.06, 0.04, 0.02), rough=0.5, wear=0.3)
    M["drum"] = polish.surface("cm_drum_graphite", (.085, .105, .108), .35, .41)
    polish.bounced_side(M["drum"], (-.96,.27,0), .31)
    M["drum_band"] = sr.mat.hull_grey("cm_drum_band", value=0.09, wear=0.5)
    M["lit"] = sr.mat.emit("cm_lit", (1.0, 0.72, 0.38), 4.0)
    return M


M = {}
OBJS = []


def keep(o):
    OBJS.append(o)
    return o


def bevel_mod(o, w=0.08, angle=40):
    m = o.modifiers.new("bevel", 'BEVEL')
    m.width = w
    m.segments = 1
    m.limit_method = 'ANGLE'
    m.angle_limit = math.radians(angle)
    m.harden_normals = False
    return o


# ----------------------------------------------------------------------------- roof
def roof_bays():
    """Bay list along X: (x_hi, x_lo, kind). Rib frames at BAY0 - k*BAY. Kinds: grid / dirty / bright / hatch."""
    rr = random.Random(5)
    bays = []
    ribs = list(L.RIBS)
    while ribs[-1] - L.BAY > L.X_FAR + 1:
        ribs.append(ribs[-1] - L.BAY)
    for x, xn in zip(ribs[:-1], ribs[1:]):
        kind = "grid"
        r = rr.random()
        if r < 0.18:
            kind = "dirty"
        elif r < 0.30:
            kind = "bright"
        for (a, b, kk) in L.ROOF_SPECIAL:
            if b - 0.1 <= (x + xn) / 2 <= a + 0.1:
                kind = kk
        bays.append((x, xn, kind))
    return bays


def build_roof():
    b = _B()
    rr = random.Random(11)
    y0, y1 = L.Y_FAR + 1.2, L.Y_NEAR - 0.6
    # deck plate under everything (the module top), ends at the superstructure
    b.box((L.X_SS - L.X_FAR, L.Y_NEAR - L.Y_FAR, 1.2), ((L.X_SS + L.X_FAR) / 2, (L.Y_NEAR + L.Y_FAR) / 2, -0.6), m=M["deck"])
    bays = roof_bays()
    for (xa, xb, kind) in bays:
        # rib frame (raised bright bar across the roof) at xa
        b.box((0.6, y1 - y0 + 1.0, 0.95), (xa, (y0 + y1) / 2, 0.47), m=M["rib"], bevel=0.08)
        b.box((0.9, y1 - y0 + 1.0, 0.18), (xa, (y0 + y1) / 2, 0.09), m=M["frame"])
        if kind == "hatch":
            continue
        ncol, nrow = L.CUSH_NX, L.CUSH_NY
        cw = (xa - xb - 0.6) / ncol
        ch = (y1 - y0) / nrow
        mat = {"grid": M["cushion"], "dirty": M["cushion_dirty"], "bright": M["cushion_bright"]}[kind]
        for i in range(ncol):
            for j in range(nrow):
                cx = xa - 0.3 - cw * (i + 0.5)
                cy = y0 + ch * (j + 0.5)
                h = 0.42 + rr.uniform(-0.05, 0.08)
                mm = mat
                q = rr.random()
                if kind == "grid" and q < 0.06:
                    mm = M["cushion_dirty"]
                elif kind == "grid" and q < 0.12:
                    mm = M["cushion_bright"]
                if q < .026:
                    b.box((cw-.12, ch-.16, .10), (cx,cy,.05), m=M["frame"])
                    for sign in (-1,1):
                        b.box((cw-.25,.09,.16), (cx,cy+ch*sign*.34,.13), m=M["worn"])
                else:
                    polish.roof_cover(b, M, cx, cy, cw, ch, h + rr.uniform(-.08,.25), mm, rr)
        # longitudinal seam frame between bays (thin strip along the near / far edges)
    for yy in (y0 - 0.5, y1 + 0.3):
        b.box((L.X_SS - L.X_FAR, 0.5, 0.5), ((L.X_SS + L.X_FAR) / 2, yy, 0.25), m=M["frame"])
    o = keep(b.finish("cm_roof"))
    return o


def build_roof_equipment():
    """Hatch boxes and fittings standing on the roof (traced: 2560 hatch, 2575-2595 dark strip)."""
    b = _B()
    for (xa, xb, kind) in L.ROOF_SPECIAL:
        if kind != "hatch":
            continue
        ln = xa - xb
        cx = (xa + xb) / 2
        yc = (L.Y_FAR + L.Y_NEAR) / 2 + 2.0
        w = (L.Y_NEAR - L.Y_FAR) * 0.62
        b.box((ln - 1.0, w, 1.6), (cx, yc, 0.8), m=M["side"], bevel=0.15)
        b.box((ln - 2.0, w - 1.2, 0.5), (cx, yc, 1.85), m=M["deck"], bevel=0.1)
        b.box((ln * 0.3, w * 0.25, 0.08), (cx + ln * 0.15, yc - w * 0.18, 2.12), m=M["yellow"])
        for s in (-1, 1):
            b.box((ln - 1.0, 0.4, 0.4), (cx, yc + s * (w / 2 + 0.3), 0.2), m=M["steel"])
        # cushions on the strip next to the hatch
    rr = random.Random(23)
    # small fittings scattered on the roof (vents, boxes, posts)
    for i in range(46):
        x = rr.uniform(L.X_FAR + 6, L.BAY0 - 3)
        y = rr.uniform(L.Y_FAR + 2, L.Y_NEAR - 2)
        if any(xb - 1 < x < xa + 1 for (xa, xb, k) in L.ROOF_SPECIAL):
            continue
        r = rr.random()
        if r < 0.4:
            b.box((rr.uniform(0.6, 1.6), rr.uniform(0.6, 1.4), rr.uniform(0.6, 1.4)), (x, y, 0.9), m=M["machine"])
        elif r < 0.7:
            b.cyl(rr.uniform(0.25, 0.5), rr.uniform(0.8, 2.0), (x, y, 1.0), m=M["steel"], verts=10)
        else:
            b.tube((x, y, 0.4), (x, y, rr.uniform(2.5, 5.0)), 0.07, m=M["steel"])
    o = keep(b.finish("cm_roof_equip"))
    return o


def build_railing():
    """Inverted-U handrail loops along the near roof edge (the bright 'loops' of 2535/2560) + bottom rail,
    and a plain rail along the far edge."""
    b = _B()
    y = L.Y_NEAR - 0.2
    x = L.X_SS - 0.8
    while x > L.X_FAR + 1:
        w = 1.0
        hgt = 1.15
        b.tube((x - w / 2, y, 0.3), (x - w / 2, y, hgt), 0.07, m=M["steel"], verts=6)
        b.tube((x + w / 2, y, 0.3), (x + w / 2, y, hgt), 0.07, m=M["steel"], verts=6)
        b.tube((x - w / 2, y, hgt), (x + w / 2, y, hgt), 0.07, m=M["steel"], verts=6)
        x -= L.RAIL_STEP
    b.tube((L.X_FAR + 1, y, 0.35), (L.X_SS, y, 0.35), 0.08, m=M["steel"], verts=6)
    b.tube((L.X_FAR + 1, y + 0.4, 0.15), (L.X_SS, y + 0.4, 0.15), 0.12, m=M["frame"], verts=6)
    yf = L.Y_FAR + 0.4
    x = L.X_SS - 1
    while x > L.X_FAR + 1:
        b.tube((x, yf, 0.0), (x, yf, 1.0), 0.06, m=M["steel"], verts=5)
        x -= 3.0
    b.tube((L.X_FAR + 1, yf, 1.0), (L.X_SS, yf, 1.0), 0.06, m=M["steel"], verts=5)
    return keep(b.finish("cm_railing"))


# ----------------------------------------------------------------------------- near side
def build_near_side():
    """Near (+Y) side, top to bottom (traced 2535/2547/2560): railing at the roof edge; under it an open
    gallery (dark floor at the upper ledge level, machinery, pipe runs, canisters, thin posts holding a top
    beam); the upper ledge with a row of bosses; a middle band of big pale plates with seams; the lower
    ledge; a darker lower band; the bottom ledge."""
    b = _B()
    rr = random.Random(31)
    x0, x1 = L.X_FAR, L.X_SIDE_END
    xm, xl = (x0 + x1) / 2, x1 - x0
    YS, YN = L.Y_SIDE, L.Y_NEAR
    ZG = L.Z_LEDGE1 + 0.6          # gallery floor
    # wall under the roof edge (back of the gallery) + gallery floor
    b.box((xl, 0.8, -ZG), (xm, YN + 0.4, ZG / 2), m=M["side"])
    b.box((xl, YS - YN, 0.6), (xm, (YS + YN) / 2, ZG - 0.3), m=M["recess"])
    # core box behind everything (closes the girder below the gallery)
    b.box((xl, YS - 3.0 - L.Y_FAR, ZG - L.Z_BOT), (xm, (YS - 3.0 + L.Y_FAR) / 2, (ZG + L.Z_BOT) / 2), m=M["recess"])
    # pipe runs along the back wall of the gallery
    for (yy, zz, r) in ((YN + 1.2, -1.6, 0.35), (YN + 1.3, -3.2, 0.25), (YN + 1.1, -5.6, 0.45), (YN + 2.0, ZG + 0.6, 0.3)):
        b.tube((x0 + 1, yy, zz), (x1 - 1, yy, zz), r, m=M["steel"] if r < 0.4 else M["side"], verts=8)
    # top beam (thin) at the outer edge + ledge beams
    b.box((xl, 0.7, 0.7), (xm, YS - 0.2, L.Z_SLOPE), m=M["frame"], bevel=0.08)
    for z, hgt, dep in ((L.Z_LEDGE1, 1.2, 2.4), (L.Z_LEDGE2, 1.0, 2.0), (L.Z_BOT + 0.6, 1.2, 1.6)):
        b.box((xl, dep, hgt), (xm, YS + dep / 2 - 0.6, z), m=M["frame"], bevel=0.12)
    x = x1 - 0.8
    while x > x0 + 0.5:
        b.cyl(0.45, 0.6, (x, YS + 1.85, L.Z_LEDGE1 + 0.1), r=(90, 0, 0), m=M["steel"], verts=10)
        x -= L.BOSS_STEP
    # gallery posts every POST_STEP/2 (thin), full-height frames every POST_STEP
    x = x1 - 0.5
    k = 0
    while x > x0:
        if k % 2 == 0:
            b.box((0.9, 1.4, L.Z_LEDGE1 - L.Z_BOT), (x, YS + 0.2, (L.Z_LEDGE1 + L.Z_BOT) / 2), m=M["frame"], bevel=0.1)
        b.box((0.8, 0.8, L.Z_SLOPE - ZG), (x, YS - 0.2, (L.Z_SLOPE + ZG) / 2), m=M["frame"])
        if rr.random() < 0.5:     # solid dark panel closing part of the gallery face
            b.box((L.POST_STEP / 2 - 0.6, 0.3, L.Z_SLOPE - ZG - 1.0), (x - L.POST_STEP / 4, YS - 0.4, (L.Z_SLOPE + ZG) / 2),
                  m=rr.choice((M["side"], M["deck"])), bevel=0.05)
        x -= L.POST_STEP / 2
        k += 1
    # machinery on the gallery floor (dense, dark, a few pale boxes catching light)
    x = x1 - 2
    while x > x0 + 2:
        w = rr.uniform(1.2, 4.5)
        h = rr.uniform(1.0, 5.5)
        d = rr.uniform(1.5, 5.0)
        y = rr.uniform(YN + 1.5 + d / 2, YS - 1.0 - d / 2) if YS - YN - 2.5 > d else (YS + YN) / 2
        mm = rr.choice((M["machine"], M["machine"], M["side"], M["side_pale"], M["steel"], M["deck"]))
        if rr.random() < 0.2:
            b.cyl(min(w, d) / 2, h, (x - w / 2, y, ZG + h / 2), m=mm, verts=12)
        else:
            b.box((w, d, h), (x - w / 2, y, ZG + h / 2), m=mm, bevel=0.06)
        x -= w + rr.uniform(0.3, 3.0)
    # middle band (big pale plates) and lower band (darker plates), between full-height frames
    posts = []
    x = x1 - 0.5
    while x > x0:
        posts.append(x)
        x -= L.POST_STEP
    for i in range(len(posts) - 1):
        xa, xb = posts[i] - 0.45, posts[i + 1] + 0.45
        cx, w = (xa + xb) / 2, xa - xb
        zm0, zm1 = L.Z_LEDGE2 + 0.5, L.Z_LEDGE1 - 0.6
        if rr.random() < 0.75:
            nsub = 2
            for s in range(nsub):
                sw = w / nsub
                sx = xb + sw * (s + 0.5)
                b.box((sw - 0.4, 0.5, zm1 - zm0 - 0.4), (sx, YS + 0.45, (zm0 + zm1) / 2),
                      m=rr.choice((M["side_pale"], M["side_pale"], M["side"])), bevel=0.15)
                b.box((sw - 0.6, 0.25, 0.3), (sx, YS + 0.8, zm0 + (zm1 - zm0) * rr.uniform(0.35, 0.65)), m=M["frame"])
                if rr.random() < 0.5:
                    b.box((rr.uniform(0.8, 2.0), 0.3, rr.uniform(0.8, 1.6)),
                          (sx + rr.uniform(-sw / 4, sw / 4), YS + 0.85, zm0 + rr.uniform(2, zm1 - zm0 - 2)), m=M["machine"])
        else:
            b.box((w, 0.4, zm1 - zm0), (cx, YS - 1.8, (zm0 + zm1) / 2), m=M["recess"])
            for k2 in range(int((zm1 - zm0) / 1.1)):
                b.box((w - 0.4, 0.9, 0.22), (cx, YS - 0.6, zm0 + 0.6 + k2 * 1.1), r=(-30, 0, 0), m=M["side"])
        zl0, zl1 = L.Z_BOT + 1.2, L.Z_LEDGE2 - 0.5
        b.box((w - 0.3, 0.45, zl1 - zl0 - 0.3), (cx, YS + 0.25, (zl0 + zl1) / 2), m=M["side"], bevel=0.1)
        for k2 in range(3):
            b.box((w - 0.8, 0.3, 0.25), (cx, YS + 0.55, zl0 + (k2 + 1) * (zl1 - zl0) / 4), m=M["frame"])
    # canisters / gripper units standing on the upper deck (white boxes with dark tops, 2511-2547)
    for (cx, cy, ztop) in L.CANISTERS:
        b.box((2.4, 2.4, 4.2), (cx, cy, ztop - 2.1), m=M["white"], bevel=0.2)
        b.box((2.7, 2.7, 0.5), (cx, cy, ztop - 0.1), m=M["steel"], bevel=0.1)
        b.box((1.4, 0.3, 1.2), (cx, cy + 1.25, ztop - 2.0), m=M["ink"])
        b.tube((cx, cy, ztop - 4.2), (cx, cy, L.Z_LEDGE1), 0.35, m=M["steel"])
    polish.gallery_equipment(b, M, L)
    polish.service_racks(b, M, L)
    o = keep(b.finish("cm_near_side"))
    return o


def build_far_side_bottom():
    b = _B()
    x0, x1 = L.X_FAR, L.X_SIDE_END
    xm, xl = (x0 + x1) / 2, x1 - x0
    b.box((xl, 1.0, -L.Z_BOT), (xm, L.Y_FAR - 0.2, L.Z_BOT / 2), m=M["side"])
    x = x1
    while x > x0:
        b.box((0.8, 1.0, -L.Z_BOT), (x, L.Y_FAR - 0.8, L.Z_BOT / 2), m=M["frame"])
        x -= L.POST_STEP
    b.box((xl, L.Y_SIDE - L.Y_FAR, 1.0), (xm, (L.Y_SIDE + L.Y_FAR) / 2, L.Z_BOT - 0.5), m=M["side"])
    return keep(b.finish("cm_far_side"))


# ----------------------------------------------------------------------------- superstructure (+X end)
def build_superstructure():
    b = _B()
    rr = random.Random(41)
    S = L.SS
    # base deck of the superstructure (continues the roof level)
    b.box((L.X_END - L.X_SS, L.Y_NEAR - L.Y_FAR, 1.4), ((L.X_END + L.X_SS) / 2, (L.Y_NEAR + L.Y_FAR) / 2, -0.7),
          m=M["deck"], bevel=0.1)
    # clutter over the whole superstructure deck (small boxes, pipes, conduits)
    for k in range(70):
        x = rr.uniform(L.X_SS + 1, L.X_END - 1)
        y = rr.uniform(L.Y_FAR + 1, L.Y_NEAR - 1)
        gw, gd, gh = rr.uniform(0.5, 2.2), rr.uniform(0.5, 2.0), rr.uniform(0.3, 1.6)
        b.box((gw, gd, gh), (x, y, gh / 2), m=rr.choice((M["machine"], M["steel"], M["side"], M["deck"])))
    for k in range(10):
        y = rr.uniform(L.Y_FAR + 1, L.Y_NEAR - 1)
        b.tube((L.X_SS + 1, y, 0.35), (L.X_END - 1, y + rr.uniform(-2, 2), 0.35), rr.uniform(0.12, 0.3), m=M["steel"])
    for (x0, x1, y0, y1, z0, z1, kind) in S["blocks"]:
        cx, cy, cz = (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2
        sx, sy, sz = x1 - x0, y1 - y0, z1 - z0
        if kind == "tray":       # dark tray with a raised rim and greebles inside
            b.box((sx, sy, 0.5), (cx, cy, z0 + 0.25), m=M["deck"])
            for (dx, dy, lx, ly) in ((0, sy / 2, sx, 0.5), (0, -sy / 2, sx, 0.5), (sx / 2, 0, 0.5, sy), (-sx / 2, 0, 0.5, sy)):
                b.box((lx, ly, sz), (cx + dx, cy + dy, cz), m=M["frame"], bevel=0.08)
            for k in range(int(sx * sy / 14)):
                gw, gd, gh = rr.uniform(0.6, 2.4), rr.uniform(0.6, 2.0), rr.uniform(0.3, sz * 0.9)
                b.box((gw, gd, gh), (rr.uniform(x0 + 1, x1 - 1), rr.uniform(y0 + 1, y1 - 1), z0 + 0.5 + gh / 2),
                      m=rr.choice((M["machine"], M["steel"], M["side"])))
        elif kind == "pad":      # quilted grey insulation pad on a dark block
            b.box((sx, sy, sz * 0.55), (cx, cy, z0 + sz * 0.275), m=M["deck"], bevel=0.1)
            nx_, ny_ = 1, max(1, int(sy / 7.0))
            for i in range(nx_):
                for j in range(ny_):
                    px_ = x0 + sx * (i + 0.5) / nx_
                    py_ = y0 + sy * (j + 0.5) / ny_
                    hh = sz * 0.5
                    polish.deck_pad(b, M, px_, py_, z0 + sz*.50 - .05,
                                    sx/nx_ - .25, sy/ny_ - .24, hh, int(px_*73 + py_*61))
        elif kind == "block":
            b.box((sx, sy, sz), (cx, cy, cz), m=M["side"], bevel=0.15)
            b.box((sx * 0.94, sy * 0.94, 0.25), (cx, cy, z1 + 0.1), m=M["frame"])
    # +X faces of every block: the 'wall of machinery panels with round ports' seen from below at 2475-2487
    for (x0, x1, y0, y1, z0, z1, kind) in S["blocks"]:
        ny = max(1, int((y1 - y0) / 2.2))
        for i in range(ny):
            yy = y0 + (y1 - y0) * (i + 0.5) / ny
            hz = z1 - z0
            q = rr.random()
            mm = rr.choice((M["side"], M["side_pale"], M["frame"], M["machine"]))
            b.box((0.3, (y1 - y0) / ny - 0.2, hz * 0.85), (x1 + 0.15, yy, z0 + hz / 2), m=mm, bevel=0.03)
            if q < 0.3 and hz > 1.2:
                b.cyl(min(hz, 2.0) * 0.28, 0.2, (x1 + 0.35, yy, z0 + hz / 2), r=(0, 90, 0), m=M["white"], verts=14)
                b.cyl(min(hz, 2.0) * 0.13, 0.25, (x1 + 0.4, yy, z0 + hz / 2), r=(0, 90, 0), m=M["ink"], verts=10)
            elif q < 0.55:
                for k in range(max(1, int(hz / 0.35))):
                    b.box((0.15, (y1 - y0) / ny - 0.5, 0.1), (x1 + 0.35, yy, z0 + 0.2 + k * 0.35), m=M["ink"])
    # tanks / mast / domes
    for d in S["cyls"]:
        x, y, r, z0, z1 = d["x"], d["y"], d["r"], d["z0"], d["z1"]
        b.cyl(r, z1 - z0, (x, y, (z0 + z1) / 2), m=M[d.get("m", "side")], verts=28)
        b.cyl(r * 1.06, 0.35, (x, y, z1 - 0.15), m=M["steel"], verts=28)
        for zz in d.get("bands", ()):
            b.cyl(r * 1.04, 0.3, (x, y, zz), m=M["drum_band"], verts=28)
        if d.get("cap"):
            b.cyl(r * 0.55, d["cap"], (x, y, z1 + d["cap"] / 2), m=M["steel"], verts=16)
    for (x, y, z, r) in S["domes"]:
        b.sphere(r, (x, y, z), m=M["side_pale"], seg=20, rings=10)
    # A-frame trusses between the tanks and the roof grid start (2523/2535)
    for (p0, p1) in S["struts"]:
        b.tube(p0, p1, 0.22, m=M["steel"], verts=8)
    polish.superstructure_fittings(b, M, L)
    o = keep(b.finish("cm_superstructure"))
    return o


def build_end_face():
    """+X end face of the module (x = X_END): quilted blanket blocks with round ports (2475-2511, 'MOREVFX'
    stencil left out: no invented text), frames, a ribbed tank, pipes."""
    b = _B()
    E = L.END
    for y0, y1, z0, z1, dx in E["blankets"]:
        cy, cz = (y0 + y1) / 2, (z0 + z1) / 2
        b.box((1.6 + dx, y1 - y0, z1 - z0), (L.X_END + (1.6 + dx) / 2, cy, cz), m=M["side"], bevel=0.2)
        polish.end_blanket(b, M, L, (y0, y1, z0, z1, dx))
    for (y, z, r) in E["ports"]:
        xx = L.X_END + E["port_x"]
        b.cyl(r, 0.3, (xx, y, z), r=(0, 90, 0), m=M["white"], verts=20)
        b.cyl(r * 0.45, 0.4, (xx + 0.1, y, z), r=(0, 90, 0), m=M["ink"], verts=16)
    for (y0, z0, y1, z1) in E["frames"]:
        b.bar((L.X_END + 2.5, y0, z0), (L.X_END + 2.5, y1, z1), 0.6, 0.6, m=M["steel"])
    polish.end_fittings(b, M, L)
    o = keep(b.finish("cm_end_face"))
    return o


# ----------------------------------------------------------------------------- far (-X) end
def build_far_section():
    """The -X third seen big at 2583-2600: louvred sloping side, raised light strip on the roof, lower box."""
    b = _B()
    F = L.FAR
    # louvred slope on the near side
    x0, x1 = F["louvre_x"]
    n = int((x1 - x0) / 1.1)
    for i in range(n):
        x = x0 + (i + 0.5) * (x1 - x0) / n
        b.box((0.5, 6.0, 9.0), (x, L.Y_SIDE + 1.0, -6.5), r=(35, 0, 0), m=M["side"])
    b.box((x1 - x0, 1.0, 12.0), ((x0 + x1) / 2, L.Y_SIDE - 1.5, -7.0), m=M["recess"])
    # raised light strip on the roof (bright panels in a frame)
    xs0, xs1 = F["strip_x"]
    y0, y1 = F["strip_y"]
    b.box((xs1 - xs0, y1 - y0, 1.0), ((xs0 + xs1) / 2, (y0 + y1) / 2, 0.9), m=M["side"], bevel=0.1)
    nx = int((xs1 - xs0) / 4.0)
    for i in range(nx):
        cx = xs0 + (i + 0.5) * (xs1 - xs0) / nx
        b.box(((xs1 - xs0) / nx - 0.5, (y1 - y0) - 1.0, 0.3), (cx, (y0 + y1) / 2, 1.5), m=M["cushion_bright"], bevel=0.1)
    # lower box under the near side (2590 (600-760, 470-540))
    for (bx0, bx1, by0, by1, bz0, bz1) in F["boxes"]:
        b.box((bx1 - bx0, by1 - by0, bz1 - bz0), ((bx0 + bx1) / 2, (by0 + by1) / 2, (bz0 + bz1) / 2), m=M["side"], bevel=0.3)
    return keep(b.finish("cm_far_section"))


def build_drum():
    b = _B()
    D = L.DRUM
    x, y, r, z0, z1 = D["x"], D["y"], D["r"], D["z0"], D["z1"]
    b.cyl(r, z1 - z0, (x, y, (z0 + z1) / 2), m=M["drum"], verts=64)
    for zz in D["bands"]:
        b.cyl(r * 1.015, 2.2, (x, y, zz), m=M["drum_band"], verts=64)
    # Vertical seams on the shoulders of the broad silver bands
    for k in range(16):
        a = 2 * math.pi * k / 32
        b.box((0.4, 0.5, z1 - z0 - 1), (x + (r + 0.1) * math.cos(a), y + (r + 0.1) * math.sin(a), (z0 + z1) / 2),
              r=(0, 0, math.degrees(a)), m=M["drum_band"])
    b.cyl(r * 1.02, 1.2, (x, y, z1 + 0.3), m=M["drum_band"], verts=64)
    b.cyl(r * 0.78, 1.0, (x, y, z1 + 1.0), m=M["gold"], verts=48)
    b.cyl(r * 0.5, 2.0, (x, y, z1 + 1.5), m=M["drum_band"], verts=32)
    # brackets / fittings around the top band
    for k in range(6):
        a = 2 * math.pi * (k + 0.3) / 6
        px, py = x + (r + 1.5) * math.cos(a), y + (r + 1.5) * math.sin(a)
        b.box((3.0, 3.0, 6.0), (px, py, z1 - 4), r=(0, 0, math.degrees(a)), m=M["white"], bevel=0.2)
    # struts down to the far end of the module
    for (p0, p1) in D["struts"]:
        b.tube(p0, p1, 0.6, m=M["steel"], verts=8)
    polish.drum_sleeves(b, M, D)
    polish.matte_lids(b, M["cap"], z1-.2)
    b.cyl(r*.43,.16,(x,y,z1+2.60),m=M["dull_gold"],verts=48)
    return keep(b.finish("cm_drum"))


def build_wings():
    objs = []
    for wd in L.WINGS:
        b = _B()
        p0, p1 = Vector(wd["p0"]), Vector(wd["p1"])
        u = (p1 - p0).normalized()
        v = Vector((0, 0, 1)).cross(u).normalized()
        n = u.cross(v)
        lx, ly = (p1 - p0).length, wd["width"]
        Rm = Matrix((u, v, n)).transposed()
        R = Matrix.Translation((p0 + p1) / 2) @ Rm.to_4x4()
        rot = tuple(math.degrees(a_) for a_ in Rm.to_euler('XYZ'))
        rr = random.Random(129)
        nx, ny = wd["cells"]
        cw, chh = lx / nx, ly / ny
        for i in range(nx):
            for j in range(ny):
                p = R @ Vector((-lx / 2 + cw * (i + 0.5), -ly / 2 + chh * (j + 0.5), 0))
                tilt = math.radians(2.5 * math.sin(i*.68) + rr.uniform(-1.6, 1.6))
                panel_rotation = Rm @ Matrix.Rotation(tilt, 3, 'Y')
                cell = rr.choices((M["gold"], M["dark_cell"], M["light_cell"]), (7,3,2))[0]
                b.box((cw - .19, chh - .40, .15), p, r=panel_rotation, m=cell)
                for offset in (-.22,.22):
                    b.box((.035, chh-.53, .025), p + panel_rotation @ Vector((cw*offset,0,.084)),
                          r=panel_rotation, m=M["dull_gold"])
        b.box((lx, .72, .42), R @ Vector((0,0,.07)), r=rot, m=M["gold_frame"])
        for s in (-1, 1):
            b.box((lx, 0.4, 0.3), R @ Vector((0, s * ly / 2, 0)), r=rot, m=M["gold_frame"])
        for i in range(nx + 1):
            b.box((0.3, ly, 0.25), R @ Vector((-lx / 2 + cw * i, 0, -0.05)), r=rot, m=M["gold_frame"])
        if wd.get("boom"):
            p0, p1 = wd["boom"]
            b.tube(p0, p1, 0.5, m=M["steel"], verts=8)
        objs.append(keep(b.finish("cm_wing_" + wd["name"])))
    return objs


def build_ueg_car():
    """Dark stepped elevator car hanging between the camera path and the module's +X end (2565-2595;
    T centre 2577+2589). 'UEG' is the film's own marking on its near face."""
    b = _B()
    U = L.UEG
    cx, cy, cz = U["c"]
    sx, sy, sz = U["size"]
    rr = random.Random(61)
    b.box((sx * .62, sy * .64, sz * 0.62), (cx, cy, cz - sz * 0.13), m=M["tower"], bevel=0.65)
    b.box((sx * .72, sy * .66, sz * 0.18), (cx, cy, cz + sz * 0.21), m=M["tower"], bevel=0.45)
    b.box((sx * .70, sy * .70, sz * 0.2), (cx, cy, cz + sz * 0.34), m=M["tower"], bevel=.50)
    b.box((sx * 0.5, sy * 0.4, sz * 0.05), (cx, cy, cz + sz * 0.52), m=M["tower"], bevel=0.2)
    for k in range(5):     # horizontal step bands on the body
        z = cz - sz * 0.45 + k * sz * 0.11
        b.box((sx * .68, sy * .69, 0.5), (cx, cy, z), m=M["frame"])
    for k in range(26):    # equipment boxes on the faces
        face = rr.choice((1, -1))
        w, h = rr.uniform(1.0, 4.0), rr.uniform(1.0, 4.0)
        b.box((w, 0.8, h), (cx + rr.uniform(-sx / 2 + 2, sx / 2 - 2), cy + face * (sy * .32 + 0.3),
                             cz + rr.uniform(-sz * 0.45, sz * 0.3)), m=rr.choice((M["machine"], M["side_pale"], M["steel"])))
        b.box((0.8, w, h), (cx + face * (sx * .31 + 0.3), cy + rr.uniform(-sy / 2 + 2, sy / 2 - 2),
                             cz + rr.uniform(-sz * 0.45, sz * 0.3)), m=rr.choice((M["machine"], M["side_pale"], M["steel"])))
    polish.tower_equipment(b, M, (sx,sy,sz), (cx,cy,cz))
    polish.matte_lids(b, M["cap"], cz + sz*.33)
    o = keep(b.finish("cm_ueg_car"))
    lab = sr.geo.label("UEG", sz * 0.07, loc=(cx - sx * 0.15, cy + sy * .35 + 0.4, cz - sz * 0.32), rot=(90, 0, 180),
                       mat=M["side_pale"])
    keep(lab)
    return o


def build_cargo_cube():
    """White bevelled cargo cube with recessed dark handles passing close at 2555-2568 (placed in the shot
    by unprojection, layout.CUBE)."""
    b = _B()
    cx, cy, cz = L.CUBE["c"]
    s = L.CUBE["s"]
    r = L.CUBE["rot"]
    R = Matrix.Translation(Vector((cx, cy, cz))) @ sr.util.euler_deg(r).to_matrix().to_4x4()
    b.box((s, s, s), (cx, cy, cz), r=r, m=M["white"], bevel=s * 0.12)
    for (n, u) in (((1, 0, 0), (0, 1, 0)), ((-1, 0, 0), (0, 1, 0)), ((0, 1, 0), (1, 0, 0)), ((0, -1, 0), (1, 0, 0)),
                   ((0, 0, 1), (1, 0, 0))):
        nv, uv = Vector(n), Vector(u)
        for sgn in (-1, 1):
            p = R @ (nv * (s / 2 + 0.01) + uv * sgn * s * 0.28)
            sz = [s * 0.08 if abs(c) > 0.5 else s * 0.3 for c in n]
            sz = [sz[i] if abs(u[i]) < 0.5 else s * 0.08 for i in range(3)]
            sz = [max(z, 0.05) for z in sz]
            b.box(sz, p, r=r, m=M["ink"])
    return keep(b.finish("cm_cargo_cube"))


# ----------------------------------------------------------------------------- build
def main():
    sr.scene.reset()
    global M
    M = materials()
    roof = build_roof()
    build_roof_equipment()
    build_railing()
    build_near_side()
    build_far_side_bottom()
    build_superstructure()
    build_end_face()
    build_far_section()
    build_drum()
    build_wings()
    build_ueg_car()
    build_cargo_cube()
    for o in OBJS:
        if o.name in ("cm_roof",):
            continue
        bevel_mod(o, 0.06)
    coll = sr.geo.collection(ASSET, OBJS)
    n = sum(len(o.data.vertices) for o in OBJS)
    print(f"[cargo_module] {len(OBJS)} objects, {n} verts")
    sr.asset.save(coll, ASSET)


main()
