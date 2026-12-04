"""Kitbash library of film-style station parts. Every function returns ONE joined mesh object
(several material slots), deterministic for a given seed, low-poly, with real geometric breakup
that reads at 1280x564. Optional keyword args on every part: name=, loc=, rot= (degrees).
Materials are tuned for sr.look.space (see docs/kit_sheet.jpg).

    sr.kit.hull_block((12, 5, 4), seed=3, label="UEG 02")
    sr.kit.drum(20, 30, seed=1, loc=(0, 0, 0))
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

from .util import die, vec3, euler_deg, link
from . import mat as _m
from . import geo as _geo


# ----------------------------------------------------------------------------- materials
def mats():
    """The kit palette (cached by name): hull, hull_dirty, dark, truss, foil, solar, red, yellow,
    lit, glass, ink, cable."""
    M = {}
    M["hull"] = _m.hull_white("kit_hull", wear=0.55, panel=1.0)
    M["hull_dirty"] = _m.hull_grey("kit_hull_dirty", value=0.36, wear=0.9)
    M["dark"] = _m.paint("kit_dark", (0.045, 0.06, 0.062), rough=0.5, wear=0.5)
    M["truss"] = _m.paint("kit_truss", (0.5, 0.52, 0.5), rough=0.45, wear=0.45)
    M["foil"] = _m.foil_gold("kit_foil")
    M["solar"] = _solar()
    M["red"] = _m.paint("kit_red", (0.45, 0.03, 0.02), rough=0.5, wear=0.2)
    M["yellow"] = _m.paint("kit_yellow", (0.7, 0.45, 0.03), rough=0.5, wear=0.3)
    M["lit"] = _m.emit("kit_lit", (1.0, 0.86, 0.62), 6.0)
    M["glass"] = _m.glass_dark("kit_glass")
    M["ink"] = _m.paint("kit_ink", (0.02, 0.022, 0.022), rough=0.6, wear=0.0)
    M["cable"] = _m.paint("kit_cable", (0.025, 0.03, 0.032), rough=0.4, wear=0.1)
    return M


def _solar():
    m, nt = _m._start("kit_solar", "solar")
    if nt is None:
        return m
    tc = _m._coords(nt)
    b = _m._new(nt, "ShaderNodeBsdfPrincipled", (500, 0))
    n = _m._noise(nt, tc.outputs["Object"], 1.5, 3.0, 0.5, (-900, 200))
    col = _m._mixc(nt, n.outputs["Fac"], (0.42, 0.2, 0.04), (0.62, 0.36, 0.08), loc=(0, 200))
    nt.links.new(col, b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = 0.35
    b.inputs["Roughness"].default_value = 0.35
    b.inputs["Coat Weight"].default_value = 0.4
    b.inputs["Coat Roughness"].default_value = 0.1
    _m._output(nt, b.outputs[0])
    return m


# ----------------------------------------------------------------------------- builder
def _rot(r):
    if r is None:
        return Matrix.Identity(3)
    if isinstance(r, Matrix):
        return r.to_3x3()
    return euler_deg(r).to_matrix()


def _align(d):
    d = Vector(d)
    return d.to_track_quat('Z', 'Y').to_matrix()


class _B:
    def __init__(self):
        self.bm = bmesh.new()
        self.mats = []

    def mi(self, m):
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def _faces(self, verts, m):
        idx = self.mi(m)
        fs = {f for v in verts for f in v.link_faces}
        for f in fs:
            f.material_index = idx
        return fs

    def box(self, size, c=(0, 0, 0), r=None, m=None, bevel=0.0):
        s = Vector(size)
        if min(s) <= 0:
            return
        M = Matrix.Translation(Vector(c)) @ _rot(r).to_4x4() @ Matrix.Diagonal((*s, 1.0))
        if bevel > 0:
            tmp = bmesh.new()
            bmesh.ops.create_cube(tmp, size=1.0)
            bmesh.ops.scale(tmp, vec=s, verts=tmp.verts)
            bmesh.ops.bevel(tmp, geom=list(tmp.edges), offset=min(bevel, 0.45 * min(s)), offset_type='OFFSET',
                            segments=1, profile=0.5, affect='EDGES', clamp_overlap=True)
            bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(c)) @ _rot(r).to_4x4(), verts=tmp.verts)
            self._merge(tmp, m)
            return
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=M)
        self._faces(res["verts"], m)

    def cyl(self, radius, depth, c=(0, 0, 0), r=None, m=None, verts=16, r2=None, cap=True):
        if radius <= 0 or depth <= 0:
            return
        M = Matrix.Translation(Vector(c)) @ _rot(r).to_4x4()
        res = bmesh.ops.create_cone(self.bm, cap_ends=cap, cap_tris=False, segments=max(3, int(verts)),
                                    radius1=radius, radius2=radius if r2 is None else r2, depth=depth, matrix=M)
        self._faces(res["verts"], m)

    def tube(self, p0, p1, radius, m=None, verts=6):
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        if d.length < 1e-6:
            return
        self.cyl(radius, d.length, (p0 + p1) / 2, _align(d), m, verts)

    def bar(self, p0, p1, w, h=None, m=None, up=(0, 0, 1)):
        """Square/rect section member from p0 to p1 (w across, h along `up`)."""
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        L = d.length
        if L < 1e-6:
            return
        x = d.normalized()
        u = Vector(up)
        if abs(x.dot(u.normalized())) > 0.99:
            u = Vector((1, 0, 0)) if abs(x.x) < 0.9 else Vector((0, 1, 0))
        y = u.cross(x).normalized()
        z = x.cross(y)
        R = Matrix((x, y, z)).transposed()
        self.box((L, w, h or w), (p0 + p1) / 2, R, m)

    def sphere(self, radius, c=(0, 0, 0), m=None, seg=12, rings=6):
        res = bmesh.ops.create_uvsphere(self.bm, u_segments=seg, v_segments=rings, radius=radius,
                                        matrix=Matrix.Translation(Vector(c)))
        self._faces(res["verts"], m)

    def mesh(self, me, M, m=None):
        """Append an existing mesh datablock transformed by M (keeps its own material if m None)."""
        tmp = bmesh.new()
        tmp.from_mesh(me)
        bmesh.ops.transform(tmp, matrix=M, verts=tmp.verts)
        self._merge(tmp, m)

    def _merge(self, tmp, m):
        idx = self.mi(m)
        vmap = {}
        for v in tmp.verts:
            vmap[v] = self.bm.verts.new(v.co)
        for f in tmp.faces:
            try:
                nf = self.bm.faces.new([vmap[v] for v in f.verts])
                nf.material_index = idx
            except ValueError:
                pass
        tmp.free()

    def finish(self, name, loc=(0, 0, 0), rot=(0, 0, 0), angle=40.0):
        me = bpy.data.meshes.new(name)
        self.bm.normal_update()
        self.bm.to_mesh(me)
        self.bm.free()
        me.shade_smooth()
        me.set_sharp_from_angle(angle=math.radians(angle))
        for m in self.mats:
            me.materials.append(m)
        o = bpy.data.objects.new(name, me)
        o.location = vec3(loc, "loc")
        o.rotation_euler = euler_deg(rot)
        link(o)
        return o


def _label_mesh(text, height, font=None):
    """Temporary label object -> mesh datablock (caller removes)."""
    o = _geo.label(text, height)
    me = o.data
    bpy.data.objects.remove(o)
    return me


# ----------------------------------------------------------------------------- parts
def hull_block(size, seed=0, plating=True, label=None, markings=True, name="hull_block", loc=(0, 0, 0),
               rot=(0, 0, 0), dirty=False):
    """Box module centred on its origin: raised panel plating with seams on all faces, dark
    hatches, vent grilles, a few pipes with brackets, handrails along the top edges, optional
    stencil `label` on the -Y face and red/yellow marking patches."""
    sx, sy, sz = vec3(size, "size")
    if min(sx, sy, sz) <= 0:
        die("hull_block: size must be > 0")
    M = mats()
    rnd = random.Random(seed)
    b = _B()
    hull = M["hull_dirty"] if dirty else M["hull"]
    b.box((sx, sy, sz), m=hull, bevel=min(sx, sy, sz) * 0.02)
    pz = max(0.4, min(3.0, min(sx, sy, sz) / 3.0))     # nominal panel size
    t = max(0.015, pz * 0.025)                           # plate thickness
    gap = max(0.02, pz * 0.03)                           # seam width
    faces = [  # (normal axis, sign, u axis, v axis, extent u, extent v, offset)
        (0, 1, 1, 2, sy, sz, sx / 2), (0, -1, 1, 2, sy, sz, sx / 2),
        (1, 1, 0, 2, sx, sz, sy / 2), (1, -1, 0, 2, sx, sz, sy / 2),
        (2, 1, 0, 1, sx, sy, sz / 2), (2, -1, 0, 1, sx, sy, sz / 2)]
    for ax, sg, ua, va, eu, ev, off in faces:
        def P(u, v, h=0.0):
            p = [0.0, 0.0, 0.0]
            p[ax] = sg * (off + h)
            p[ua] = u
            p[va] = v
            return Vector(p)

        def sz3(du, dv, dh):
            s = [0.0, 0.0, 0.0]
            s[ax] = dh
            s[ua] = du
            s[va] = dv
            return s
        if plating:
            nu = max(1, round(eu / (pz * rnd.uniform(1.2, 1.8))))
            nv = max(1, round(ev / (pz * rnd.uniform(0.9, 1.3))))
            du, dv = eu / nu, ev / nv
            for i in range(nu):
                for j in range(nv):
                    if rnd.random() < 0.12:
                        continue                         # missing plate -> recess shows
                    hh = t * rnd.choice((1.0, 1.0, 1.6, 2.4))
                    mm = hull if rnd.random() > 0.18 else M["hull_dirty"]
                    b.box(sz3(du - gap, dv - gap, hh), P(-eu / 2 + du * (i + 0.5), -ev / 2 + dv * (j + 0.5), hh / 2), m=mm)
        if ax == 2 and sg < 0:
            continue                                     # no detail on the underside
        # hatches (dark recessed look: dark plate with lighter frame)
        for _ in range(rnd.randint(0, 2)):
            w, h = rnd.uniform(0.15, 0.3) * eu, rnd.uniform(0.2, 0.45) * ev
            u, v = rnd.uniform(-eu / 2 + w / 2, eu / 2 - w / 2), rnd.uniform(-ev / 2 + h / 2, ev / 2 - h / 2)
            b.box(sz3(w, h, t * 3), P(u, v, t * 1.5), m=M["truss"])
            b.box(sz3(w * 0.85, h * 0.85, t * 3.4), P(u, v, t * 1.7), m=M["dark"])
        # vent grille
        if rnd.random() < 0.7:
            w, h = rnd.uniform(0.1, 0.2) * eu, rnd.uniform(0.08, 0.16) * ev
            u, v = rnd.uniform(-eu / 2 + w, eu / 2 - w), rnd.uniform(-ev / 2 + h, ev / 2 - h)
            b.box(sz3(w, h, t * 2), P(u, v, t), m=M["dark"])
            n = max(3, int(h / (t * 4)))
            for k in range(n):
                b.box(sz3(w * 0.95, h / n * 0.4, t * 3), P(u, v - h / 2 + h / n * (k + 0.5), t * 2), m=M["truss"])
        # marking patches
        if markings and ax != 2 and rnd.random() < 0.6:
            w, h = rnd.uniform(0.04, 0.12) * eu, rnd.uniform(0.05, 0.15) * ev
            u, v = rnd.uniform(-eu / 2 + w, eu / 2 - w), rnd.uniform(-ev / 2 + h, ev / 2 - h)
            b.box(sz3(w, h, t * 3), P(u, v, t * 1.5), m=rnd.choice((M["red"], M["yellow"], M["red"])))
    # pipes with brackets along a long side
    pr = max(0.03, min(sx, sy, sz) * 0.025)
    for k in range(rnd.randint(1, 3)):
        z = rnd.uniform(-sz / 2 + pr * 4, sz / 2 - pr * 4)
        y = -sy / 2 - pr * 2.5 - k * pr * 0.5
        x0, x1 = -sx / 2 * rnd.uniform(0.5, 0.95), sx / 2 * rnd.uniform(0.5, 0.95)
        b.tube((x0, y, z), (x1, y, z), pr, m=rnd.choice((M["dark"], M["truss"])), verts=8)
        nb = max(2, int((x1 - x0) / (pz * 1.5)))
        for i in range(nb + 1):
            x = x0 + (x1 - x0) * i / nb
            b.box((pr * 1.5, pr * 3.0, pr * 2.5), (x, -sy / 2 - pr * 1.2, z), m=M["dark"])
    # handrails on top edges
    if rnd.random() < 0.8:
        rh = max(0.5, min(1.1, sz * 0.25))
        for yy in (-sy / 2 + 0.1, sy / 2 - 0.1):
            pts = [(-sx / 2 + 0.1, yy, sz / 2), (sx / 2 - 0.1, yy, sz / 2)]
            _rail(b, pts, rh, max(0.012, rh * 0.025), M["truss"], spacing=max(1.0, rh * 1.6))
    # stencil label
    if label:
        lh = min(sz * 0.18, sx * 0.08)
        me = _label_mesh(str(label), lh)
        Mt = Matrix.Translation((rnd.uniform(-sx * 0.2, sx * 0.2), -sy / 2 - t * 2.6, sz * 0.22)) @ \
            Matrix.Rotation(math.radians(90), 4, 'X')
        b.mesh(me, Mt, M["ink"])
        bpy.data.meshes.remove(me)
    return b.finish(name, loc, rot)


def _rail(b, pts, height, r, m, spacing=1.5):
    """Posts + top rail + mid rail along a polyline on the ground (z = rail base)."""
    pts = [Vector(p) for p in pts]
    for a, c in zip(pts[:-1], pts[1:]):
        L = (c - a).length
        n = max(1, int(L / spacing))
        for i in range(n + 1):
            p = a + (c - a) * (i / n)
            b.tube(p, p + Vector((0, 0, height)), r, m, 6)
        for hf in (1.0, 0.5):
            b.tube(a + Vector((0, 0, height * hf)), c + Vector((0, 0, height * hf)), r * (1.0 if hf == 1 else 0.7), m, 6)


def railing(path_points, height=1.1, name="railing", radius=0.025, spacing=1.5):
    """Handrail (posts + top rail + mid rail) along a list of world points (rail base points)."""
    if len(path_points) < 2:
        die("railing: needs at least 2 points")
    b = _B()
    _rail(b, path_points, height, radius, mats()["truss"], spacing)
    return b.finish(name)


def module_cyl(radius, length, seed=0, name="module_cyl", loc=(0, 0, 0), rot=(0, 0, 0)):
    """Pressurised module along local Z (centred): ribbed shell, dark bands, radial ports,
    end caps with hub and rim."""
    R, L = float(radius), float(length)
    M = mats()
    rnd = random.Random(seed)
    b = _B()
    nv = max(24, int(R * 12))
    b.cyl(R, L, m=M["hull"], verts=nv)
    nrib = max(3, int(L / max(R * 0.6, 0.5)))
    for i in range(nrib + 1):
        z = -L / 2 + L * i / nrib
        b.cyl(R * 1.025, max(0.04, L * 0.012), (0, 0, z), m=M["truss"], verts=nv)
    for _ in range(rnd.randint(1, 3)):
        z = rnd.uniform(-L / 2 + L * 0.1, L / 2 - L * 0.1)
        b.cyl(R * 1.012, L * rnd.uniform(0.03, 0.08), (0, 0, z), m=rnd.choice((M["dark"], M["dark"], M["red"])), verts=nv)
    # longitudinal stringers
    ns = rnd.choice((6, 8, 12))
    for k in range(ns):
        a = 2 * math.pi * k / ns
        b.box((R * 0.04, R * 0.04, L * 0.98), (R * math.cos(a), R * math.sin(a), 0), (0, 0, math.degrees(a)), M["truss"])
    # ports / boxes on the shell
    for _ in range(rnd.randint(3, 7)):
        a, z = rnd.uniform(0, 2 * math.pi), rnd.uniform(-L * 0.4, L * 0.4)
        n = Vector((math.cos(a), math.sin(a), 0))
        sz = R * rnd.uniform(0.12, 0.3)
        Rm = _align(n)
        if rnd.random() < 0.5:
            b.cyl(sz * 0.5, sz * 0.5, n * (R + sz * 0.2), Rm, M["dark"], 12)
            b.cyl(sz * 0.32, sz * 0.52, n * (R + sz * 0.25), Rm, M["glass"], 12)
        else:
            b.box((sz, sz * 0.7, sz * 0.5), n * (R + sz * 0.2), Rm, rnd.choice((M["hull"], M["dark"])))
    # end caps
    for sg in (-1, 1):
        b.cyl(R * 0.98, L * 0.03, (0, 0, sg * L * 0.515), m=M["hull"], verts=nv, r2=R * 0.8)
        b.cyl(R * 0.45, L * 0.05, (0, 0, sg * L * 0.55), m=M["dark"], verts=24)
        b.cyl(R * 0.25, L * 0.04, (0, 0, sg * L * 0.585), m=M["truss"], verts=16)
    return b.finish(name, loc, rot)


def drum(radius, height, seed=0, name="drum", loc=(0, 0, 0), rot=(0, 0, 0)):
    """Large ribbed drum along local Z, base at z=0: vertical ribs (alternating light/dark),
    horizontal bands, a row of small windows/lit slots, small red markings (frames 2700-2760)."""
    R, H = float(radius), float(height)
    M = mats()
    rnd = random.Random(seed)
    b = _B()
    nv = max(48, int(R * 8))
    b.cyl(R, H, (0, 0, H / 2), m=M["hull"], verts=nv)
    nrib = max(24, int(2 * math.pi * R / max(0.6, R * 0.08)))
    rw = 2 * math.pi * R / nrib
    for k in range(nrib):
        a = 2 * math.pi * k / nrib
        n = Vector((math.cos(a), math.sin(a), 0))
        dep = R * 0.012
        mm = M["dark"] if k % rnd.choice((3, 4, 4, 5)) == 0 else M["truss"]
        b.box((dep * 2, rw * 0.22, H * 0.985), n * (R + dep * 0.5) + Vector((0, 0, H / 2)), (0, 0, math.degrees(a)), mm)
    nb = max(2, int(H / max(R * 0.35, 1.0)))
    for i in range(nb + 1):
        z = H * i / nb
        bh = H * 0.018
        b.cyl(R * 1.03, bh, (0, 0, min(max(z, bh / 2), H - bh / 2)), m=M["truss"], verts=nv)
        if 0 < i < nb and rnd.random() < 0.5:
            b.cyl(R * 1.022, bh * 2.2, (0, 0, z + bh * 2), m=M["dark"], verts=nv)
    # window / lit slot row
    zw = H * rnd.uniform(0.55, 0.75)
    nwin = max(8, nrib // 3)
    for k in range(nwin):
        a = 2 * math.pi * (k + 0.5) / nwin
        n = Vector((math.cos(a), math.sin(a), 0))
        b.box((R * 0.02, rw * 1.2, H * 0.025), n * (R + R * 0.008) + Vector((0, 0, zw)), (0, 0, math.degrees(a)),
              M["lit"] if rnd.random() < 0.6 else M["glass"])
    # red markings
    for _ in range(rnd.randint(4, 10)):
        a = rnd.uniform(0, 2 * math.pi)
        n = Vector((math.cos(a), math.sin(a), 0))
        s = R * rnd.uniform(0.02, 0.05)
        b.box((R * 0.02, s * 1.6, s), n * (R + R * 0.012) + Vector((0, 0, rnd.uniform(H * 0.1, H * 0.9))),
              (0, 0, math.degrees(a)), M["red"])
    # top / bottom rims
    b.cyl(R * 1.06, H * 0.03, (0, 0, H), m=M["dark"], verts=nv)
    b.cyl(R * 0.7, H * 0.04, (0, 0, H + H * 0.03), m=M["hull"], verts=nv)
    b.cyl(R * 1.06, H * 0.03, (0, 0, 0), m=M["dark"], verts=nv)
    return b.finish(name, loc, rot)


def _truss_members(b, p0, p1, width, seed, mat_m, gussets=True, bays=None, up=(0, 0, 1)):
    """Flat-sided Warren truss with square section members between p0 and p1."""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    L = d.length
    if L < 1e-6:
        return
    x = d.normalized()
    u = Vector(up)
    if abs(x.dot(u.normalized())) > 0.99:
        u = Vector((1, 0, 0)) if abs(x.x) < 0.9 else Vector((0, 1, 0))
    y = u.cross(x).normalized()
    z = x.cross(y)
    w = float(width)
    cw = max(0.03, w * 0.07)       # chord section
    dw = cw * 0.6
    nb = bays or max(1, round(L / w))
    off = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    corners = [y * (a * w / 2) + z * (c * w / 2) for a, c in off]
    for c in corners:
        b.bar(p0 + c, p1 + c, cw, cw, mat_m, up=z)
    for i in range(nb + 1):
        s = p0 + x * (L * i / nb)
        for j in range(4):
            b.bar(s + corners[j], s + corners[(j + 1) % 4], dw, dw, mat_m, up=x)
        if gussets and 0 < i < nb:
            for j in range(4):
                b.box((cw * 3.5, cw * 0.5, cw * 3.5), s + corners[j] * 1.0, Matrix((x, y, z)).transposed(), mat_m)
    for i in range(nb):
        s0, s1 = p0 + x * (L * i / nb), p0 + x * (L * (i + 1) / nb)
        for j in range(4):
            a, c = corners[j], corners[(j + 1) % 4]
            if i % 2:
                a, c = c, a
            b.bar(s0 + a, s1 + c, dw, dw, mat_m, up=y)


def truss_beam(p0, p1, width, seed=0, name="truss_beam", bays=None):
    """Bright painted lattice truss between world points p0 and p1: square-section chords,
    battens, alternating diagonals, gusset plates at the nodes."""
    if width <= 0:
        die("truss_beam: width must be > 0")
    b = _B()
    _truss_members(b, p0, p1, width, seed, mats()["truss"], bays=bays)
    return b.finish(name, angle=30)


def ring_truss(radius, width, seed=0, gaps=0, name="ring_truss", loc=(0, 0, 0), rot=(0, 0, 0), segments=None):
    """Circular truss in the local XY plane (polygon of straight truss segments). gaps = number
    of segments left out (chosen by seed) or a list of segment indices to leave out."""
    R, w = float(radius), float(width)
    n = segments or max(12, int(2 * math.pi * R / max(w * 3, 1.0)))
    rnd = random.Random(seed)
    if isinstance(gaps, (list, tuple, set)):
        skip = set(int(g) for g in gaps)
    else:
        skip = set(rnd.sample(range(n), min(int(gaps), n - 1))) if gaps else set()
    b = _B()
    m = mats()["truss"]
    for i in range(n):
        if i in skip:
            continue
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        p0 = Vector((R * math.cos(a0), R * math.sin(a0), 0))
        p1 = Vector((R * math.cos(a1), R * math.sin(a1), 0))
        _truss_members(b, p0, p1, w, seed + i, m, gussets=(i % 2 == 0), bays=max(1, round((p1 - p0).length / w)))
    return b.finish(name, loc, rot, angle=30)


def deck_stack(radius, levels, arc_deg=120.0, seed=0, name="deck_stack", loc=(0, 0, 0), rot=(0, 0, 0),
               level_h=3.5, depth=3.0):
    """Stacked curved balcony decks (frames 2610-2650): per level a curved floor slab of `depth` m
    outside a back wall of radius `radius`, railing on the outer edge, lit slots in the wall.
    Arc centred on +X, levels upward from z=0."""
    R = float(radius)
    M = mats()
    rnd = random.Random(seed)
    b = _B()
    arc = math.radians(arc_deg)
    nseg = max(8, int(arc * R / 2.0))
    for lv in range(int(levels)):
        z = lv * level_h
        for k in range(nseg):
            a0 = -arc / 2 + arc * k / nseg
            a1 = -arc / 2 + arc * (k + 1) / nseg
            am = (a0 + a1) / 2
            n = Vector((math.cos(am), math.sin(am), 0))
            seg = 2 * (R + depth) * math.sin((a1 - a0) / 2)
            # floor slab
            b.box((depth, seg * 1.01, 0.3), n * (R + depth / 2) + Vector((0, 0, z)), (0, 0, math.degrees(am)), M["hull"])
            b.box((0.25, seg * 1.01, 0.5), n * (R + depth) + Vector((0, 0, z - 0.1)), (0, 0, math.degrees(am)), M["dark"])
            # back wall panel with slot
            wseg = 2 * R * math.sin((a1 - a0) / 2)
            b.box((0.3, wseg * 1.01, level_h - 0.3), n * R + Vector((0, 0, z + level_h / 2)), (0, 0, math.degrees(am)),
                  M["hull"] if rnd.random() > 0.2 else M["hull_dirty"])
            if rnd.random() < 0.55:
                b.box((0.1, wseg * 0.6, 0.35), n * (R + 0.17) + Vector((0, 0, z + level_h * 0.62)),
                      (0, 0, math.degrees(am)), M["lit"] if rnd.random() < 0.7 else M["glass"])
            if rnd.random() < 0.25:
                b.box((0.6, wseg * 0.3, 0.8), n * (R + 0.5) + Vector((0, 0, z + 0.55)), (0, 0, math.degrees(am)),
                      rnd.choice((M["dark"], M["yellow"], M["hull"])))
        # railing along the outer edge
        pts = [Vector(((R + depth - 0.15) * math.cos(-arc / 2 + arc * k / nseg),
                       (R + depth - 0.15) * math.sin(-arc / 2 + arc * k / nseg), z + 0.15)) for k in range(nseg + 1)]
        _rail(b, pts, 1.1, 0.03, M["truss"], spacing=1.8)
    # vertical columns at the arc ends
    for sg in (-1, 1):
        a = sg * arc / 2
        n = Vector((math.cos(a), math.sin(a), 0))
        b.box((depth * 0.4, 0.6, levels * level_h), n * (R + depth * 0.3) + Vector((0, 0, levels * level_h / 2)),
              (0, 0, math.degrees(a)), M["dark"])
    return b.finish(name, loc, rot)


def panel_roof(size, nx, ny, seed=0, name="panel_roof", loc=(0, 0, 0), rot=(0, 0, 0)):
    """Grid of pale square panels with frames in the local XY plane, top at z~0 (frame 2535).
    About a fifth of the panels are dirty, a few are raised or missing."""
    sx, sy = float(size[0]), float(size[1])
    nx, ny = int(nx), int(ny)
    M = mats()
    rnd = random.Random(seed)
    b = _B()
    px, py = sx / nx, sy / ny
    fw = min(px, py) * 0.06
    b.box((sx, sy, fw * 1.5), (0, 0, -fw * 1.2), m=M["dark"])
    for i in range(nx + 1):
        b.box((fw, sy + fw, fw * 1.4), (-sx / 2 + px * i, 0, 0), m=M["truss"])
    for j in range(ny + 1):
        b.box((sx + fw, fw, fw * 1.4), (0, -sy / 2 + py * j, 0), m=M["truss"])
    for i in range(nx):
        for j in range(ny):
            r = rnd.random()
            if r < 0.04:
                continue
            h = fw * (0.6 if r > 0.12 else 2.5)
            mm = M["hull_dirty"] if rnd.random() < 0.22 else M["hull"]
            c = (-sx / 2 + px * (i + 0.5), -sy / 2 + py * (j + 0.5), h / 2 - fw * 0.3)
            b.box((px - fw * 1.3, py - fw * 1.3, h), c, m=mm)
            if rnd.random() < 0.15:
                b.box((px * 0.3, py * 0.2, h * 1.6), (c[0], c[1], h), m=M["dark"])
    return b.finish(name, loc, rot)


def solar_wing(size, seed=0, name="solar_wing", loc=(0, 0, 0), rot=(0, 0, 0)):
    """Gold-orange solar cell array in local XY (size = (x, y)), frame, central spar along X."""
    sx, sy = float(size[0]), float(size[1])
    M = mats()
    rnd = random.Random(seed)
    b = _B()
    cell = max(0.25, min(sx, sy) / 10)
    nx, ny = max(1, int(sx / cell)), max(1, int(sy / cell))
    cx, cy = sx / nx, sy / ny
    for i in range(nx):
        for j in range(ny):
            b.box((cx * 0.94, cy * 0.94, cell * 0.04), (-sx / 2 + cx * (i + 0.5), -sy / 2 + cy * (j + 0.5), 0),
                  m=M["solar"] if rnd.random() > 0.05 else M["foil"])
    fw = cell * 0.15
    b.box((sx + fw, fw, fw), (0, -sy / 2, 0), m=M["truss"])
    b.box((sx + fw, fw, fw), (0, sy / 2, 0), m=M["truss"])
    for i in range(0, nx + 1, max(1, nx // 6)):
        b.box((fw * 0.6, sy, fw * 0.8), (-sx / 2 + cx * i, 0, -fw * 0.3), m=M["truss"])
    b.box((sx * 1.04, fw * 2.5, fw * 2.5), (0, 0, -fw * 1.5), m=M["dark"])
    return b.finish(name, loc, rot)


def cable_forest(bounds, count, seed=0, name="cable_forest", rmin=0.04, rmax=0.25):
    """Dark vertical cables/rods spanning z0..z1 at random x,y inside bounds ((x0,y0,z0),(x1,y1,z1)),
    with clamp collars at random heights."""
    (x0, y0, z0), (x1, y1, z1) = vec3(bounds[0], "bounds[0]"), vec3(bounds[1], "bounds[1]")
    M = mats()
    rnd = random.Random(seed)
    b = _B()
    for _ in range(int(count)):
        x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
        r = rnd.uniform(rmin, rmax) * (1.0 if rnd.random() > 0.15 else 2.5)
        b.cyl(r, z1 - z0, (x, y, (z0 + z1) / 2), m=M["cable"], verts=8 if r > 0.1 else 6)
        for _ in range(rnd.randint(0, 3)):
            z = rnd.uniform(z0, z1)
            b.cyl(r * 1.8, r * 3, (x, y, z), m=rnd.choice((M["dark"], M["truss"])), verts=8)
    return b.finish(name)


def cargo_cube(size, seed=0, name="cargo_cube", loc=(0, 0, 0), rot=(0, 0, 0), text=None):
    """White bevelled cargo cube centred on its origin, dark recessed handles on the four sides,
    corner protectors, small stencil text on the -Y face (frames 2380-2400)."""
    s = vec3(size, "size")
    M = mats()
    rnd = random.Random(seed)
    b = _B()
    b.box(s, m=M["hull"], bevel=min(s) * 0.06)
    hw = min(s) * 0.25
    for ax, sg in ((0, 1), (0, -1), (1, 1), (1, -1)):
        n = Vector((0, 0, 0))
        n[ax] = sg
        c = n * (s[ax] / 2 + 0.002) + Vector((0, 0, s.z * 0.1))
        Rm = _align(n)
        b.box((hw, hw * 0.35, s[ax] * 0.03), c, Rm, M["dark"])
        b.box((hw * 0.7, hw * 0.08, s[ax] * 0.045), c + Vector((0, 0, hw * 0.05)), Rm, M["truss"])
    for cx in (-1, 1):
        for cy in (-1, 1):
            for cz in (-1, 1):
                b.box((min(s) * 0.14,) * 3, (cx * s.x / 2 * 0.93, cy * s.y / 2 * 0.93, cz * s.z / 2 * 0.93),
                      m=M["dark"] if rnd.random() < 0.5 else M["truss"])
    txt = text or f"CG-{rnd.randint(10, 99)}"
    me = _label_mesh(txt, s.z * 0.07)
    b.mesh(me, Matrix.Translation((-s.x * 0.15, -s.y / 2 - 0.004, s.z * 0.3)) @ Matrix.Rotation(math.radians(90), 4, 'X'), M["ink"])
    bpy.data.meshes.remove(me)
    if rnd.random() < 0.6:
        b.box((s.x * 0.12, 0.004, s.z * 0.05), (s.x * 0.25, -s.y / 2 - 0.004, s.z * 0.3), m=M["red"])
    return b.finish(name, loc, rot)


def greebles(obj_or_bounds, density, seed=0, name="greebles", scale=1.0):
    """Scatter small boxes / pipes / antennas. obj_or_bounds = a mesh object (scattered on its
    faces, weighted by area, oriented by the face normal, downward faces skipped) or bounds
    ((x0,y0,z0),(x1,y1,z1)) (scattered on the top plane z1). density = pieces per square metre.
    scale ~ typical piece size in m (default 1.0 -> 0.15..0.8 m)."""
    rnd = random.Random(seed)
    M = mats()
    b = _B()
    samples = []
    if isinstance(obj_or_bounds, bpy.types.Object):
        o = obj_or_bounds
        if o.type != 'MESH':
            die("greebles: object must be a mesh")
        W = o.matrix_world
        N = W.to_3x3().inverted().transposed()
        polys = []
        for p in o.data.polygons:
            nw = (N @ p.normal).normalized()
            if nw.z < -0.3:
                continue
            area = p.area * abs(W.to_3x3().determinant()) ** (2 / 3)
            polys.append((area, p, nw))
        total = sum(a for a, _, _ in polys)
        cnt = int(total * density)
        if not polys or cnt == 0:
            die(f"greebles: no upward/side faces or density too low on '{o.name}'")
        acc = []
        s = 0.0
        for a, p, nw in polys:
            s += a
            acc.append(s)
        import bisect
        for _ in range(cnt):
            i = min(bisect.bisect(acc, rnd.uniform(0, total)), len(polys) - 1)
            _, p, nw = polys[i]
            vs = [W @ o.data.vertices[v].co for v in p.vertices]
            w = [rnd.random() for _ in vs]
            sw = sum(w)
            pt = sum((v * (wi / sw) for v, wi in zip(vs, w)), Vector())
            samples.append((pt, nw))
    else:
        (x0, y0, z0), (x1, y1, z1) = vec3(obj_or_bounds[0]), vec3(obj_or_bounds[1])
        cnt = int(abs(x1 - x0) * abs(y1 - y0) * density)
        for _ in range(cnt):
            samples.append((Vector((rnd.uniform(x0, x1), rnd.uniform(y0, y1), z1)), Vector((0, 0, 1))))
    for pt, n in samples:
        Rm = _align(n)
        k = rnd.random()
        s = scale * rnd.uniform(0.15, 0.8)
        mm = rnd.choice((M["dark"], M["dark"], M["hull"], M["truss"], M["hull_dirty"]))
        if k < 0.55:
            dims = (s * rnd.uniform(0.5, 1.5), s * rnd.uniform(0.5, 1.5), s * rnd.uniform(0.2, 0.7))
            b.box(dims, pt + n * dims[2] / 2, Rm @ Matrix.Rotation(rnd.uniform(0, 3.14), 3, 'Z'), mm)
        elif k < 0.8:
            h = s * rnd.uniform(0.3, 0.8)
            b.cyl(s * 0.3, h, pt + n * h / 2, Rm, mm, 10)
        elif k < 0.92:
            t = Rm @ Vector((1, 0, 0))
            L = s * rnd.uniform(2, 5)
            r = s * 0.08
            b.tube(pt + n * r * 1.5 - t * L / 2, pt + n * r * 1.5 + t * L / 2, r, M["dark"], 8)
        else:
            h = s * rnd.uniform(2, 4)
            b.tube(pt, pt + n * h, s * 0.03, M["truss"], 6)
            b.sphere(s * 0.07, pt + n * h, M["red"], 8, 4)
    return b.finish(name)


def tank(radius, length, seed=0, name="tank", loc=(0, 0, 0), rot=(0, 0, 0)):
    """Horizontal pressure tank along local X (centred): cylinder with domed ends, weld bands and
    two saddle supports underneath (bottom of the saddles at z = -radius*1.25)."""
    R, L = float(radius), float(length)
    M = mats()
    b = _B()
    body = max(1e-3, L - 1.2 * R)
    X = Matrix.Rotation(math.radians(90), 3, 'Y')
    b.cyl(R, body, r=X, m=M["hull"], verts=32)
    for sg in (-1, 1):
        tmp = bmesh.new()
        bmesh.ops.create_uvsphere(tmp, u_segments=32, v_segments=8, radius=R)
        bmesh.ops.delete(tmp, geom=[v for v in tmp.verts if v.co.z * sg < -1e-6], context='VERTS')
        bmesh.ops.scale(tmp, vec=(1, 1, 0.6), verts=tmp.verts)
        bmesh.ops.translate(tmp, vec=(0, 0, sg * body / 2), verts=tmp.verts)
        bmesh.ops.transform(tmp, matrix=X.to_4x4(), verts=tmp.verts)
        b._merge(tmp, M["hull"])
    for x in (-body / 2, 0.0, body / 2):
        b.cyl(R * 1.015, max(0.03, L * 0.015), (x, 0, 0), X, M["truss"], 32)
    for x in (-body * 0.3, body * 0.3):
        b.box((R * 0.25, R * 1.5, R * 0.7), (x, 0, -R * 0.9), m=M["dark"])
        b.box((R * 0.6, R * 1.7, R * 0.12), (x, 0, -R * 1.19), m=M["dark"])
    return b.finish(name, loc, rot)


def antenna(height, seed=0, name="antenna", loc=(0, 0, 0), rot=(0, 0, 0)):
    """Mast from z=0 to `height` with cross-bars, a small dish and a red tip light."""
    Hh = float(height)
    M = mats()
    rnd = random.Random(seed)
    b = _B()
    r = max(0.015, Hh * 0.012)
    b.cyl(r * 3, Hh * 0.05, (0, 0, Hh * 0.025), m=M["dark"], verts=10)
    b.tube((0, 0, 0), (0, 0, Hh), r, M["truss"], 8)
    for _ in range(rnd.randint(2, 4)):
        z = rnd.uniform(Hh * 0.3, Hh * 0.9)
        L = Hh * rnd.uniform(0.1, 0.3)
        a = rnd.uniform(0, math.pi)
        d = Vector((math.cos(a), math.sin(a), 0)) * L / 2
        b.tube(Vector((0, 0, z)) - d, Vector((0, 0, z)) + d, r * 0.6, M["truss"], 6)
    if rnd.random() < 0.8:
        zd = Hh * rnd.uniform(0.5, 0.75)
        dr = Hh * 0.12
        dirv = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), 0.6)).normalized()
        b.cyl(dr, dr * 0.35, Vector((0, 0, zd)) + dirv * dr * 0.4, _align(dirv), M["hull"], 16, r2=dr * 0.2)
    b.sphere(r * 2.5, (0, 0, Hh), M["red"], 8, 4)
    return b.finish(name, loc, rot)
