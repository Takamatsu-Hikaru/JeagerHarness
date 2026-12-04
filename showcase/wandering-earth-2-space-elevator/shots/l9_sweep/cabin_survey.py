"""Measure the fixed transfer cabin using the registered sweep camera (project Python).

The width survey is the entire window end including the outer cheeks. Optical
centres on 2997 and 2999 are outside the film, so they do not constrain the
mount. The 3006, 3010 and 3017 window centres are independent film measurements.
"""
import json
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares, linprog
from scipy.spatial.transform import Rotation


HERE = Path(__file__).resolve().parent
KEYS = {k['f']: k for k in json.loads((HERE / 'camera_keys.json').read_text())}
# Frame, image x and y of the front, end width and clockwise image angle.
BROADSIDES = np.array([
    (3005, 695, 370, 281, 5), (3007, 607, 342, 190, 7),
    (3009, 580, 325, 148, 9), (3011, 554, 311, 126, 11),
    (3015, 526, 304, 85, 15),
])
OTHER_TRACES = {
    2997: (2080, 990), 2999: (1570, 800), 3001: (995, 514),
    3003: (811, 405), 3019: (503, 295), 3023: (479, 298),
    3029: (462, 310), 3040: (435, 327), 3060: (254, 339),
}
HELD_OUT = {3006: (647, 352), 3010: (556, 326), 3017: (504, 302)}
MOUNT_HEIGHT = 22.0


def basis(frame):
    key = KEYS[frame]
    camera_axes = Rotation.from_euler('xyz', key['rot'], degrees=True).as_matrix().T
    return camera_axes, np.array(key['loc']), 1280 * key['lens'] / 36


def project(frame, point):
    axes, origin, focal = basis(frame)
    x, y, z = axes @ (point - origin)
    return np.array([640 - focal*x/z, 282 + focal*y/z])


def window_span(point, az):
    half = 30 * np.array([np.cos(az), np.sin(az), 0])
    return np.array([project(f, point + half) - project(f, point - half)
                     for f in BROADSIDES[:, 0]])


def survey():
    def projected_centres(xy):
        p = np.r_[xy, MOUNT_HEIGHT]
        return np.array([project(f, p) for f in BROADSIDES[:, 0]])

    # Intersect multiple image ray bundles subject to the visible deck rail
    # height. Without a rail-height constraint the best fit is below the foil.
    xy = least_squares(lambda xy: (projected_centres(xy) -
                       BROADSIDES[:, 1:3]).ravel(), [760, -244]).x
    centre = np.r_[xy, MOUNT_HEIGHT]

    def slope_error(a):
        dx, dy = window_span(centre, a[0]).T
        return np.arctan2(dy, dx) - np.deg2rad(BROADSIDES[:, 4])

    az = least_squares(slope_error, [1.6]).x[0]
    widths = np.linalg.norm(window_span(centre, az), axis=1)
    scale = np.median(BROADSIDES[:, 3] / widths) * 60 / 10.6
    return centre, az, scale


def common_point_exists(trace, tolerance):
    # With positive depth the four edges of each pixel box are linear world
    # half-spaces. Empty intersection rules out all visible world positions.
    lhs, rhs = [], []
    for f, (x, y) in trace.items():
        (u, v, z), c, focal = basis(f)
        for row in (focal*u + (x-640+tolerance)*z,
                    -focal*u - (x-640-tolerance)*z,
                    -focal*v + (y-282+tolerance)*z,
                    focal*v - (y-282-tolerance)*z):
            lhs.append(row)
            rhs.append(row @ c)
        lhs.append(z)
        rhs.append(z @ c - .5)
    return linprog(np.zeros(3), A_ub=lhs, b_ub=rhs,
                   bounds=[(None, None)] * 3).success


if __name__ == '__main__':
    centre, az, scale = survey()
    print('window centre XYZ', centre.round(5), 'width axis azimuth',
          round(np.rad2deg(az), 5), 'scale', round(scale, 6))
    broadside = {int(f): (x, y) for f, x, y, _, _ in BROADSIDES}
    print('frame  measured xy   projected xy   error px   source')
    for f, xy in sorted((OTHER_TRACES | broadside | HELD_OUT).items()):
        prediction = project(f, centre)
        label = 'fit' if f in broadside else 'previous trace'
        if f in HELD_OUT:
            label = 'independent window centre'
        if f in (2997, 2999):
            label = 'offscreen extrapolation'
        print(f, '%4d %4d' % xy, '  %7.1f %7.1f' % tuple(prediction),
              '%8.1f' % np.linalg.norm(prediction-xy), ' ', label)
    subset = {3003: OTHER_TRACES[3003], 3007: broadside[3007],
              3015: broadside[3015]}
    lo, hi = 0, 200
    for _ in range(24):
        mid = (lo + hi) / 2
        if common_point_exists(subset, mid):
            hi = mid
        else:
            lo = mid
    print('Any fixed point, frames 3003/3007/3015: minimum worst single-axis'
          ' error %.2f px.' % hi)
