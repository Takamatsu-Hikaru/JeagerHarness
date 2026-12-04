"""Ruled Green Ressha mouldings. Coordinates remain in the v3 survey frame."""
import json
from functools import lru_cache
from pathlib import Path

import numpy as np
from build123d import Axis, Circle, Compound, Edge, Face, Plane, Pos, Shell, Solid, Wire
from cad.relief import bounds_touch, slab, wall
from cad.util import box, cyl_y
from cad_bg.util import cyl_z_true

LINES = Path(__file__).resolve().parents[1] / "notes/blue_green/lines"


@lru_cache(None)
def table(end):
    return json.loads((LINES / (end + "_v3.json")).read_text(encoding="utf-8"))


def half_section(s):
    bottom = s["underside_z"]
    width = s["grey_low_edge"][0]
    points = np.array([(0, s["ridge_z"]), s["top_edge"], s["green_edge"],
                       s["grey_low_edge"], (width, bottom + .6),
                       (width - .6, bottom), (0, bottom)], dtype=float)
    for i in range(1, len(points) - 1):
        if np.linalg.norm(points[i] - points[i-1]) < .05:
            direction = points[i+1] - points[i]
            points[i] += .05 * direction / np.linalg.norm(direction)
    return points


def polygon(points):
    cleaned = []
    for p in points:
        if not cleaned or not np.array_equal(cleaned[-1], p):
            cleaned.append(tuple(p))
    if cleaned[0] == cleaned[-1]:
        cleaned.pop()
    return Wire.make_polygon(cleaned, close=True)


@lru_cache(None)
def hull(end, start=0, stop=None):
    rows = []
    for s in table(end)["stations"][start:stop]:
        half = half_section(s)
        ring = np.vstack([half, half[-2:0:-1] * [-1, 1]])
        rows.append(np.column_stack((np.full(len(ring), s["x"]), ring)))
    faces = [Face(polygon(rows[0])), Face(polygon(rows[-1]))]
    for a, b in zip(rows, rows[1:]):
        for j in range(len(a)):
            k = (j + 1) % len(a)
            p, q, r, t = a[j], a[k], b[k], b[j]
            if abs(np.dot(np.cross(q-p, r-p), t-p)) < 1e-9:
                faces.append(Face(polygon([p, q, r, t])))
            else:
                faces.append(Face.make_surface_from_curves(Edge.make_line(p, q),
                                                           Edge.make_line(t, r)))
    return Solid(Shell(faces)).clean()


def flat(points):
    return Face(polygon([(x, y, 0) for x, y in points]))


def prism_xz(points, low, high):
    return wall(flat(points), low, high)


def prism_xy(points, low, high):
    return slab(flat(points), Plane.XY, low, high)


def stroke(points, width, closed=False):
    pts = list(dict.fromkeys(tuple(p) for p in points))
    wire = Wire.make_polygon([(x, y, 0) for x, y in pts], close=closed)
    outer = wire.offset_2d(width / 2)
    return Face(outer, [wire.offset_2d(-width / 2)]) if closed else Face(outer)


def occupied(shape):
    return shape is not None and bool(shape.solids())


def cut(shape, tools):
    bb = shape.bounding_box()
    hits = [tool for tool in tools if occupied(tool) and bounds_touch(bb, tool.bounding_box())]
    return shape.cut(*hits) if hits else shape


def below(line):
    return prism_xz([*line, (line[-1][0], -10), (line[0][0], -10)], -28, 28)


def shell_tools(data):
    spec = data["shell_cuts"]
    seam = data["flank"]["seam"]
    slot, bay, pocket = [spec[k] for k in ("slot", "under_bay", "tab_pocket")]
    return [prism_xz([*seam, (50.4, 60), (34.31, 60)], -28, 28),
            box(slot["x_from"], 60, -slot["half_width"], slot["half_width"], -10, 60),
            box(bay["x_from"], 60, -bay["half_width"], bay["half_width"], -10, bay["z_to"]),
            box(pocket["x_from"], 60, -pocket["half_width"], pocket["half_width"], pocket["z_from"], 60)]


