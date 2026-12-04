"""Rigid car-end mechanisms at zero slide and roll."""
from cad import params
from cad.util import box, cyl_x, prism_xz, safe_fillet


def build_link():
    bellows, tongue = (params.LINK[key] for key in ("bellows", "tongue"))
    a, b = bellows["x"]
    lo, hi = bellows["z"]
    w = bellows["half_y"]
    core = box(a, b, -w+.5, w-.5, lo+.5, hi-.5)
    pitch = (b-a)/bellows["ribs"]
    rings = [box(a+i*pitch, a+(i+.5)*pitch, -w, w, lo, hi) for i in range(bellows["ribs"])]
    blade = box(*tongue["x"], -tongue["half_y"], tongue["half_y"], *tongue["z"])
    return {"mid_bellows_tongue__grey_joint": core.fuse(*rings, blade)}


def build_end_frame():
    frame, window = (params.LINK[key] for key in ("end_frame", "pocket"))
    a, b = frame["x"]
    lo, hi = frame["z"]
    w = frame["half_y"]
    hood = frame["hood_x"]
    hood_z, _ = frame["hood_z"]
    outline = [(a, lo), (b, lo), (b, hi), (hood+.8, hi), (hood, hood_z), (a, hood_z-5)]
    casting = prism_xz(outline, -w, w)
    rounded = safe_fillet(casting, casting.edges(), .6)
    if rounded is casting:
        print("FINISH FALLBACK rear end frame: 0.6 mm outer edge fillet")
    opening = box(hood-1, b+1, -window["half_y"], window["half_y"], *window["z"])
    return {"rear_end_frame__black": rounded - opening}


def build_swivel():
    s = params.SWIVEL
    a, b = s["x"]
    z = s["axis_z"]
    pin = cyl_x(s["pin_r"], a-3, b+3, 0, z)
    disc = cyl_x(s["disc_r"], a, b, 0, z) - pin
    return {"mid_swivel_disc__black": disc, "mid_swivel_axle__pin": pin}
