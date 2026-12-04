"""Local profiles and cutters shared by the three coach mouldings."""
from math import hypot
from build123d import (Axis, Circle, Edge, Face, Plane, Polygon, Pos,
                       Rectangle, RectangleRounded, Solid, Wire, chamfer, fillet)
from cad import params
from cad.util import prism_yz

L = params.LEVELS
W = params.HALF_WIDTH
FALLBACKS = set()


def finish(shape, edges, radius, label, bevel=False):
    edges = list(edges)
    if not edges:
        return shape
    try:
        result = (chamfer if bevel else fillet)(edges, radius)
        if result.is_valid and result.volume > 0:
            return result
    except (ValueError, RuntimeError):
        pass
    FALLBACKS.add(label)
    return shape


def outline(f, inset=0):
    if "circle" in f:
        x, y, r = f["circle"]
        return (Pos(x, y) * Circle(r - inset)).face()
    if "rect" in f:
        a, b, c, d = f["rect"]
        w, h = b-a-2*inset, d-c-2*inset
        r = min(max(0, f.get("r", 0)-inset), min(w,h)/2-1e-6)
        obj = RectangleRounded(w,h,r) if r > 0 else Rectangle(w,h)
        return (Pos((a+b)/2,(c+d)/2) * obj).face()
    wire = Polygon(*map(tuple,f["poly"]), align=None).face().outer_wire()
    return Face(wire.offset_2d(-inset)) if inset else Face(wire)


def profile(f, ring=False):
    outer = outline(f)
    if ring:
        return Face(outer.outer_wire(), [outline(f,f["w"]).outer_wire()])
    return outer


def slab(face, plane, start, end):
    base = plane.from_local_coords(face)
    direction = plane.z_dir
    return Solid.extrude(base.translate(direction*start), direction*(end-start))


def wall(face, y0, y1):
    return slab(face, Plane.XZ, -y0, -y1)


def merge(shapes):
    shapes = [s for s in shapes if s is not None and s.solids()]
    if not shapes:
        return None
    return shapes[0].fuse(*shapes[1:]) if len(shapes)>1 else shapes[0]


def bounds_touch(a,b):
    return all(q >= r-1e-6 and s >= p-1e-6 for p,q,r,s in
               zip(a.min,a.max,b.min,b.max))


def cut(shape, tools):
    bb = shape.bounding_box()
    hits = [s for s in tools if bounds_touch(bb,s.bounding_box())]
    return shape.cut(*hits) if hits else shape


def width_at(z, half):
    slope = (W["body_colour"]-W["roof_edge"])/(L["roof_edge"]-L["wall_top"])
    return half - max(0, z-L["wall_top"])*slope


def side_relief(f, sign, half, height, embed=0.025):
    face = profile(f, f["kind"]=="rib")
    bb = face.bounding_box()
    lo, hi = bb.min.Y-.01, bb.max.Y+.01
    slope=(W["body_colour"]-W["roof_edge"])/(L["roof_edge"]-L["wall_top"])
    knee=L["wall_top"]+(W["body_colour"]-half)/slope
    zlevels = sorted(set([lo, hi] + ([knee] if lo<knee<hi else [])))
    def carrier(z):
        return min(half,width_at(z,W["body_colour"]))
    if hi <= knee or half==W["black_skirt"]:
        return wall(face, sign*(half-embed), sign*(half+height))
    # A section of the canted wall displaced sideways. Retains the X,Z drawing.
    yz = [(sign*(carrier(z)+height),z) for z in zlevels]
    yz += [(sign*(carrier(z)-embed),z) for z in reversed(zlevels)]
    band = prism_yz(yz, bb.min.X-.01,bb.max.X+.01)
    return wall(face,sign*(half-8),sign*(half+height+1)) & band


def groove(path, width, depth, point, split=None):
    """Capped V tools. point(u,v,h) maps the drawing to its carrier surface."""
    tools = []
    for (x,y),(u,v) in zip(path,path[1:]):
        length = hypot(u-x,v-y)
        nx,ny = -(v-y)*width/(2*length),(u-x)*width/(2*length)
        ts = [0,1] if split is None else sorted({0,1,*split(x,y,u,v)})
        wires = []
        for t in ts:
            a,b=x+(u-x)*t,y+(v-y)*t
            pts = [point(a+nx,b+ny,.65),point(a+nx,b+ny,0),
                   point(a,b,-depth),point(a-nx,b-ny,0),point(a-nx,b-ny,.65)]
            wires.append(Wire.make_polygon(pts,close=True))
        tools.append(Solid.make_loft(wires,ruled=True))
    return tools


def side_grooves(f, sign, half):
    def split(x,z,u,v):
        if min(z,v)<L["wall_top"]<max(z,v):
            return [(L["wall_top"]-z)/(v-z)]
        return []
    return groove(f["path"], f["w"], -f["h"],
                  lambda x,z,d:(x,sign*(width_at(z,half)+d),z), split)


def crown(car):
    edge, top = L["roof_edge"],params.roof_top(car)
    sag = top-edge
    radius = (W["roof_edge"]**2+sag*sag)/(2*sag)
    return lambda y: top-radius+(radius**2-y*y)**.5


def envelope(car):
    a,b = params.CARS[car]
    y, e = W["body_colour"],W["roof_edge"]
    z, h = L["wall_top"],L["roof_edge"]
    floor=L["sill_bottom"]
    points=[(a,-y,floor),(a,y,floor),(a,y,z),(a,e,h)]
    edges=[Edge.make_line(p,q) for p,q in zip(points,points[1:])]
    edges.append(Edge.make_three_point_arc(points[-1],(a,0,params.roof_top(car)),(a,-e,h)))
    rest=[(a,-e,h),(a,-y,z),points[0]]
    edges.extend(Edge.make_line(p,q) for p,q in zip(rest,rest[1:]))
    out=Solid.extrude(Face(Wire(edges)), (b-a,0,0))
    out=finish(out,[ed for ed in out.edges().filter_by(Axis.X) if ed.center().Z>floor+1],.5,car+" roof shoulders")
    ends=[ed for ed in out.edges() if ed.bounding_box().size.X<1e-5]
    return finish(out,ends,.3,car+" end perimeter",True)
