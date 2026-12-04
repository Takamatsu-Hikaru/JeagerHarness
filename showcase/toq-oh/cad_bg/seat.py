"""Shoulder receiver on the outside of car D, in the seated Yellow peg frame.

x follows Green X; local y points into the seat; local z points along the
peg from the collar to the head. The origin is the centre of its drilled face.
"""
from functools import lru_cache

from build123d import Compound, Matrix, Pos, Rot
from cad import params as yellow
from cad.shoulder import build_shoulder
from cad.util import box, cyl_y, prism_yz
from cad_bg.params import INTERFACES, SIDE_SCALE


def seat_frame(part, side_scale=None):
    spec = INTERFACES['shoulder']
    scale = SIDE_SCALE if side_scale is None else side_scale
    inverse = Matrix([[1 / scale, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1 / scale, 0]])
    tilted = Rot(-spec['tilt_deg'], 0, 0) * part
    return Pos(*spec['head_face']) * tilted.transform_geometry(inverse)


@lru_cache(None)
def build_peg(side_scale=None):
    """Cut the complete collar, grooved lands, shaft and drilled head from Yellow."""
    spec = yellow.SHOULDER
    front = spec['collar']['x'][0]
    tip = spec['head']['x'][1]
    cy, cz = spec['pivot'][1], spec['axis_z']
    original = build_shoulder()['shoulder_casting__grey_joint']
    coupon = original & box(front, tip+.1, cy-12, cy+12, cz-12, cz+12)
    local = Rot(0, -90, 0) * Pos(-tip, -cy, -cz) * coupon
    return {'arm_peg__grey_joint': seat_frame(local, side_scale)}


def build_clip():
    # A thin formed bridge carries a one-sided lead-in ramp. Its opposite
    # wall is square to the extraction stroke inside the existing blind hole.
    blade = box(-.68, 7.75, -.48, .48, .42, .72)
    pawl = prism_yz([(-1.06,.68),(-.24,-1.15),(.91,-1.15),(.91,.68)], -.66, .66)
    paddle = box(3.0, 5.4, -1.45, -.38, .42, .72)
    hub = cyl_y(.31, -.62, .62, 7.75, .57)
    return {'arm_clip__copper': seat_frame(blade.fuse(pawl, paddle, hub))}


def build_receiver():
    # The two lands support the underside of the head. Their 6.5-wide
    # slot passes the 6 mm shaft; the octagon stops against the rear land.
    lands = [box(a, b, .14, 8.85, -4.85, -4)
             for a, b in [(-5.65, -3.25), (3.25, 5.65)]]
    back = box(-5.65, 5.65, 5.50, 10.6, -4.85, -.5)
    # In the standing robot the weight is along -X. Side cheeks take it on
    # the head flats; the short overhangs react an arm moment on the head.
    for side in (-1, 1):
        edge = sorted((side*5.55, side*6.45))
        lip = sorted((side*4.15, side*6.45))
        lands.extend([box(*edge, .14, 6.4, -4.6, .12),
                      box(*lip, 1.02, 2.22, .12, .92)])
    clamp = box(7.02, 8.48, 7.18, 10.6, -.13, 1.27)
    # The circular torsion shank keeps its cylindrical envelope throughout
    # flexion; its inside end is clamped and the outer end drives the pawl.
    shank = cyl_y(.21, .62, 7.18, 7.75, .57)
    return {'arm_cradle__body': seat_frame(Compound(children=[back.fuse(*lands),clamp])),
            'arm_clip_shank__copper': seat_frame(shank)}


def machine_seat(groups):
    from cad_bg.body import cut_carriers, remove_empty
    # Preserve D1's domed floor and U rim. Open the shallow underframe relief
    # only where the inclined collar and the shaft sweep below that rim.
    collar = box(-9.16, 9.16, -24, 5.68, -19.20, -8.84)
    shaft = box(-3.16, 3.16, -24, 3.17, -9.2, -3.85)
    head = box(-5.66, 5.66, -24, 5.51, -4.05, .09)
    clearance = cyl_y(.43, .58, 7.18, 7.75, .57)
    for tool in (collar, shaft, head, clearance):
        cut_carriers(groups, seat_frame(tool))
        remove_empty(groups)
