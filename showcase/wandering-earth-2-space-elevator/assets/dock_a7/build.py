"""Asset dock_a7 — Ark station docking area A7 (shot l7_dock_a7), built in the shot's SfM frame.

Run:  bash tools/bl.sh assets/dock_a7/build.py
Out:  build/assets/dock_a7.blend (collection 'dock_a7'), load with sr.asset.load("dock_a7") at loc 0.

Coordinates are the l7 SfM model-0 frame (Z up, ~1 unit = 1 m by the drum size). Every position below
was read off triangulated traced points (shots/l7_dock_a7/LINES.json, LINES.md); the tower axis is
A = (17, 3). Part tree: assets/dock_a7/PARTS.md (every part there has a builder function here).
Picture first: detail sits on the faces the l7 camera sees (it circles from az ~+40 to ~-110, above).
"""
import math
import os
import random
import sys

sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
from mathutils import Matrix, Vector

import sr
from sr.kit import _B

# ----------------------------------------------------------------------------- layout (SfM units)
A = Vector((17.0, 3.0, 0.0))        # tower axis
R_DRUM = 24.0                       # drum outer skin
DRUM_Z = (2.2, 50.0)
DRUM_BANDS = (2.4, 8.8, 15.4, 22.0, 30.5, 37.4, 44.2, 49.6)
R_ROAD_OUT, ROAD_Z = 32.5, 30.5     # ring road (walkway) around the drum
COLLAR_Z = (-3.0, 1.0)
DECK_TOP, DECK_H, DECK_N = -3.0, 4.2, 11   # stacked ring decks below the drum
DECK_RIN = 13.0
DECK_W = 3.8                        # ring walkway width (open core inside)
DECK_C = Vector((16.5, 5.0, 0.0))   # deck stack centre (circle fit of the deck lips, z -36..-6)
# lattice frame: a hexagon (corners tracked at 2728-2760: az 175.2, -118.3, -56.4 about its centre),
# top chord on a plane tilted ~4 deg in the SfM frame (z = a x + b y + c through the three corners)
FRAME_C = Vector((19.85, 2.29, 0.0))
FRAME_RC = 44.75
FRAME_AZ = (176.0, 241.7, 303.6, 363.6, 423.6, 483.6)
FRAME_PLANE = (-0.0249, 0.07, -5.24)
FRAME_LOW_DZ = -16.0                # lower ring top chord, below the upper one
OCT_W, OCT_H = 2.4, 3.0
TOP_Z = 50.0
COL_C = Vector((19.5, 3.3, 0.0))     # column axis (its silhouette at 2774/2790/2804)
CONE = (20.0, 53.0, 14.0, 62.0)     # r0, z0, r1, z1
COL_R, COL_Z = 14.0, (62.0, 100.0)
ARMS_AZ = (-93.0, 148.0, 18.0)      # docking arms
ARM_Z = 47.6
TUNNEL_R, TUNNEL_END = 3.2, 82.0
OUTER_R, OUTER_Z = 86.0, 37.0       # outer ring with machinery
OUTER_Z_LOW = -15.0                 # lower outer ring (2760/2774 left arcs: r 82-96, z -10..-22)

M = {}


def mats():
    if M:
        return M
    k = sr.kit.mats()
    M.update(k)
    M["drum"] = sr.mat.hull_white("dock_drum", wear=0.65, panel=1.7)
    M["drum_core"] = sr.mat.paint("dock_drum_core", (0.06, 0.07, 0.07), rough=0.6, wear=0.3)
    M["white"] = sr.mat.hull_white("dock_white", wear=0.75, panel=1.2)
    M["truss"] = sr.mat.paint("dock_truss", (0.74, 0.76, 0.73), rough=0.42, wear=0.45)
    M["teal"] = sr.mat.hull_grey("dock_teal", value=0.05, wear=0.7)
    M["teal_mid"] = sr.mat.hull_grey("dock_teal_mid", value=0.10, wear=0.8)
    M["lip"] = sr.mat.paint("dock_lip", (0.28, 0.30, 0.29), rough=0.5, wear=0.7)
    M["grey"] = sr.mat.hull_grey("dock_grey", value=0.2, wear=0.8)
    M["wire"] = sr.mat.paint("dock_wire", (0.55, 0.57, 0.55), rough=0.35, wear=0.1)
    M["gold"] = sr.mat.paint("dock_gold", (0.62, 0.40, 0.09), rough=0.32, wear=0.3)
    M["lit"] = sr.mat.emit("dock_lit", (1.0, 0.72, 0.42), 1.2)
    M["floor"] = sr.mat.hull_grey("dock_floor", value=0.018, wear=0.5)
    M["lit_cool"] = sr.mat.emit("dock_lit_cool", (0.8, 0.86, 0.84), 0.9)
    return M


def P(r, az, z, c=None):
    a = math.radians(az)
    c = A if c is None else c
    return Vector((c.x + r * math.cos(a), c.y + r * math.sin(a), z))


def Rz(az):
    return (0.0, 0.0, az)


def rbox(b, r, az, z, size, m, tilt=0.0, c=None):
    """box at polar (r, az, z) about c (default tower axis); local x radial, y tangential, z up."""
    b.box(size, P(r, az, z, c), (0.0, tilt, az), m)


def frame_z(p):
    a, bb, c = FRAME_PLANE
    return a * p.x + bb * p.y + c


def frame_corner(i, dz=0.0):
    a = math.radians(FRAME_AZ[i % 6])
    p = Vector((FRAME_C.x + FRAME_RC * math.cos(a), FRAME_C.y + FRAME_RC * math.sin(a), 0.0))
    p.z = frame_z(p) + dz
    return p


def ring_of_boxes(b, r, z, n, radial, height, m, a0=0.0, a1=360.0, fill=1.02):
    span = a1 - a0
    seg = 2 * math.pi * r * (span / 360.0) / n * fill
    for i in range(n):
        az = a0 + span * (i + 0.5) / n
        rbox(b, r, az, z, (radial, seg, height), m)


def ring_rail(b, r, z, n, w, m, a0=0.0, a1=360.0):
    for i in range(n):
        b0 = a0 + (a1 - a0) * i / n
        b1 = a0 + (a1 - a0) * (i + 1) / n
        b.bar(P(r, b0, z), P(r, b1, z), w, w, m)


