"""Small build123d helpers. Millimetres. All shapes are plain solids/compounds (algebra API)."""
from build123d import (Axis, Box, Compound, Cylinder, Plane, Polygon, Pos, Rot, Sphere, chamfer, extrude,
                       fillet, loft, RectangleRounded, Rectangle)


def box(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))


def rbox(x0, x1, y0, y1, z0, z1, r, axis=Axis.Z):
    """Box with the four edges parallel to `axis` rounded."""
    b = Box(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))
    b = fillet(b.edges().filter_by(axis), r)
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * b


def fbox(x0, x1, y0, y1, z0, z1, r):
    """Box with every edge rounded."""
    b = fillet(Box(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)).edges(), r)
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * b


def cyl_x(r, x0, x1, y, z):
    return Pos((x0 + x1) / 2, y, z) * Rot(0, 90, 0) * Cylinder(r, abs(x1 - x0))


def cyl_y(r, y0, y1, x, z):
    return Pos(x, (y0 + y1) / 2, z) * Rot(90, 0, 0) * Cylinder(r, abs(y1 - y0))


def cyl_z(r, z0, z1, x=0.0, y=0.0):
    return Pos(x, y, (z0 + z1) / 2) * Cylinder(r, abs(z1 - z0))


def sphere(r, x=0.0, y=0.0, z=0.0):
    return Pos(x, y, z) * Sphere(r)


def _place(solid, axis, lo):
    """Shift an extruded solid so its bounding-box minimum along `axis` (0,1,2) equals lo.
    Extrusion direction depends on polygon winding, so never trust it."""
    bb = solid.bounding_box()
    cur = (bb.min.X, bb.min.Y, bb.min.Z)[axis]
    d = [0.0, 0.0, 0.0]
    d[axis] = lo - cur
    return Pos(*d) * solid


def prism_xz(points, y0, y1):
    """Extrude a polygon given in (x, z) along Y from y0 to y1."""
    face = Plane.XZ * Polygon(*points, align=None)
    return _place(extrude(face, amount=abs(y1 - y0)), 1, min(y0, y1))


def prism_yz(points, x0, x1):
    """Extrude a polygon given in (y, z) along X from x0 to x1."""
    face = Plane.YZ * Polygon(*points, align=None)
    return _place(extrude(face, amount=abs(x1 - x0)), 0, min(x0, x1))


def prism_xy(points, z0, z1):
    face = Polygon(*points, align=None)
    return _place(extrude(face, amount=abs(z1 - z0)), 2, min(z0, z1))


def rrect_prism(xw, y0, y1, r, z0, z1):
    """Rounded-rectangle column: width xw centred on x=0, y from y0 to y1, corner radius r."""
    face = RectangleRounded(xw, y1 - y0, r)
    return Pos(0, (y0 + y1) / 2, min(z0, z1)) * extrude(face, amount=abs(z1 - z0))


def safe_fillet(shape, edges, r):
    try:
        out = fillet(edges, r)
        if out.is_valid and out.volume > 0:
            return out
    except Exception:
        pass
    return shape


def safe_chamfer(shape, edges, d):
    try:
        out = chamfer(edges, d)
        if out.is_valid and out.volume > 0:
            return out
    except Exception:
        pass
    return shape


def mirror_x(shape):
    return shape.mirror(Plane.YZ)


def union(shapes):
    out = None
    for s in shapes:
        if s is None:
            continue
        out = s if out is None else out + s
    return out
