"""Mesh primitives built with bmesh. Scale is always baked into the mesh; loc/rot are kept as the
object transform, so the object origin is the part's natural pivot (centre, or p0 for tube/truss)."""
import math
import os

import bmesh
import bpy
from mathutils import Matrix, Vector

from .util import die, vec3, euler_deg, link, set_material

DEFAULT_FONT = r"C:\Windows\Fonts\arialbd.ttf"
_SMOOTH_ANGLE = math.radians(35.0)


def _finish(name, bm, loc=(0, 0, 0), rot=(0, 0, 0), mat=None, smooth=True, angle=_SMOOTH_ANGLE):
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    if smooth:
        me.shade_smooth()
        me.set_sharp_from_angle(angle=angle)
    obj = bpy.data.objects.new(name, me)
    obj.location = vec3(loc, "loc")
    obj.rotation_euler = euler_deg(rot)
    link(obj)
    set_material(obj, mat)
    return obj


def box(name, size, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.0, mat=None):
    """Box with full extents size=(x,y,z) centred on its origin. rot in degrees XYZ."""
    s = vec3(size, "size")
    if min(s) <= 0:
        die(f"box '{name}': size must be > 0, got {tuple(s)}")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=s, verts=bm.verts)
    bevel = min(float(bevel), 0.49 * min(s))
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, offset_type='OFFSET', segments=2,
                        profile=0.5, affect='EDGES', clamp_overlap=True)
    return _finish(name, bm, loc, rot, mat, smooth=bevel > 0)


def _add_cyl(bm, radius, depth, verts, matrix, cap=True, r2=None):
    bmesh.ops.create_cone(bm, cap_ends=cap, cap_tris=False, segments=max(3, int(verts)),
                          radius1=float(radius), radius2=float(radius if r2 is None else r2),
                          depth=float(depth), matrix=matrix)


def cyl(name, radius, depth, loc=(0, 0, 0), rot=(0, 0, 0), verts=32, bevel=0.0, mat=None):
    """Cylinder along local Z (before rot), centred on its origin."""
    if radius <= 0 or depth <= 0:
        die(f"cyl '{name}': radius and depth must be > 0")
    bm = bmesh.new()
    _add_cyl(bm, radius, depth, verts, Matrix.Identity(4))
    bevel = min(float(bevel), 0.49 * min(radius, depth / 2))
    if bevel > 0:
        bm.normal_update()
        rim = [e for e in bm.edges if len(e.link_faces) == 2 and
               abs(abs(e.link_faces[0].normal.z) - abs(e.link_faces[1].normal.z)) > 0.5]
        bmesh.ops.bevel(bm, geom=rim, offset=bevel, offset_type='OFFSET', segments=2, profile=0.5,
                        affect='EDGES', clamp_overlap=True)
    return _finish(name, bm, loc, rot, mat)


def _align_z(p0, p1):
    """Matrix moving local Z axis onto p0->p1 with origin at p0, and the length."""
    p0, p1 = vec3(p0, "p0"), vec3(p1, "p1")
    d = p1 - p0
    if d.length < 1e-9:
        die(f"p0 and p1 are the same point {tuple(p0)}")
    q = d.to_track_quat('Z', 'Y')
    return Matrix.Translation(p0) @ q.to_matrix().to_4x4(), d.length


def tube(name, p0, p1, radius, verts=12, mat=None):
    """Cylinder from point p0 to point p1. Object origin is p0, local Z points to p1."""
    if radius <= 0:
        die(f"tube '{name}': radius must be > 0")
    m, L = _align_z(p0, p1)
    bm = bmesh.new()
    _add_cyl(bm, radius, L, verts, Matrix.Translation((0, 0, L / 2)))
    obj = _finish(name, bm, mat=mat)
    obj.matrix_world = m
    return obj