def box_truss(b, p0, p1, w, h, m, bay=None, chord=0.26, web=0.15, up=(0, 0, 1), gussets=True,
              top_x=True):
    """Rectangular lattice girder p0->p1: 4 chords, verticals and Warren diagonals on both side
    faces, battens + alternating diagonals on top/bottom, gusset plates at the side nodes."""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    L = d.length
    if L < 1e-6:
        return
    x = d.normalized()
    u = Vector(up)
    if abs(x.dot(u.normalized())) > 0.98:
        u = Vector((1, 0, 0)) if abs(x.x) < 0.9 else Vector((0, 1, 0))
    y = u.cross(x).normalized()
    z = x.cross(y)
    nb = max(1, round(L / (bay or h * 1.05)))
    cs = [(-1, -1), (1, -1), (1, 1), (-1, 1)]     # (y sign, z sign)
    cor = [y * (a * w / 2) + z * (c * h / 2) for a, c in cs]
    for c in cor:
        b.bar(p0 + c, p1 + c, chord, chord, m, up=z)
    R = Matrix((x, y, z)).transposed()
    for i in range(nb + 1):
        s = p0 + x * (L * i / nb)
        # verticals on both side faces, battens top and bottom
        b.bar(s + cor[0], s + cor[3], web, web, m, up=x)
        b.bar(s + cor[1], s + cor[2], web, web, m, up=x)
        b.bar(s + cor[0], s + cor[1], web, web, m, up=x)
        b.bar(s + cor[3], s + cor[2], web, web, m, up=x)
        if gussets:
            for sy in (-1, 1):
                for sz in (-1, 1):
                    b.box((chord * 3.2, chord * 0.5, chord * 3.2),
                          s + y * (sy * (w / 2 + chord * 0.2)) + z * (sz * (h / 2 - chord * 1.2)), R, m)
    for i in range(nb):
        s0, s1 = p0 + x * (L * i / nb), p0 + x * (L * (i + 1) / nb)
        flip = i % 2
        for (lo, hi) in ((0, 3), (1, 2)):           # side faces: Warren
            a, c = (cor[lo], cor[hi]) if not flip else (cor[hi], cor[lo])
            b.bar(s0 + a, s1 + c, web, web, m, up=y)
        if top_x:
            a, c = (cor[3], cor[2]) if not flip else (cor[2], cor[3])
            b.bar(s0 + a, s1 + c, web * 0.8, web * 0.8, m, up=z)


# ----------------------------------------------------------------------------- drum
def build_drum():
    """Ribbed white drum z 2.2..50: dark core, 128 tall panel strips per tier between the thin bands
    (seams read as fine dark lines, every 8th strip a darker grey one), red marking plates with a white
    number field at z ~6, black arrows at z ~13, a few hatches."""
    m = mats()
    b = _B()
    rnd = random.Random(1)
    z0, z1 = DRUM_Z
    b.cyl(R_DRUM - 0.45, z1 - z0, A + Vector((0, 0, (z0 + z1) / 2)), m=m["drum_core"], verts=128)
    ncol = 128
    seg = 2 * math.pi * R_DRUM / ncol
    tiers = list(zip(DRUM_BANDS[:-1], DRUM_BANDS[1:]))
    for (ta, tb) in tiers:
        hgt = tb - ta - 0.22
        for k in range(ncol):
            az = 360.0 * k / ncol
            off = rnd.choice((0.0, 0.0, 0.0, 0.04, 0.08))
            mat = m["drum"] if k % 16 else m["grey"]
            rbox(b, R_DRUM - 0.18 + off, az, (ta + tb) / 2, (0.36, seg * 0.93, hgt), mat)
            if rnd.random() < 0.12:
                zz = ta + hgt * rnd.uniform(0.3, 0.7)
                rbox(b, R_DRUM + 0.02 + off, az, zz, (0.06, seg * 0.95, 0.06), m["drum_core"])
            if rnd.random() < 0.025:
                rbox(b, R_DRUM + 0.04 + off, az, ta + hgt * rnd.uniform(0.2, 0.8), (0.06, seg * 0.6, 0.5), m["teal"])
    for zb in DRUM_BANDS:
        b.cyl(R_DRUM + 0.06, 0.22, A + Vector((0, 0, zb)), m=m["white"], verts=128)
    reds = [(-173.0, 6.3), (-145.0, 6.0), (-117.0, 6.2), (-89.0, 6.0), (-201.0, 6.2), (-61.0, 6.1),
            (-173.0, 40.5), (-131.0, 40.5), (-95.0, 40.6), (160.0, 40.5)]
    for az, z in reds:
        rbox(b, R_DRUM + 0.1, az, z, (0.1, 1.35, 0.78), m["red"])
        rbox(b, R_DRUM + 0.16, az, z - 0.05, (0.06, 0.85, 0.3), m["white"])
    for az in (-158.0, -130.0, -102.0, 174.0):
        rbox(b, R_DRUM + 0.12, az, 13.0, (0.06, 0.9, 0.16), m["ink"])
        for s in (1, -1):
            rbox(b, R_DRUM + 0.12, az + 0.9, 13.0 + s * 0.17, (0.06, 0.5, 0.12), m["ink"])
    return b.finish("drum", angle=30)


def build_drum_cage():
    """Upper drum (z 31..50): outer cage of posts and rails, hazard boxes (2760, 2774)."""
    m = mats()
    b = _B()
    for k in range(64):
        az = 360.0 * k / 64
        b.bar(P(R_DRUM + 0.7, az, 31.2), P(R_DRUM + 0.7, az, 49.4), 0.2, 0.25, m["teal_mid"])
    for z in (33.6, 37.0, 40.4, 43.8, 47.2):
        ring_rail(b, R_DRUM + 0.75, z, 96, 0.16, m["teal_mid"])
    rnd = random.Random(4)
    for i in range(22):
        az = rnd.uniform(-180, 180)
        z = rnd.choice((33.6, 44.2, 47.2))
        rbox(b, R_DRUM + 0.9, az, z, (0.3, 1.6, 0.45), m["yellow"])
        rbox(b, R_DRUM + 0.95, az + 1.2, z, (0.3, 0.6, 0.45), m["ink"])
    return b.finish("drum_cage", angle=30)


def build_drum_cables(azs):
    """Dark vertical cables hanging along the drum front (pairs; seen as black lines at 2740)."""
    m = mats()
    b = _B()
    for az, pair in azs:
        for j in range(2 if pair else 1):
            a = az + j * 2.0
            b.tube(P(R_DRUM + 1.4, a, 2.4), P(R_DRUM + 1.4, a, 50.0), 0.13, m["ink"], verts=6)
            b.box((0.5, 0.5, 0.7), P(R_DRUM + 1.4, a, 2.4), Rz(a), m["teal_mid"])
    return b.finish("drum_cables", angle=30)


