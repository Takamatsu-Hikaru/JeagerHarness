"""Fixed pantograph on the tail pylon (decoration; part of the rear car).

Round 2, shaped after the photos (references/photos/yellow_left_cavity.jpg, yellow_right.jpg, both_top.jpg):
two threaded posts, a saddle with a comb along its lower edge, a collector head that is a flattened
hexagon in side view and a long chamfered bar in plan, and ahead of it a truss block with a cross relief.
Positions come from the three `panto_*` rows of the feature table.
"""
from math import hypot

from cad import params
from cad.util import box, cyl_y, cyl_z, prism_xy, prism_xz, safe_chamfer, safe_fillet

POST_GAP = 5.2            # centre distance of the two posts
SADDLE_Z = 2.3            # height of the saddle between the posts and the head


def _posts(x, r, base, top):
    shapes = []
    for station in (x, x + POST_GAP):
        post = cyl_z(r, base, top, station, 0)
        shapes.append(safe_fillet(post, post.edges(), 0.15))
        shapes += [cyl_z(r + 0.3, base + 0.7 + i * 0.75, base + 1.02 + i * 0.75, station, 0) for i in range(8)]
    return shapes


def _saddle(x0, x1, z0):
    """Trapezoid that widens upward, with a comb of small notches along the lower edge."""
    z1 = z0 + SADDLE_Z
    body = prism_xz([(x0, z0), (x1, z0), (x1 + 1.8, z1), (x0 - 1.8, z1)], -5.0, 5.0)
    for i in range(int((x1 - x0 - 1.0) // 1.4)):
        a = x0 + 0.8 + i * 1.4
        body -= box(a, a + 0.7, -6, 6, z0 - 0.1, z0 + 0.8)
    return body


def _head(plan, z0, z1):
    """Collector head: hexagon in side view, long bar with chamfered ends in plan, three rails on top."""
    xs = [p[0] for p in plan]
    a, b = min(xs), max(xs)
    mid, bevel = (z0 + z1) / 2, 2.3
    profile = [(a, mid), (a + bevel, z0), (b - bevel, z0), (b, mid), (b - bevel, z1), (a + bevel, z1)]
    width = max(abs(p[1]) for p in plan)
    head = prism_xz(profile, -width, width) & prism_xy([tuple(p) for p in plan], z0 - 1, z1 + 1)
    lower = head & box(a - 1, b + 1, -width - 1, width + 1, z0 - 1, mid - 0.2)
    upper = head & box(a - 1, b + 1, -width - 1, width + 1, mid + 0.2, z1 + 1)
    waist = box(a + 0.5, b - 0.5, -width + 0.4, width - 0.4, mid - 0.25, mid + 0.25)   # a groove around the middle
    third = (b - a - 2 * bevel) / 3
    for k in (1, 2):                                       # two grooves leave three contact rails
        x = a + bevel + k * third
        upper -= box(x - 0.3, x + 0.3, -width + 1.2, width - 1.2, z1 - 0.6, z1 + 1)
    return lower.fuse(waist, upper)


def _strap(a, b, c, d, z0, z1, half=0.42):
    """Diagonal strap from corner (a, c) to corner (b, d) of a rectangle, clipped flush with its border."""
    u, v = b - a, d - c
    du, dv = half * hypot(u, v) / abs(v), half * hypot(u, v) / abs(u)
    s = 1 if v > 0 else -1
    return prism_xy([(a, c), (a + du, c), (b, d - s * dv), (b, d), (b - du, d), (a, c + s * dv)], z0, z1)


def _truss(rect, z0, z1):
    a, b, left, right = rect
    block = box(a, b, left, right, z0, z1)
    block = safe_chamfer(block, block.edges(), 0.25)
    rim, high = 0.8, 0.45
    relief = [box(a, b, left, left + rim, z1 - 0.1, z1 + high), box(a, b, right - rim, right, z1 - 0.1, z1 + high),
              box(a, a + rim, left, right, z1 - 0.1, z1 + high), box(b - rim, b, left, right, z1 - 0.1, z1 + high),
              _strap(a, b, left, right, z1 - 0.1, z1 + high), _strap(a, b, right, left, z1 - 0.1, z1 + high)]
    block = block.fuse(*relief)
    middle = (z0 + z1) / 2
    return block - box(a - 1, a + 1.0, -0.8, 0.8, middle - 0.8, middle + 0.8)     # small square hole on the front


def build_pantograph():
    post, truss, bar = (params.feature(name) for name in ("panto_posts", "panto_truss", "panto_bar"))
    x, _, r = post["circle"]
    base = params.roof_top("rear")
    post_top = post["top"]
    posts = _posts(x, r, base, post_top)
    foot = box(x + 1.5, x + POST_GAP - 1.5, -2.6, 2.6, base, base + 4.5)
    screw = cyl_y(1.3, 2.6 * params.SIDE, 3.0 * params.SIDE, x + POST_GAP / 2, base + 1.5)
    saddle = _saddle(x - 2.4, x + POST_GAP + 2.4, post_top)
    head_z0 = post_top + SADDLE_Z
    head = _head(bar["poly"], head_z0, bar["top"])
    a, b, left, right = truss["rect"]
    lattice = _truss(truss["rect"], head_z0 + 0.3, truss["top"])
    shelf = box(a + 1.0, b + 1.5, left + 1.0, right - 1.0, head_z0 - 1.1, head_z0 + 0.4)   # thinner slab under the truss
    assembly = saddle.fuse(*posts, foot, head, lattice, shelf)
    for feature in (post, truss, bar):
        params.applied(feature["id"])
    return {"rear_pantograph__grey_light": assembly, "rear_pantograph_screw__pin": screw}