def truss(name, p0, p1, width, bays, chord_r=None, mat=None):
    """Square lattice girder from p0 to p1: 4 chords, battens at every bay station, one diagonal
    per bay on each face (alternating). width = chord centre spacing. Origin p0, local Z to p1.
    Default chord radius = 4% of width; battens/diagonals = 60% of chord radius."""
    bays = int(bays)
    if bays < 1 or width <= 0:
        die(f"truss '{name}': bays must be >= 1 and width > 0")
    m, L = _align_z(p0, p1)
    cr = float(chord_r) if chord_r else width * 0.04
    br = cr * 0.6
    h = width / 2.0
    corners = [Vector((-h, -h)), Vector((h, -h)), Vector((h, h)), Vector((-h, h))]
    bm = bmesh.new()

    def member(a, b, r, nv):
        a, b = Vector(a), Vector(b)
        d = b - a
        q = d.to_track_quat('Z', 'Y')
        _add_cyl(bm, r, d.length, nv, Matrix.Translation((a + b) / 2) @ q.to_matrix().to_4x4())

    for c in corners:
        member((c.x, c.y, 0), (c.x, c.y, L), cr, 8)
    dz = L / bays
    for i in range(bays + 1):
        for j in range(4):
            a, b = corners[j], corners[(j + 1) % 4]
            member((a.x, a.y, i * dz), (b.x, b.y, i * dz), br, 6)
    for i in range(bays):
        for j in range(4):
            a, b = corners[j], corners[(j + 1) % 4]
            if (i + j) % 2:
                a, b = b, a
            member((a.x, a.y, i * dz), (b.x, b.y, (i + 1) * dz), br, 6)
    obj = _finish(name, bm, mat=mat)
    obj.matrix_world = m
    return obj


def ring(name, radius, minor, loc=(0, 0, 0), rot=(0, 0, 0), segs=64, mat=None):
    """Torus in the local XY plane (axis Z before rot): major radius `radius`, tube radius `minor`."""
    if radius <= 0 or minor <= 0:
        die(f"ring '{name}': radius and minor must be > 0")
    segs = max(8, int(segs))
    mseg = 12 if minor < radius * 0.2 else 16
    bm = bmesh.new()
    grid = []
    for i in range(segs):
        a = 2 * math.pi * i / segs
        ca, sa = math.cos(a), math.sin(a)
        row = []
        for j in range(mseg):
            b = 2 * math.pi * j / mseg
            rr = radius + minor * math.cos(b)
            row.append(bm.verts.new((rr * ca, rr * sa, minor * math.sin(b))))
        grid.append(row)
    for i in range(segs):
        for j in range(mseg):
            i2, j2 = (i + 1) % segs, (j + 1) % mseg
            bm.faces.new((grid[i][j], grid[i2][j], grid[i2][j2], grid[i][j2]))
    return _finish(name, bm, loc, rot, mat, angle=math.radians(60))


_cap_cache = {}


def _font(path):
    path = os.path.abspath(path or DEFAULT_FONT)
    if not os.path.isfile(path):
        die(f"label: font file not found: {path}")
    for f in bpy.data.fonts:
        if f.filepath and os.path.normcase(os.path.abspath(bpy.path.abspath(f.filepath))) == os.path.normcase(path):
            return f
    return bpy.data.fonts.load(path)


def _text_mesh(text, fnt, size, extrude):
    cu = bpy.data.curves.new("_sr_txt", type='FONT')
    cu.body = text
    cu.font = fnt
    cu.size = size
    cu.extrude = extrude
    cu.align_x = 'CENTER'
    cu.align_y = 'CENTER'
    cu.resolution_u = 4
    tmp = bpy.data.objects.new("_sr_txt", cu)
    bpy.context.scene.collection.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(cu)
    return me


def _cap_height(fnt):
    """Height of a capital 'H' at font size 1 (measured once per font)."""
    if fnt.name not in _cap_cache:
        me = _text_mesh("H", fnt, 1.0, 0.0)
        ys = [v.co.y for v in me.vertices]
        _cap_cache[fnt.name] = (max(ys) - min(ys)) if ys else 0.7
        bpy.data.meshes.remove(me)
    return _cap_cache[fnt.name] or 0.7