def build_collar():
    """Drum bottom collar z -3..1: white blocks, recess ring, wire lugs."""
    m = mats()
    b = _B()
    b.cyl(R_DRUM - 0.2, 5.2, A + Vector((0, 0, -0.4)), m=m["teal"], verts=96)
    for k in range(36):
        az = 360.0 * k / 36
        rbox(b, R_DRUM - 0.3, az, 0.4, (1.4, 3.4, 2.6), m["white"])
        rbox(b, R_DRUM + 0.4, az + 5.0, -1.6, (0.6, 0.9, 1.2), m["teal_mid"])
        rbox(b, R_DRUM + 0.1, az + 5.0, 1.9, (1.4, 0.5, 0.5), m["grey"])
    b.cyl(R_DRUM + 0.3, 0.4, A + Vector((0, 0, 2.0)), m=m["lip"], verts=128)
    return b.finish("collar", angle=30)


# ----------------------------------------------------------------------------- stacked ring decks
def deck_rout(k):
    """outer radius of deck level k (0 = top): stepped profile, read off 2650-2710."""
    prof = (22.4, 23.6, 22.6, 21.6, 22.4, 23.0, 22.4, 22.8, 21.8, 21.4, 20.6)
    return prof[k % len(prof)]


def build_decks():
    """Stacked ring decks under the drum, z -3..-45 (2610-2760): every level a ring walkway ~5 wide
    (dark floor, pale worn outer lip, railing, inner fascia), chunky machinery and white lit boxes on
    the rings, brackets under them; an open core with a central shaft, radial struts and a radial
    'spider' under the drum bottom (2740: hub column and dark spokes seen through the core)."""
    from functools import partial
    rbox = partial(globals()["rbox"], c=DECK_C)
    P = partial(globals()["P"], c=DECK_C)
    m = mats()
    rnd = random.Random(7)
    b = _B()
    n = 120
    for k in range(DECK_N):
        ztop = DECK_TOP - k * DECK_H
        ro = deck_rout(k)
        ri = ro - DECK_W
        seg = 2 * math.pi * ro / n
        for i in range(n):
            az = 360.0 * (i + 0.5) / n
            rbox(b, (ri + ro) / 2, az, ztop - 0.3, (ro - ri, seg * 1.03, 0.55), m["floor"])
            rbox(b, ro + 0.05, az, ztop - 0.25, (0.35, seg * 1.03, 0.85), m["lip"])
            rbox(b, ri - 0.1, az, ztop - 0.9, (0.3, seg * ri / ro * 1.03, 1.8), m["teal"])
            if i % 2 == 0:
                rbox(b, ro - 0.1, az, ztop + 0.55, (0.1, 0.1, 1.1), m["lip"])
            rbox(b, ro - 0.1, az, ztop + 1.1, (0.07, seg * 1.03, 0.07), m["lip"])
            rbox(b, ro - 0.1, az, ztop + 0.6, (0.06, seg * 1.03, 0.06), m["lip"])
            if i % 5 == 0:
                # bracket under the slab + hanger to the level below
                b.bar(P(ro - 0.4, az, ztop - 0.6), P(ri + 0.3, az, ztop - 2.8), 0.3, 0.3, m["teal"])
                rbox(b, ri + 0.6, az, ztop - DECK_H / 2 - 0.3, (0.45, 0.45, DECK_H - 0.6), m["teal_mid"])
        # machinery on the ring: dense, chunky, mostly dark, some white
        for j in range(70):
            az = rnd.uniform(0, 360)
            r = rnd.uniform(ri + 0.6, ro - 0.8)
            u = rnd.random()
            if u < 0.40:
                s = (rnd.uniform(1.0, 2.6), rnd.uniform(1.0, 3.6), rnd.uniform(0.8, 2.6))
                rbox(b, r, az, ztop + s[2] / 2, s, rnd.choice((m["grey"], m["teal_mid"], m["teal"], m["teal"])))
            elif u < 0.60:
                rr = rnd.uniform(0.35, 0.9)
                L = rnd.uniform(1.5, 5.0)
                p = P(r, az, ztop + rr + 0.05)
                t = Vector((-math.sin(math.radians(az)), math.cos(math.radians(az)), 0))
                b.tube(p - t * L / 2, p + t * L / 2, rr, rnd.choice((m["grey"], m["teal_mid"])), verts=12)
            elif u < 0.72:
                h = rnd.uniform(1.4, 2.6)
                rbox(b, r, az, ztop + h / 2, (2.0, rnd.uniform(1.8, 3.2), h), m["white"])
                rbox(b, r + 1.02, az, ztop + h * 0.55, (0.08, 1.0, h * 0.35), m["teal"])
            elif u < 0.73:
                rbox(b, ro - 0.3, az, ztop + 0.5, (0.1, 0.7, 0.35), m["lit"])
            elif u < 0.80:
                s = (rnd.uniform(1.5, 3.0), rnd.uniform(2.0, 4.5), rnd.uniform(1.5, 3.2))
                rbox(b, r, az, ztop + s[2] / 2, s, m["grey"])
            else:
                rr = rnd.uniform(0.4, 0.9)
                b.cyl(rr, rnd.uniform(1.2, 3.0), P(r, az, ztop + 1.0), m=m["teal_mid"], verts=12)
    # the white box rows (2690-2700 lit box row on level 2, 2650-2670 lower-right cluster)
    for (k, a0, a1, cnt) in ((2, 112.0, 165.0, 10), (7, 95.0, 145.0, 9), (6, 100.0, 140.0, 6),
                             (8, 105.0, 135.0, 5), (1, 120.0, 165.0, 6)):
        ztop = DECK_TOP - k * DECK_H
        ro = deck_rout(k)
        for j in range(cnt):
            az = a0 + (a1 - a0) * (j + 0.5) / cnt + rnd.uniform(-1.0, 1.0)
            w = rnd.uniform(2.2, 3.2)
            h = rnd.uniform(1.6, 2.4)
            rbox(b, ro - 1.4, az, ztop + h / 2, (2.2, w, h), m["white"])
            rbox(b, ro - 0.28, az, ztop + h * 0.5, (0.1, w * 0.6, h * 0.3), m["teal"])
            if rnd.random() < 0.5:
                rbox(b, ro - 1.4, az, ztop + h + 0.3, (1.5, w * 0.7, 0.6), m["grey"])
    # central shaft, radial struts at several levels, spider under the drum
    zb = DECK_TOP - DECK_N * DECK_H
    b.cyl(4.0, DECK_TOP - zb + 3.0, DECK_C + Vector((0, 0, (DECK_TOP + zb) / 2 + 1.5)), m=m["grey"], verts=24)
    for z in range(int(zb), int(DECK_TOP), 6):
        b.cyl(4.5, 0.6, DECK_C + Vector((0, 0, z)), m=m["teal_mid"], verts=24)
    for k in (0, 3, 6, 9):
        ztop = DECK_TOP - k * DECK_H
        ri = deck_rout(k) - DECK_W
        for i in range(8):
            az = 45.0 * i + 22.5 * (k % 2)
            b.bar(P(4.2, az, ztop - 1.0), P(ri, az, ztop - 1.0), 0.7, 0.9, m["teal_mid"])
            b.bar(P(4.2, az, ztop - 3.6), P(ri, az, ztop - 1.2), 0.35, 0.35, m["teal"])
    for i in range(12):
        az = 30.0 * i + 15
        b.bar(P(3.0, az, -2.2), Vector((A.x, A.y, 0)) + Vector((math.cos(math.radians(az)), math.sin(math.radians(az)), 0)) * (R_DRUM - 1.5) + Vector((0, 0, 0.2)),
              0.6, 0.8, m["teal_mid"])
        b.bar(P(4.0, az, -9.0), Vector((A.x, A.y, 0)) + Vector((math.cos(math.radians(az)), math.sin(math.radians(az)), 0)) * (R_DRUM - 4.0) + Vector((0, 0, -0.4)),
              0.4, 0.4, m["teal"])
    b.cyl(5.5, 2.5, DECK_C + Vector((0, 0, -2.0)), m=m["grey"], verts=24)
    return b.finish("decks", angle=30)


