"""Five independent, editable build123d specimens. All lengths are in mm."""

from build123d import (
    Axis,
    Box,
    Ellipse,
    Face,
    Plane,
    Polygon,
    Pos,
    RectangleRounded,
    Sphere,
    Vertex,
    extrude,
    loft,
    revolve,
    scale,
    thicken,
)


def flowing_panel(thickness=1.8):
    """Fit a crowned surface with a waist and a raised trailing edge."""
    # X, half-width, centre height, crown drop at the two edges.
    stations = [
        (0, 13, 6, 4), (14, 23, 12, 8), (30, 26, 17, 11),
        (48, 21, 18, 10), (65, 15, 17, 7), (84, 16, 20, 5),
        (100, 21, 27, 4),
    ]
    lateral = (-1, -0.75, -0.5, -0.25, 0, 0.25, 0.5, 0.75, 1)
    points = [
        [(x, width * t, height - drop * t**2) for t in lateral]
        for x, width, height, drop in stations
    ]
    surface = Face.make_surface_from_array_of_points(points, tol=0.02, min_deg=3)
    return thicken(surface, amount=thickness, normal_override=(0, 0, -1))


def turned_column(bore_diameter=14.0):
    """Revolve the bore, seat, shoulder and cap from one axial profile."""
    bore = bore_diameter / 2
    profile = Polygon(
        (bore, 0), (21, 0), (23, 2), (23, 9), (21, 11),
        (16, 11), (14, 14), (14, 43), (13, 44), (13, 47),
        (16, 47), (17, 48), (17, 54), (15, 56), (bore, 56),
        align=None,
    )
    return revolve(Plane.XZ * profile, axis=Axis.Z)


def flowing_cone():
    """Loft a shifting, narrowing elliptical profile to the nose."""
    # Height, centre offset in X, and X/Y semi-axes.
    stations = [(0, 0, 23, 18), (13, 0, 24, 19), (32, 2, 19, 15),
                (52, 5, 12, 10), (67, 8, 5, 4), (73, 9, 2.1, 1.7)]
    sections = [Pos(x, 0, z) * Ellipse(rx, ry) for z, x, rx, ry in stations]
    return loft([*sections, Vertex(9.5, 0, 75)])


def stamped_plate(depth=0.75):
    """Recess a font-independent AX mark into the plate."""
    plate = extrude(RectangleRounded(78, 48, 5), amount=5)
    letter_a = Polygon(
        (-23, -10), (-17, -10), (-15, -5), (-7, -5), (-5, -10), (1, -10),
        (-8, 12), (-14, 12), align=None,
    ) - Polygon((-13.4, -1), (-8.6, -1), (-11, 5.5), align=None)
    letter_x = Polygon(
        (5, -10), (11, -10), (16, -3), (21, -10), (27, -10),
        (19, 1), (27, 12), (21, 12), (16, 5), (11, 12), (5, 12), (13, 1),
        align=None,
    )
    for mark in (letter_a, letter_x):
        tool = extrude(
            Pos(0, 0, 5) * mark, amount=-depth, dir=(0, 0, 1), taper=28
        )
        plate = plate - tool
    return plate


def lap_joint_geometry():
    """Return the two sheets and three tack-weld deposits before fusion."""
    lower = Pos(-14, 0, 0) * extrude(RectangleRounded(62, 56, 3), amount=3)
    upper = Pos(15, 0, 3) * extrude(RectangleRounded(54, 51, 3), amount=3)
    beads = [
        Pos(-12.6, y, 4.15) * scale(Sphere(3), by=(1.3, span, 0.76))
        for y, span in [(-15, 1.05), (0, 1.25), (15, 1.10)]
    ]
    return lower, upper, beads


def welded_plate():
    """Fuse deposits across the seam where the upper sheet meets the lower."""
    lower, upper, beads = lap_joint_geometry()
    return lower.fuse(upper, *beads)


def build():
    specimens = [
        ("flowing_panel", "Streamlined panel", flowing_panel(), (-92, 0, 0)),
        ("turned_column", "Turned column", turned_column(), (42, 0, 0)),
        ("flowing_cone", "Streamlined cone", flowing_cone(), (102, 0, 0)),
        ("stamped_plate", "Recessed stamp", stamped_plate(), (-48, -76, 0)),
        ("welded_plate", "Tack-welded lap joint", welded_plate(), (56, -76, 0)),
    ]
    return {
        "definitions": [
            {"id": part_id, "name": name, "shape": shape}
            for part_id, name, shape, _ in specimens
        ],
        "instances": [
            {
                "id": part_id, "definition_id": part_id, "parent_id": None,
                "pose": {"position": list(position), "rotation": [0, 0, 0]},
            }
            for part_id, _, _, position in specimens
        ],
        "relations": [],
        "drivers": {},
        "states": {},
    }