def label(text, height, loc=(0, 0, 0), rot=(0, 0, 0), mat=None, font=None, extrude=0.002):
    """Text as a mesh decal. height = capital-letter height in metres. Text lies in local XY,
    reads along +X, faces +Z, centred on the origin. rot=(90,0,0) stands it up facing -Y.
    font: path to .ttf/.ttc (default Arial Bold; for Chinese e.g. C:\\Windows\\Fonts\\msyhbd.ttc)."""
    if not str(text).strip():
        die("label: text is empty")
    fnt = _font(font)
    size = float(height) / _cap_height(fnt)
    me = _text_mesh(str(text), fnt, size, float(extrude))
    if len(me.vertices) == 0:
        die(f"label: font {fnt.filepath} produced no geometry for {text!r} (missing glyphs?)")
    nm = "label_" + str(text)[:20]
    me.name = nm
    obj = bpy.data.objects.new(nm, me)
    obj.location = vec3(loc, "loc")
    obj.rotation_euler = euler_deg(rot)
    link(obj)
    set_material(obj, mat)
    return obj


def join(objs, name):
    """Join mesh objects into one (materials kept). The result keeps the first object's transform."""
    objs = [o for o in objs if o is not None]
    if not objs:
        die("join: empty object list")
    for o in objs:
        if o.type != 'MESH':
            die(f"join: '{o.name}' is not a mesh ({o.type})")
    if len(objs) > 1:
        with bpy.context.temp_override(active_object=objs[0], object=objs[0],
                                       selected_objects=objs, selected_editable_objects=objs):
            bpy.ops.object.join()
    res = objs[0]
    res.name = name
    res.data.name = name
    return res


def collection(name, objs=None):
    """Get or create collection `name` (linked under the scene collection) and MOVE objs into it.
    Objects' children are not moved automatically - pass them too."""
    coll = bpy.data.collections.get(name)
    if coll is None:
        coll = bpy.data.collections.new(name)
    sc = bpy.context.scene
    if coll.name not in sc.collection.children:
        try:
            sc.collection.children.link(coll)
        except RuntimeError:
            pass
    for o in (objs or []):
        for c in list(o.users_collection):
            if c != coll:
                c.objects.unlink(o)
        if o.name not in coll.objects:
            coll.objects.link(o)
    return coll


def _need_mesh(obj, fn):
    if obj is None or obj.type != 'MESH':
        die(f"{fn}: needs a mesh object")


def _dup_transform(obj, mats_local):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    base = list(bm.verts) + list(bm.edges) + list(bm.faces)
    for m in mats_local:
        dup = bmesh.ops.duplicate(bm, geom=base)
        vs = [g for g in dup["geom"] if isinstance(g, bmesh.types.BMVert)]
        bmesh.ops.transform(bm, matrix=m, verts=vs)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return obj


def array_linear(obj, count, offset):
    """Replace obj's mesh by `count` copies, copy i shifted by i*offset (world-space metres)."""
    _need_mesh(obj, "array_linear")
    count = int(count)
    if count < 2:
        return obj
    W = obj.matrix_world.copy()
    Wi = W.inverted()
    off = vec3(offset, "offset")
    return _dup_transform(obj, [Wi @ Matrix.Translation(off * i) @ W for i in range(1, count)])


def array_radial(obj, count, axis='Z', center=(0, 0, 0)):
    """Replace obj's mesh by `count` copies rotated evenly about a world axis through `center`."""
    _need_mesh(obj, "array_radial")
    count = int(count)
    if count < 2:
        return obj
    ax = str(axis).upper()
    if ax not in ("X", "Y", "Z"):
        die(f"array_radial: axis must be 'X', 'Y' or 'Z', got {axis}")
    c = vec3(center, "center")
    W = obj.matrix_world.copy()
    Wi = W.inverted()
    mats = [Wi @ Matrix.Translation(c) @ Matrix.Rotation(2 * math.pi * i / count, 4, ax)
            @ Matrix.Translation(-c) @ W for i in range(1, count)]
    return _dup_transform(obj, mats)