def build_deck_bundles():
    """Cable bundles and pipes running down the deck faces (dark, 2700-2720)."""
    from functools import partial
    P = partial(globals()["P"], c=DECK_C)
    m = mats()
    rnd = random.Random(11)
    b = _B()
    for i in range(40):
        az = rnd.uniform(0, 360)
        r = rnd.uniform(16.5, 21.0)
        z0 = rnd.uniform(-48, -20)
        z1 = rnd.uniform(-12, -3)
        for j in range(rnd.randint(1, 4)):
            b.tube(P(r + j * 0.35, az + j * 0.8, z0), P(r + j * 0.35, az + j * 0.8, z1), rnd.uniform(0.12, 0.3),
                   m["cable"], verts=6)
    return b.finish("deck_bundles", angle=30)


# ----------------------------------------------------------------------------- octagon frame
def side_pts(i, t, dz=0.0):
    p0, p1 = frame_corner(i), frame_corner(i + 1)
    p = p0.lerp(p1, t)
    p.z = frame_z(p) + dz
    return p


def side_frame(i):
    """(tangent, outward normal) of hexagon side i (corner i -> i+1)."""
    p0, p1 = frame_corner(i), frame_corner(i + 1)
    t = Vector((p1.x - p0.x, p1.y - p0.y, 0)).normalized()
    n = Vector((t.y, -t.x, 0))
    mid = (p0 + p1) / 2
    if n.dot(Vector((mid.x - FRAME_C.x, mid.y - FRAME_C.y, 0))) < 0:
        n = -n
    return t, n


def build_frame():
    """Hexagonal white lattice frame around the drum base (the lead's 'octagon'; three sides are seen
    at once at 2728-2760 and the tracked corners are 60-66 deg apart): box trusses with gussets along
    the six sides (top chord on the measured tilted plane), walkway grating on top, chunky corner
    nodes, vertical truss legs hanging from the side middles."""
    m = mats()
    b = _B()
    # lower ring (SfM points z -30..-18 fit the same 60-deg polygon; the truss crossing 2655-2670)
    for i in range(6):
        p0, p1 = frame_corner(i, FRAME_LOW_DZ - OCT_H / 2), frame_corner(i + 1, FRAME_LOW_DZ - OCT_H / 2)
        d = (p1 - p0).normalized()
        box_truss(b, p0 + d * 1.8, p1 - d * 1.8, OCT_W, OCT_H, m["truss"], bay=3.1)
        c = frame_corner(i, FRAME_LOW_DZ - OCT_H / 2)
        b.box((3.6, 3.6, OCT_H + 0.6), c, (0, 0, FRAME_AZ[i]), m["white"])
        # corner post between the two rings
        top, bot = frame_corner(i, -OCT_H - 0.4), frame_corner(i, FRAME_LOW_DZ + 0.2)
        box_truss(b, top, bot, 1.8, 1.8, m["truss"], bay=2.8, up=(math.cos(math.radians(FRAME_AZ[i])),
                                                               math.sin(math.radians(FRAME_AZ[i])), 0))
    for i in range(6):
        p0, p1 = frame_corner(i, -OCT_H / 2), frame_corner(i + 1, -OCT_H / 2)
        d = (p1 - p0).normalized()
        box_truss(b, p0 + d * 1.8, p1 - d * 1.8, OCT_W, OCT_H, m["truss"], bay=3.1)
        mid = (p0 + p1) / 2
        L = (p1 - p0).length - 3.6
        ang = math.degrees(math.atan2(d.y, d.x))
        b.box((L, OCT_W * 0.8, 0.08), mid + Vector((0, 0, OCT_H / 2 + 0.05)), (0, 0, ang), m["grey"])
        # hazard plates on the outer face every few bays
        t, n = side_frame(i)
        for j in range(1, 6):
            q = p0.lerp(p1, j / 6) + n * (OCT_W / 2 + 0.25) + Vector((0, 0, OCT_H / 2 - 0.3))
            b.box((1.2, 0.08, 0.35), q, (0, 0, ang), m["yellow"] if j % 2 else m["ink"])
    for i in range(6):
        c = frame_corner(i, -OCT_H / 2)
        az = FRAME_AZ[i]
        b.box((3.8, 3.8, OCT_H + 0.8), c, (0, 0, az), m["white"])
        b.box((1.3, 4.0, 1.0), c + Vector((0, 0, OCT_H / 2 + 0.5)), (0, 0, az), m["teal_mid"])
        b.box((2.0, 2.0, 1.6), c + Vector((0, 0, -OCT_H / 2 - 1.0)), (0, 0, az), m["grey"])
    return b.finish("frame", angle=30)


