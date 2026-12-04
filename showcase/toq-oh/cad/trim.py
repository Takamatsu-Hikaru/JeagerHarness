"""Small fittings in other materials that sit in pockets of the bodies."""
from build123d import Plane
from cad import params
from cad.roof import SCREW_X
from cad.util import box, cyl_y


def build_trim(car):
    """The cross-head screw in the window on the right-hand face of each pantograph base."""
    x = SCREW_X[car]
    head = cyl_y(1.25, 5.5, 6.2, x, 44.95)
    head -= box(x - 0.9, x + 0.9, 5.95, 7, 44.8, 45.1)
    head -= box(x - 0.15, x + 0.15, 5.95, 7, 44.05, 45.85)
    if params.SIDE < 0:
        head = head.mirror(Plane.XZ)
    return {f"{car}_base_screw__pin": head}