class Mould:
    def __init__(self, end):
        self.end = end
        self.data = table(end)
        self.prefix = "f_nose" if end == "foot" else "s_nose"
        self.xs = np.array([s["x"] for s in self.data["stations"]])
        self.inserts = {}
        self.cutters = []

    def layer(self, face, axis, low, high):
        """Project a drawing through two translates of the same local ruled stock."""
        bb = face.bounding_box()
        start = max(0, self.xs.searchsorted(bb.min.X) - 1)
        stop = min(len(self.xs), self.xs.searchsorted(bb.max.X, side="right") + 1)
        if stop <= start + 1:
            return None
        local = hull(self.end, start, stop)
        if axis == "z":
            mask = slab(face, Plane.XY, -12, 65)
            direction = np.array([0., 0., 1.])
        elif axis == "bottom":
            mask = slab(face, Plane.XY, -12, 65)
            direction = np.array([0., 0., -1.])
        else:
            mask = wall(face, 0, axis * 30)
            direction = np.array([0., axis, 0.])
        outer = local.translate(tuple(direction * high)) & mask
        if not occupied(outer):
            return None
        return outer.cut(local.translate(tuple(direction * low)))

    def add(self, name, mat, shape):
        if occupied(shape):
            self.inserts[self.prefix + "_" + name + "__" + mat] = shape

    def engrave(self, drawing, width, depth=.3, axis="z", closed=False):
        tool = self.layer(stroke(drawing, width, closed), axis, -depth, .8)
        if occupied(tool):
            self.cutters.append(tool)

    def top(self):
        p = self.data["plan"]
        if self.end == "foot":
            glass = p["glass"]
            seam = [(self.data["ridge"][4][0], 0), (self.xs[0], 0)]
            brows = [p["brow_top"], p["bonnet_crease"]]
        else:
            half = p["glass_right_half"]
            glass = [*half, *((x, -y) for x, y in reversed(half[:-1]))]
            seam = p["centre_seam"]
            arc = glass[1:-1]
            brows = [[(x + centre-half[-1][0], y) for x,y in arc]
                     for centre in p["brow_lines_centre_x"]]

        # The pane occupies the 0.4 mm rebate. The grooves retain black floors.
        marks = [stroke(p[name], .3) for name in ("glass_notch", "mullion")]
        # At the pointed end the rectangular notch crosses the curved pane edge.
        # Carry the same glass stock beneath that part of the engraved floor.
        rebate = slab(flat(glass), Plane.XY, 0, 1).fuse(*[
            slab(mark, Plane.XY, 0, 1) for mark in marks]).clean()
        footprint = rebate.faces().sort_by(Axis.Z)[0]
        pane = self.layer(footprint, "z", -.4, 0)
        self.cutters.append(pane)
        bands = [self.layer(stroke(glass, .3, True), "z", -.3, .8)]
        bands.extend(self.layer(mark, "z", -.3, .8) for mark in marks)
        self.cutters.extend(bands)
        self.add("glass", "glass", cut(pane, bands))
        for path in brows:
            self.engrave(path, .35)
        self.engrave(seam, .3)
        for hand, sign in (("r", 1), ("l", -1)):
            lamp = p["lamp_r"] if sign == 1 else (p["lamp_l"] if self.end == "foot" else
                                                   [(x,-y) for x,y in p["lamp_r"]])
            outline = self.layer(stroke(lamp, .3, True), "z", -.3, .8)
            lens = self.layer(flat(lamp), "z", 0, .25)
            self.cutters.append(outline)
            self.add("lamp_" + hand, "lamp", cut(lens, [outline]))
            if self.end == "foot":
                bar = [(x, sign*y) for x,y in p["black_bar_r"]]
                insert = self.layer(flat(bar), "z", -.3, 0)
                self.cutters.append(insert)
                self.add("bar_" + hand, "black", insert)

    def sides(self):
        foot = self.end == "foot"
        paint = self.data["wall_paint"]
        for hand, sign in (("r", 1), ("l", -1)):
            flash = paint["flash_polygon" if foot else "flash"]
            self.add("flash_"+hand, "white", self.layer(flat(flash), sign, 0, .3))
            if foot:
                self.foot_flank(hand, sign)
            else:
                x = paint["black_step_x"]
                z = np.interp(x, *np.array(paint["black_top"]).T)
                u = np.interp(x, self.xs, [s["underside_z"] for s in self.data["stations"]])
                self.engrave([(x,u),(x,z)], .3, axis=sign)
        if not foot:
            for name in ("pin_hole", "forward_hole"):
                x,z,r = self.data["holes_left_side"][name]
                self.hole(name, x,z,r,r+.6,-1,.3,6.)

    def hole(self, name, x,z,r,outer,sign,raised,depth, rim_only=False):
        bore = (Pos(x,z) * Circle(r)).face()
        annulus = Face((Pos(x,z) * Circle(outer)).face().outer_wire(), [bore.outer_wire()])
        rim = self.layer(annulus, sign, 0, raised)
        self.add(name+"_rim", "grey", rim)
        if rim_only:
            return
        tool = (self.layer(bore, sign, -depth, 1) if depth is not None
                else cyl_y(r, 0, sign*28, x,z))
        self.cutters.append(tool)
        if depth is not None:
            floor = self.layer(bore, sign, -depth-.04, -depth)
            self.cutters.append(floor)
            self.add(name+"_floor", "black", floor)

    def foot_flank(self, hand, sign):
        flank, details = self.data["flank"], self.data["details"]
        for i in ("1", "2"):
            name = "door_"+i
            frame = self.layer(stroke(flank[name], .55, True), sign, 0, .35)
            self.add(name+"_"+hand, "grey", frame)
            name = "window_"+i
            outline = self.layer(stroke(flank[name], .3, True), sign, -.6, .8)
            pocket = self.layer(flat(flank[name]), sign, -.34, .8)
            floor = self.layer(flat(flank[name]), sign, -.34, -.3)
            self.cutters.extend([outline, pocket])
            self.add(name+"_"+hand, "grey_pebble", cut(floor, [outline]))
        for x in details["double_line"]["x"]:
            self.engrave([(x,z) for z in details["double_line"]["z"]], .3, axis=sign)
        sill = details["door_lines"]["door_2_sill_line"]
        self.engrave([(sill["x"],z) for z in sill["z"]], .3, axis=sign)
        relief = []
        for key,width in (("hole_brackets",.5), ("chassis_ticks",.4)):
            if key == "hole_brackets" and sign < 0:
                continue
            for row in details[key]["lines"]:
                a,b = row["z"]
                x = row["x"]
                relief.append(self.layer(flat([(x-width/2,a),(x+width/2,a),(x+width/2,b),(x-width/2,b)]),
                                         sign, 0, .3))
        self.add("chassis_relief_"+hand, "black", relief[0].fuse(*relief[1:]))
        paint = self.data["wall_paint"]
        x = paint["tip_rule_x"]
        ledge = np.interp(x, self.xs, [s["grey_low_edge"][1] for s in self.data["stations"]])
        self.engrave([(x,paint["lip_top"][-1][1]), (x,ledge)], .3, axis=sign)
        if sign == 1:
            x,z,r = flank["pin_hole"]
            self.hole("pin_hole",x,z,r,flank["pin_hole_rim"][2],sign,.4,None)
            fh = flank["forward_hole"]
            self.hole("forward_hole",*fh["centre"],fh["bore_r"],fh["rim_r"],sign,.3,None,rim_only=True)
        blade = self.data["under"]["blade"]
        self.add("blade_"+hand, "black", prism_xz(flank["blade_front"],
                 *sorted((sign*blade["inner_half_width"],sign*blade["outer_half_width"]))))

    def paints(self, stock):
        stations = self.data["stations"]
        paint = self.data["wall_paint"]
        # Offset the masks slightly past each facet, including vertical flanks.
        ys = [(s["x"], s["green_edge"][0]+.04) for s in stations]
        plan = prism_xy([*ys, *((x,-y) for x,y in reversed(ys))], -12, 65)
        green_lo = below([(s["x"], s["green_edge"][1]-.04) for s in stations])
        green = (stock & plan).cut(green_lo)
        remainder = stock.cut(green)
        if self.end == "foot":
            side_x = next(s["x"] for s in stations if s["zone"] == "flank")
            lip = paint["lip_top"]
            wall_line = paint["black_top"]
            boundary = [*lip, *((s["x"], s["grey_low_edge"][1]-.04) for s in stations
                                 if lip[-1][0] <= s["x"] < side_x),
                        (side_x, np.interp(side_x, *np.array(wall_line).T)),
                        *((x,z) for x,z in wall_line if x > side_x)]
        else:
            boundary = paint["black_top"]
        black_mask = below(boundary)
        if self.end == "shoulder":
            # The black wall limit falls below the rising underside near the tip.
            floor = below([(s["x"], s["underside_z"]+.04) for s in stations])
            black_mask = black_mask.fuse(floor)
        black = remainder & black_mask
        middle = remainder.cut(black)
        flank = [s["x"] for s in stations if s["zone"] == "flank"]
        if self.end == "foot":
            ledge_mask = box(self.xs[0]-1, flank[0], -28,28,-12,65)
        else:
            ledge_lo = below([(s["x"], s["grey_low_edge"][1]-.04) for s in stations])
            ledge_mask = box(flank[-1],self.xs[-1]+1,-28,28,-12,65).cut(ledge_lo)
        # A flank and a ledge station specify different colours for the same
        # strip. Withhold that strip's paint where no transition X is given.
        ambiguous = next((a,b) for a,b in zip(stations,stations[1:])
                         if (a["zone"] == "flank") != (b["zone"] == "flank"))
        a,b = ambiguous
        transition = box(a["x"],b["x"],-28,28,-12,65)
        edge = below([(s["x"],s["grey_low_edge"][1]-.04) for s in (a,b)])
        raw = middle & transition.cut(edge)
        if occupied(raw):
            green = green.fuse(raw)
            middle = middle.cut(raw)
        light = middle & ledge_mask
        return {"body":green, "black":black, "grey_light":light, "grey":middle.cut(light)}

    def build(self):
        self.top()
        self.sides()
        if self.end == "foot":
            trims = shell_tools(self.data)
            tip = self.data["under"]["tip_hole"]
            # Depth follows the local underside along Z; radius is in final mm.
            face = cyl_z_true(tip["r_final"],-1,1,tip["x"]).faces().sort_by(
                Axis.Z)[-1].translate((0,0,-1))
            tool = self.layer(face, "bottom", -3., 1.)
            self.cutters.append(tool)
            floor = self.layer(face, "bottom", -3.04, -3.)
            self.cutters.append(floor)
            self.add("tip_hole_floor", "black", floor)
        else:
            from cad_bg.joints import cap_shell_cuts
            trims = cap_shell_cuts()
        stock = cut(hull(self.end), trims)
        colours = self.paints(stock)
        pieces = {self.prefix+"__"+mat:cut(s,self.cutters)
                  for mat,s in colours.items() if occupied(s)}
        for name,s in self.inserts.items():
            s = cut(s, trims)
            if occupied(s):
                pieces[name] = s
        return pieces


def foot_nose():
    from cad_bg.assembly import clear_foot
    return clear_foot(Mould("foot").build())


def shoulder_nose():
    return Mould("shoulder").build()