def build_frame_modules():
    """White modules and walls hung on the frame: the ribbed white wall under side 5 (2690), the box
    module outboard of side 1 (2740 right), gold panels, the outboard cylinder module (2760 left)."""
    m = mats()
    b = _B()
    rnd = random.Random(21)
    bw = _B()
    # ribbed white walls hanging under sides 5 (2690) and 0
    for (i, t0, t1, zdrop0, zdrop1) in ((5, 0.08, 0.92, 5.0, 22.0), (0, 0.15, 0.45, 4.0, 14.0)):
        t, n = side_frame(i)
        ang = math.degrees(math.atan2(t.y, t.x))
        nn = 16
        for j in range(nn):
            ta = t0 + (t1 - t0) * j / nn
            tb = t0 + (t1 - t0) * (j + 1) / nn
            pa, pb = side_pts(i, ta), side_pts(i, tb)
            mid = (pa + pb) / 2 - n * 1.6
            w = (pb - pa).length
            z0, z1 = mid.z - zdrop0, mid.z - zdrop1
            bw.box((w * 0.94, 1.8, z0 - z1), Vector((mid.x, mid.y, (z0 + z1) / 2)), (0, 0, ang), m["white"])
            bw.box((0.35, 2.4, z0 - z1), Vector((pb.x, pb.y, (z0 + z1) / 2)) - n * 1.6, (0, 0, ang), m["white"])
            if rnd.random() < 0.35:
                bw.box((w * 0.5, 0.2, 1.4), Vector((mid.x, mid.y, z0 - rnd.uniform(2, z0 - z1 - 2))) + n * 0.95,
                      (0, 0, ang), m["grey"])
        for frac in (0.0, 0.45):
            pa, pb = side_pts(i, t0), side_pts(i, t1)
            mid = (pa + pb) / 2 - n * 1.5
            zz = mid.z - zdrop0 - (zdrop1 - zdrop0) * frac - 0.3
            bw.box(((pb - pa).length, 1.95, 0.55), Vector((mid.x, mid.y, zz)), (0, 0, ang), m["teal"])
    # big box module outboard of side 1 (2740 right: top-left corner traced at (22.97,-41.16,-12.36))
    t, n = side_frame(1)
    ang = math.degrees(math.atan2(t.y, t.x))
    for (cx, cy, cz, s) in ((19.5, -48.0, -16.4, (12.0, 10.0, 7.6)),):
        c = Vector((cx, cy, cz))
        b.box(s, c, (0, 0, ang), m["white"])
        for k in range(5):
            q = c + t * (-s[0] / 2 + s[0] * (k + 0.5) / 5) - n * (s[1] / 2 + 0.06)
            b.box((s[0] / 5 * 0.85, 0.12, s[2] * 0.8), q, (0, 0, ang), rnd.choice((m["white"], m["grey"], m["white"])))
            b.box((s[0] / 5 * 0.85, s[1] * 0.85, 0.14), c + t * (-s[0] / 2 + s[0] * (k + 0.5) / 5) + Vector((0, 0, s[2] / 2 + 0.05)),
                  (0, 0, ang), rnd.choice((m["white"], m["grey"])))
        for sy in (-1, 1):
            for sz in (-1, 1):
                q = c + n * sy * (s[1] / 2 + 0.15) + Vector((0, 0, sz * (s[2] / 2 + 0.15)))
                b.bar(q - t * s[0] / 2, q + t * s[0] / 2, 0.26, 0.26, m["truss"])
                q2 = c + t * sy * (s[0] / 2 + 0.15) + Vector((0, 0, sz * (s[2] / 2 + 0.15)))
                b.bar(q2 - n * s[1] / 2, q2 + n * s[1] / 2, 0.26, 0.26, m["truss"])
        b.box((s[0] * 0.3, 0.2, s[2] * 0.3), c - n * (s[1] / 2 + 0.15) + t * s[0] * 0.25, (0, 0, ang), m["gold"])
    # machinery cluster on the inner side of side 1 near c2 (2740 x 900-1100): crane post, white
    # boxes (traced (27.3,-29.0,-8.8)), small canisters
    t1, n1 = side_frame(1)
    ang1 = math.degrees(math.atan2(t1.y, t1.x))
    box_truss(b, Vector((27.0, -31.0, -9.0)), Vector((27.0, -31.0, 24.0)), 1.0, 1.0, m["truss"], bay=1.8, chord=0.18, web=0.1,
              up=tuple(n1))
    for (x, y, z, s, mm) in ((27.3, -29.0, -7.6, (3.2, 2.4, 2.6), "white"), (24.0, -30.0, -5.6, (2.4, 2.0, 1.6), "white"),
                             (10.0, -33.6, -6.4, (3.6, 2.2, 2.2), "white"), (6.0, -33.4, -7.2, (2.6, 2.0, 1.8), "grey"),
                             (14.0, -32.8, -4.8, (2.0, 1.6, 1.4), "white"), (30.5, -30.5, -2.0, (2.0, 2.0, 2.4), "grey"),
                             (27.2, -30.6, 4.0, (2.4, 2.2, 3.0), "white"), (27.4, -30.2, 12.0, (2.0, 1.8, 2.2), "white")):
        b.box(s, Vector((x, y, z)), (0, 0, ang1), m[mm])
        b.box((s[0] * 0.6, 0.1, s[2] * 0.3), Vector((x, y, z)) - n1 * (s[1] / 2 + 0.03), (0, 0, ang1), m["teal"])
    for (x, y, z0, z1, r) in ((3.0, -33.0, -10.0, -5.0, 0.9), (8.0, -32.0, -11.0, -6.5, 0.7)):
        b.cyl(r, z1 - z0, Vector((x, y, (z0 + z1) / 2)), m=m["white"], verts=16)
    b.box((2.6, 0.3, 7.5), Vector((19.0, -30.6, -10.5)), (0, 0, ang1), m["gold"])
    b.box((3.0, 0.5, 8.0), Vector((19.0, -30.2, -10.5)), (0, 0, ang1), m["teal_mid"])
    # gold foil panels inside the frame (2740 x 900-1000, traced (22.26,-29.36,-13.31))
    for (x, y, z, h) in ((22.3, -29.4, -12.0, 5.5), (25.0, -31.5, -6.5, 3.5), (-2.0, -22.0, -9.0, 3.0)):
        c = Vector((x, y, z))
        b.box((3.0, 0.3, h), c, (0, 0, ang), m["gold"])
        b.box((3.4, 0.6, h + 0.6), c + n * 0.4, (0, 0, ang), m["teal_mid"])
    # outboard cylinder module (2760 left: traced (-21.95,15.87,-3.2) .. (-37.84,48.9,-10.56))
    for (p0, p1, rad) in ((Vector((-21.0, 32.0, -9.0)), Vector((-37.5, 50.5, -11.0)), 3.2),):
        d = p1 - p0
        L = d.length
        R3 = sr.kit._align(d)
        b.cyl(rad, L, (p0 + p1) / 2, R3, m["white"], verts=24)
        for j in range(8):
            b.cyl(rad + 0.2, 0.45, p0 + d * ((j + 0.5) / 8), R3, m["teal_mid"], verts=24)
        b.cyl(rad * 0.7, 1.2, p1 + d.normalized() * 0.6, R3, m["grey"], verts=16)
        for s_ in (-1, 1):
            side = d.cross(Vector((0, 0, 1))).normalized() * (rad + 0.3) * s_
            b.bar(p0 + side, p1 + side, 0.3, 0.3, m["truss"])
    walls = bw.finish("frame_walls", angle=30)
    walls.visible_shadow = False      # picture first: lets the sun reach the deck clusters seen at 2650-2670
    return [b.finish("frame_modules", angle=30), walls]


