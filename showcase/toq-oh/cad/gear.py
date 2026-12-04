"""Moulded side relief and the separate underfloor rollers, in rail coordinates."""
from build123d import Axis, Plane

from cad import params
from cad.util import box, cyl_x, cyl_y, prism_xz, rbox


def _bogie(a, b):
    """Right-hand casting. Each succeeding layer projects further outboard."""
    z = params.LEVELS["wheel_centre"]
    c = (a+b)/2
    back = box(a-5.5, b+5.5, 16.4, 17.6, 1.2, 8.6)
    detail = []
    for x in (a, b):
        disc = cyl_y(3.9, 17.6, 18.4, x, z)
        tyre = cyl_y(3.9, 18.4, 18.8, x, z) - cyl_y(3.1, 18.3, 18.9, x, z)
        hub = cyl_y(1.3, 18.4, 19.2, x, z)
        axle_box = rbox(x-1.7, x+1.7, 19.2, 19.5, z-1.7, z+1.7, .6, Axis.Y)
        cap = cyl_y(1, 19.5, 19.9, x, z)
        detail.append(disc.fuse(tyre, hub, axle_box, cap))

    profile = [(a-4.6, 6.6), (b+4.6, 6.6), (b+4.6, 5.2), (b-2.2, 5.2),
               (c+3.6, 3), (c-3.6, 3), (a+2.2, 5.2), (a-4.6, 5.2)]
    frame = prism_xz(profile, 18.4, 19.4)
    for sign in (-1, 1):
        triangle = [(c+sign*2.9, 5.95), (c+sign*2.9, 3.8), (c+sign*((b-a)/2-2.8), 5.95)]
        frame -= prism_xz(triangle, 18.3, 19.5)
    spring = box(c-2.4, c+2.4, 17.6, 19.7, 4.6, 7.8)
    for level in (5.1, 5.95, 6.8):
        spring -= box(c-2.5, c+2.5, 19.4, 19.8, level, level+.3)
    detail.extend((frame, spring, cyl_x(.35, a, b, 19.3, 2.2)))
    for lo in (a-4.95, b+3.95):
        detail.append(box(lo, lo+1, 18.4, 19.2, 2.6, 5.6))
    return back.fuse(*detail)


def _equipment(rect):
    x0, x1, z0, z1 = rect
    shell = box(x0, x1, 15.5, 19.3, z0, z1)
    pitch = (x1-x0)/3
    # Pocket the three panels to leave a continuous 0.5 border and the two dividers.
    limits = [x0+.5, x0+pitch-.25, x0+pitch+.25, x1-pitch-.25, x1-pitch+.25, x1-.5]
    for a, b in zip(limits[::2], limits[1::2]):
        shell -= box(a, b, 18.8, 19.4, z0+.5, z1-.6)
    return shell


def build_running_gear(car):
    x0, x1 = params.CARS[car]
    bogies = [item["axles"] for item in params.BOGIES if item["car"] == car]
    if not bogies:
        raise ValueError(f"No running gear defined for {car}")
    right = [_bogie(*axles) for axles in bogies]
    right += [_equipment(item["rect"]) for item in params.UNDERFLOOR_BOXES if item["car"] == car]
    a, b = x0+.6, x1-.6
    floor = box(a, b, -16.4, 16.4, 6, params.LEVELS["sill_bottom"])
    ribs = []
    station = a+3
    while station+.3 <= b:
        ribs.append(box(station-.3, station+.3, -16.4, 16.4, 5.5, 6))
        station += 6
    floor = floor.fuse(*ribs) - box(a-1, b+1, -3, 3, 5, 7)
    pieces = {}
    for label, x in zip(("fore", "aft"), (min(min(p) for p in bogies), max(max(p) for p in bogies))):
        pin = cyl_y(.9, -8, 8, x, 3.2)
        pieces[f"{car}_{label}_axle__pin"] = pin
        for side, y in (("left", -6), ("right", 6)):
            roller = cyl_y(3, y-1.2, y+1.2, x, 3.2)
            pieces[f"{car}_{label}_{side}_roller__black"] = roller - cyl_y(.95, y-1.3, y+1.3, x, 3.2)
            # Wheel wells clear the crown of the rollers and any transverse rib.
            floor -= cyl_y(3.1, y-1.28, y+1.28, x, 3.2)
            v0, v1 = sorted((y*1.22, y*1.33))
            cheek = rbox(x-1.55, x+1.55, v0, v1, 1.7, 6.5, .55, Axis.Y)
            floor += cheek - cyl_y(.95, v0-.1, v1+.1, x, 3.2)
    underframe = floor.fuse(*right, *(piece.mirror(Plane.XZ) for piece in right))
    return {f"{car}_underframe__black": underframe, **pieces}
