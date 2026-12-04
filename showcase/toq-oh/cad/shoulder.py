"""Flip-out shoulder in its stowed position. All sections share the peg centreline."""
from math import sqrt

from cad import params
from cad.util import box, cyl_x, cyl_z, prism_xy, prism_yz, safe_chamfer


def _octagon(y, z, w, h, cut, x0, x1):
    corners = [(-w+cut, -h), (w-cut, -h), (w, -h+cut), (w, h-cut),
               (w-cut, h), (-w+cut, h), (-w, h-cut), (-w, -h+cut)]
    return prism_yz([(y+a, z+b) for a, b in corners], x0, x1)


def build_shoulder():
    data = params.SHOULDER
    x, y = data["pivot"]
    z = params.JOINTS["shoulder_swing"]["origin"][2]
    k = data["knuckle"]

    def knuckle_section(lo, hi, inset):
        r = k["front_radius"] - inset
        aft = k["x"][1] - inset
        # The only vertical corners are the two at the aft end.
        outline = [(x, y-r), (aft-.8, y-r), (aft, y-r+.8), (aft, y+r-.8),
                   (aft-.8, y+r), (x, y+r)]
        return prism_xy(outline, lo, hi) + cyl_z(r, lo, hi, x, y)

    seam = z - .2
    knuckle = knuckle_section(k["z"][0], seam-.15, 0).fuse(
        knuckle_section(seam-.15, seam+.15, .3), knuckle_section(seam+.15, k["z"][1], 0))
    neck = data["neck"]
    bridge = box(*neck["x"], *neck["y"], *neck["z"])
    collar = data["collar"]
    a, b = collar["x"]
    # Each shallow circumferential cut has an offset face on all eight flats.
    stations = [a, a+3.3-.15, a+3.3+.15, b-3.3-.15, b-3.3+.15, b]
    collar_sections = []
    for index, (lo, hi) in enumerate(zip(stations, stations[1:])):
        d = .3 if index in (1, 3) else 0
        collar_sections.append(_octagon(y, z, collar["half_y"]-d, collar["half_z"]-d,
                                        collar["chamfer"]-(2-sqrt(2))*d, lo, hi))
    shaft = cyl_x(data["shaft"]["r"], *data["shaft"]["x"], y, z)
    head = data["head"]
    a, b = head["x"]
    h = head["across_flats"]/2
    cap = _octagon(y, z, h, h, h*(2-sqrt(2)), a, b)
    bevel = safe_chamfer(cap, cap.edges(), .5)
    if bevel is cap:
        print("FINISH FALLBACK shoulder head: 0.5 mm chamfer")
    cap = bevel - cyl_x(head["hole_r"], b-head["hole_depth"], b+1, y, z)
    pin = cyl_z(data["pin"]["r"], *data["pin"]["z"], x, y)
    casting = knuckle.fuse(bridge, *collar_sections, shaft, cap) - pin
    return {"shoulder_casting__grey_joint": casting, "shoulder_hinge__grey_joint": pin}