def build_wires():
    """Thin guy wires from points along the frame sides up to the drum collar lugs (z 4.6, r 24.8),
    roughly radial (2740: five on the near side)."""
    m = mats()
    b = _B()
    for i in range(6):
        for tt in (0.1, 0.33, 0.56, 0.8):
            p = side_pts(i, tt, 0.2)
            az = math.degrees(math.atan2(p.y - A.y, p.x - A.x))
            b.tube(p, P(R_DRUM + 0.9, az + 3.0, 4.4), 0.09, m["wire"], verts=5)
    # long wires from the ring road out to the docking tunnels (2760)
    for az in ARMS_AZ:
        for s in (-1, 1):
            b.tube(P(R_ROAD_OUT, az + s * 14.0, ROAD_Z + 0.5), P(TUNNEL_END - 14, az + s * 2.0, ARM_Z), 0.08,
                   m["wire"], verts=5)
    return b.finish("wires", angle=30)


# ----------------------------------------------------------------------------- ring road
def build_ring_road():
    """Walkway ring at z 30.5 around the drum (r 24..32.5): slab, dark lattice fascia, railings,
    under-struts to the drum, lit slots."""
    m = mats()
    b = _B()
    n = 120
    ro = R_ROAD_OUT
    seg = 2 * math.pi * ro / n
    z = ROAD_Z
    for i in range(n):
        az = 360.0 * (i + 0.5) / n
        rbox(b, (R_DRUM + ro) / 2, az, z, (ro - R_DRUM, seg * 1.03, 0.6), m["teal_mid"])
        rbox(b, ro, az, z - 0.7, (0.3, seg * 1.03, 2.2), m["teal"])
        rbox(b, ro + 0.05, az, z + 0.2, (0.3, seg * 1.03, 0.35), m["lip"])
        if i % 2 == 0:
            b.bar(P(ro + 0.2, az - 360 / n, z - 1.7), P(ro + 0.2, az + 360 / n, z + 0.0), 0.12, 0.12, m["lip"])
            rbox(b, ro - 0.2, az, z + 0.85, (0.1, 0.1, 1.1), m["lip"])
        rbox(b, ro - 0.2, az, z + 1.4, (0.08, seg * 1.03, 0.08), m["lip"])
        if i % 6 == 0:
            b.bar(P(ro - 0.5, az, z - 1.6), P(R_DRUM + 0.4, az, z - 7.0), 0.3, 0.3, m["teal_mid"])
        if i % 9 == 4:
            rbox(b, ro + 0.2, az, z - 1.0, (0.1, seg * 0.5, 0.5), m["lit"])
    # inner walkway rail against the drum cage
    ring_rail(b, R_DRUM + 1.6, z + 1.3, 96, 0.08, m["lip"])
    return b.finish("ring_road", angle=30)


# ----------------------------------------------------------------------------- top + column
def build_top():
    """Top rim (dark ring with red-marked boxes), top deck, cone 18.5->11.5 with radial struts,
    upper column r 11.5 z 62..100 with panel tiers, top cap with a central well."""
    m = mats()
    b = _B()
    rnd = random.Random(31)
    # rim
    n = 96
    for i in range(n):
        az = 360.0 * (i + 0.5) / n
        seg = 2 * math.pi * 26.0 / n
        rbox(b, 26.0, az, TOP_Z + 1.0, (3.6, seg * 1.03, 2.2), m["teal_mid"])
        if i % 4 == 0:
            rbox(b, 27.9, az, TOP_Z + 1.0, (0.3, seg * 2.6, 1.6), m["grey"])
        if i % 8 == 2:
            rbox(b, 28.0, az, TOP_Z + 1.1, (0.12, 0.7, 0.45), m["red"])
    b.cyl(24.2, 1.2, A + Vector((0, 0, TOP_Z + 2.4)), m=m["teal"], verts=96)
    # deck furniture on the top
    for i in range(30):
        az = rnd.uniform(0, 360)
        r = rnd.uniform(19.5, 23.5)
        s = (rnd.uniform(1, 2.5), rnd.uniform(1, 3), rnd.uniform(0.6, 1.6))
        rbox(b, r, az, TOP_Z + 3.0 + s[2] / 2, s, rnd.choice((m["grey"], m["white"], m["teal_mid"])))
    r0, z0, r1, z1 = CONE
    Pc = lambda r, az, z: P(r, az, z, COL_C)
    b.cyl(r0, z1 - z0, COL_C + Vector((0, 0, (z0 + z1) / 2)), m=m["grey"], verts=48, r2=r1)
    for i in range(24):
        az = 360.0 * i / 24
        b.bar(Pc(r0 - 0.3, az, z0 + 0.6), P(23.0, az, TOP_Z + 3.0), 0.3, 0.3, m["gold"])
        b.bar(Pc((r0 + r1) / 2, az, (z0 + z1) / 2), Pc(r0 + 2.5, az, z0 - 0.4), 0.18, 0.18, m["truss"])
    # column: 12-sided dark prism, every face a grid of pale frames with some lighter panels (2782-2804)
    za, zb = COL_Z
    nf = 12
    b.cyl(COL_R - 0.2, zb - za, COL_C + Vector((0, 0, (za + zb) / 2)), m=m["teal"], verts=nf)
    fw = 2 * COL_R * math.sin(math.pi / nf)
    apo = COL_R * math.cos(math.pi / nf)
    ncell, nrow = 5, 22
    for k in range(nf):
        az = 360.0 * (k + 0.5) / nf - 360.0 / nf / 2 + 15.0
        a = math.radians(az)
        nrm = Vector((math.cos(a), math.sin(a), 0))
        tan = Vector((-math.sin(a), math.cos(a), 0))
        base = COL_C + nrm * (apo + 0.05)
        for j in range(ncell + 1):
            q = base + tan * (-fw / 2 + fw * j / ncell)
            b.bar(Vector((q.x, q.y, za)), Vector((q.x, q.y, zb)), 0.14, 0.12, m["teal_mid"])
        for j in range(nrow + 1):
            z = za + (zb - za) * j / nrow
            b.bar(base - tan * fw / 2 + Vector((0, 0, z)), base + tan * fw / 2 + Vector((0, 0, z)), 0.14, 0.12, m["teal_mid"])
        for j in range(nrow):
            for i2 in range(ncell):
                u = rnd.random()
                if u < 0.22:
                    q = base + tan * (-fw / 2 + fw * (i2 + 0.5) / ncell) + Vector((0, 0, za + (zb - za) * (j + 0.5) / nrow))
                    b.box(((zb - za) / nrow * 0.0 + 0.06, fw / ncell * 0.8, (zb - za) / nrow * 0.8), q,
                          (0, 0, az), m["teal_mid"] if u < 0.17 else m["lit_cool"])
        # corner posts
        q = COL_C + Vector((math.cos(math.radians(az - 15)), math.sin(math.radians(az - 15)), 0)) * (COL_R + 0.1)
        b.bar(Vector((q.x, q.y, za)), Vector((q.x, q.y, zb + 1.5)), 0.5, 0.5, m["teal_mid"])
    # top cap with central well
    nn = 48
    for i in range(nn):
        az = 360.0 * (i + 0.5) / nn
        rbox(b, (COL_R + 7.0) / 2 + 0.3, az, zb + 0.6, (COL_R - 6.4, 2 * math.pi * COL_R / nn * 1.05, 1.2), m["grey"], c=COL_C)
    b.cyl(7.0, 6.0, COL_C + Vector((0, 0, zb - 2.6)), m=m["ink"], verts=32)
    for i in range(6):
        az = 60.0 * i + 10
        rbox(b, COL_R - 2.5, az, zb + 1.8, (1.8, 1.6, 1.8), m["white"], c=COL_C)
    for az in (30.0, 200.0):
        b.bar(Pc(COL_R - 1.5, az, zb + 1.2), Pc(COL_R - 1.5, az, zb + 9.0), 0.35, 0.35, m["truss"])
        b.bar(Pc(COL_R - 1.5, az + 8, zb + 1.2), Pc(COL_R - 1.5, az + 8, zb + 7.0), 0.3, 0.3, m["truss"])
    return b.finish("top", angle=30)


