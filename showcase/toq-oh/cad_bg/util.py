"""Survey-space solids with a circular cross-section in the final train."""
from build123d import Ellipse, Plane, Pos

from cad.relief import slab
from cad_bg.params import SIDE_SCALE


def cyl_x_true(r, x0, x1, y, z):
    face = (Pos(y, z) * Ellipse(r, r / SIDE_SCALE)).face()
    return slab(face, Plane.YZ, min(x0, x1), max(x0, x1))


def cyl_z_true(r, z0, z1, x=0.0, y=0.0):
    face = (Pos(x, y) * Ellipse(r / SIDE_SCALE, r)).face()
    return slab(face, Plane.XY, min(z0, z1), max(z0, z1))