# ----------------------------------------------------------------------------- docking arms
def build_arms():
    """Three docking arms at z ~49: two framed white box modules (r 25..50), then a ribbed tunnel
    (r 3.2) out to the outer ring with a gold docking collar at the end."""
    m = mats()
    b = _B()
    rnd = random.Random(41)
    for idx, az in enumerate(ARMS_AZ):
        a = math.radians(az)
        nrm = Vector((math.cos(a), math.sin(a), 0))
        tan = Vector((-math.sin(a), math.cos(a), 0))
        for (r0, r1, w, h) in ((25.5, 38.0, 8.6, 8.0), (38.5, 50.0, 7.4, 7.0)):
            c = P((r0 + r1) / 2, az, ARM_Z)
            L = r1 - r0
            b.box((L, w, h), c, (0, 0, az), m["white"])
            # edge frame
            for sy in (-1, 1):
                for sz in (-1, 1):
                    q = c + tan * sy * (w / 2 + 0.12) + Vector((0, 0, sz * (h / 2 + 0.12)))
                    b.bar(q - nrm * L / 2, q + nrm * L / 2, 0.36, 0.36, m["truss"])
            for j in range(5):
                q = c + nrm * (-L / 2 + L * j / 4)
                for sy in (-1, 1):
                    b.bar(q + tan * sy * (w / 2 + 0.15) + Vector((0, 0, -h / 2)),
                          q + tan * sy * (w / 2 + 0.15) + Vector((0, 0, h / 2)), 0.3, 0.3, m["truss"])
                b.bar(q + tan * (-w / 2) + Vector((0, 0, h / 2 + 0.15)),
                      q + tan * (w / 2) + Vector((0, 0, h / 2 + 0.15)), 0.3, 0.3, m["truss"])
            # panel insets on the side and top faces
            for j in range(4):
                q = c + nrm * (-L / 2 + L * (j + 0.5) / 4)
                for sy in (-1, 1):
                    b.box((L / 4 * 0.8, 0.12, h * 0.7), q + tan * sy * (w / 2 + 0.05), (0, 0, az),
                          rnd.choice((m["grey"], m["white"], m["white"])))
                b.box((L / 4 * 0.8, w * 0.75, 0.12), q + Vector((0, 0, h / 2 + 0.05)), (0, 0, az),
                      rnd.choice((m["grey"], m["white"], m["teal_mid"])))
        # tunnel
        p0, p1 = P(50.0, az, ARM_Z), P(TUNNEL_END, az, ARM_Z)
        d = p1 - p0
        L = d.length
        R3 = sr.kit._align(d)
        b.cyl(TUNNEL_R, L, (p0 + p1) / 2, R3, m["grey"], verts=32)
        b.cyl(TUNNEL_R + 0.5, 6.0, p0 + d.normalized() * 3.2, R3, m["white"], verts=32)
        nseg = int(L / 2.2)
        for j in range(nseg):
            pj = p0 + d * ((j + 0.5) / nseg)
            b.cyl(TUNNEL_R + 0.22, 0.45, pj, R3, m["teal_mid"], verts=32)
        for sy in (-1, 1):
            b.bar(p0 + tan * sy * (TUNNEL_R + 0.5), p1 + tan * sy * (TUNNEL_R + 0.5), 0.35, 0.5, m["teal"])
        b.cyl(TUNNEL_R + 1.0, 2.6, p1 - d.normalized() * 1.4, R3, m["gold"], verts=32)
        b.cyl(TUNNEL_R + 1.4, 0.6, p1 - d.normalized() * 3.0, R3, m["white"], verts=32)
    return b.finish("arms", angle=30)


# ----------------------------------------------------------------------------- outer ring
def build_outer_ring(OUTER_Z=OUTER_Z, name="outer_ring", stations=True):
    """Outer ring r 86 z 37 (box section) carrying a chain of machinery: clamps, short arms,
    cylinders; stations with tall canisters at the arm junctions (2774-2804)."""
    m = mats()
    b = _B()
    rnd = random.Random(51)
    n = 180
    for i in range(n):
        a0, a1 = 360.0 * i / n, 360.0 * (i + 1) / n
        az = (a0 + a1) / 2
        seg = 2 * math.pi * OUTER_R / n
        rbox(b, OUTER_R, az, OUTER_Z, (3.2, seg * 1.03, 2.4), m["teal"])
        rbox(b, OUTER_R, az, OUTER_Z + 1.3, (3.4, seg * 1.03, 0.25), m["teal_mid"])
        if i % 6 == 0:
            rbox(b, OUTER_R - 1.7, az, OUTER_Z - 0.4, (0.2, seg * 2.5, 0.9), m["lip"])
        if i % 3 == 0:
            rbox(b, OUTER_R + 1.75, az, OUTER_Z, (0.2, seg * 0.6, 1.8), m["grey"])
    # machinery chain
    for i in range(90):
        az = 360.0 * i / 90 + rnd.uniform(-1.5, 1.5)
        kind = i % 4
        if kind == 0:     # clamp: block + two jaws
            rbox(b, OUTER_R, az, OUTER_Z + 2.4, (3.0, 3.2, 2.2), m["white"])
            for s in (-1, 1):
                rbox(b, OUTER_R + 2.2, az + s * 1.2, OUTER_Z + 2.6, (2.0, 0.6, 1.6), m["grey"])
        elif kind == 1:   # short arm
            p = P(OUTER_R, az, OUTER_Z + 1.4)
            b.bar(p, P(OUTER_R + rnd.uniform(-5, 5), az + rnd.uniform(-3, 3), OUTER_Z + rnd.uniform(4, 8)),
                  0.5, 0.5, m["grey"])
            rbox(b, OUTER_R, az, OUTER_Z + 1.9, (1.6, 1.6, 1.0), m["teal_mid"])
        elif kind == 2:   # horizontal cylinder
            p = P(OUTER_R, az, OUTER_Z + 2.6)
            a = math.radians(az)
            t = Vector((-math.sin(a), math.cos(a), 0))
            b.tube(p - t * 2.2, p + t * 2.2, 1.1, m["white"], verts=16)
            b.cyl(1.25, 0.3, p, sr.kit._align(t), m["teal_mid"], verts=16)
        else:             # box stack
            rbox(b, OUTER_R + 0.5, az, OUTER_Z + 2.0, (2.4, 2.0, 1.4), m["grey"])
            rbox(b, OUTER_R + 0.5, az, OUTER_Z + 3.2, (1.6, 1.4, 1.0), m["white"])
    # stations with tall canisters
    # stations (2774-2804): a lattice tower from the ring up to a machinery platform at z ~63, a
    # canister standing on it (traced: az 28 r 92 z 67..89; az 148 r 86 z 70..91), clamp arms, boxes
    st = ((28.0, 92.0, 3.4, 64.0, 90.0), (149.0, 85.0, 3.2, 64.0, 91.5), (-93.0, 88.0, 2.8, 52.0, 66.0),
          (62.0, 90.0, 2.4, 50.0, 60.0), (-30.0, 90.0, 2.6, 52.0, 64.0), (100.0, 88.0, 2.2, 48.0, 56.0))
    for az, r, rad, zp, ztop in (st if stations else ()):
        a = math.radians(az)
        nrm = Vector((math.cos(a), math.sin(a), 0))
        tan = Vector((-math.sin(a), math.cos(a), 0))
        base = P(r - 3.0, az, OUTER_Z + 1.2)
        box_truss(b, base, Vector((base.x, base.y, zp - 1.0)), 3.0, 3.0, m["grey"], bay=2.6, chord=0.3, web=0.16)
        rbox(b, r - 2.5, az, zp - 0.6, (11.0, 9.0, 1.2), m["grey"])
        rbox(b, r - 2.5, az, zp - 1.6, (9.0, 7.5, 0.8), m["teal"])
        for j in range(6):
            q = P(r - 2.5, az, zp) + nrm * rnd.uniform(-4.5, 4.5) + tan * rnd.uniform(-3.8, 3.8)
            s3 = (rnd.uniform(1.0, 2.6), rnd.uniform(1.0, 2.4), rnd.uniform(0.8, 2.2))
            b.box(s3, q + Vector((0, 0, s3[2] / 2)), (0, 0, az), rnd.choice((m["white"], m["grey"], m["teal_mid"])))
        c = P(r, az, (zp + ztop) / 2)
        b.cyl(rad, ztop - zp, c, m=m["teal_mid"], verts=24)
        for j in range(3):
            b.cyl(rad + 0.2, 0.5, P(r, az, zp + (ztop - zp) * (j + 0.5) / 3), m=m["teal_mid"], verts=24)
        b.cyl(rad + 0.3, 0.8, P(r, az, ztop - 0.4), m=m["white"], verts=24)
        b.cyl(rad * 0.5, 1.6, P(r, az, ztop + 0.8), m=m["grey"], verts=16)
        # clamp arms reaching inward over the ring
        for s in (-1, 1):
            p0 = P(r - 6.0, az + s * 2.5, zp + 0.4)
            p1 = P(r - 12.0, az + s * 3.5, zp - 3.0)
            b.bar(p0, p1, 0.8, 0.8, m["white"])
            b.box((1.6, 1.4, 1.4), p1, (0, 0, az), m["grey"])
            b.bar(p1, p1 + Vector((0, 0, -3.5)), 0.5, 0.5, m["grey"])
        # thin bright wires down from above onto the platform
        for j in range(4):
            q = P(r - 4.0, az + (j - 1.5) * 1.6, zp + 1.0)
            b.tube(q, q + Vector((0, 0, 160.0)), 0.06, m["wire"], verts=4)
    return b.finish(name, angle=30)


def build_low_arms():
    """Radial tunnels from the frame out to the lower outer ring (continuing the outboard cylinder
    module at az ~140, and two more around the ring)."""
    m = mats()
    b = _B()
    for (p0, p1) in ((Vector((-37.5, 50.5, -11.0)), P(OUTER_R - 2.0, 132.0, OUTER_Z_LOW + 1.5)),
                     (P(46.0, 15.0, -8.0), P(OUTER_R - 2.0, 15.0, OUTER_Z_LOW + 1.5)),
                     (P(46.0, -105.0, -9.0), P(OUTER_R - 2.0, -105.0, OUTER_Z_LOW + 1.5))):
        d = p1 - p0
        R3 = sr.kit._align(d)
        b.cyl(2.2, d.length, (p0 + p1) / 2, R3, m["grey"], verts=20)
        for j in range(int(d.length / 2.5)):
            b.cyl(2.45, 0.4, p0 + d * ((j + 0.5) / int(d.length / 2.5)), R3, m["teal_mid"], verts=20)
        b.cyl(3.0, 2.0, p1 - d.normalized() * 1.0, R3, m["white"], verts=20)
    return b.finish("low_arms", angle=30)


# ----------------------------------------------------------------------------- main
def build_all(drum_cable_azs=None):
    mats()
    objs = [build_drum(), build_drum_cage(), build_collar(), build_decks(), build_deck_bundles(),
            build_frame(), *build_frame_modules(), build_wires(), build_ring_road(), build_top(),
            build_arms(), build_outer_ring(),
            build_outer_ring(OUTER_Z_LOW, "outer_ring_low", stations=False), build_low_arms()]
    if drum_cable_azs:
        objs.append(build_drum_cables(drum_cable_azs))
    return objs


# cable pairs in front of the drum, az chosen so they land where the 2740 frame shows them
DRUM_CABLES = [(-176.2 + 13.2 * i, True) for i in range(27)]


def main():
    sr.scene.reset(None, 1, 1)
    objs = build_all(DRUM_CABLES)
    coll = sr.geo.collection("dock_a7", objs)
    nv = sum(len(o.data.vertices) for o in objs)
    print(f"[dock_a7] parts={len(objs)} verts={nv}")
    sr.asset.save(coll, "dock_a7")


if __name__ == "__main__":
    main()
