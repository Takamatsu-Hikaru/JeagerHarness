"""Build the three guide stations as a single Blender library."""
import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr

import math
import bpy
from mathutils import Vector
from assets.ring.parts import DISPLAY_X, RADIUS

TAU = 2 * math.pi
sc = sr.scene.reset()
shell = sr.mat.paint("ring_teal_casting", (0.065, 0.095, 0.088), wear=0.64)
iron = sr.mat.hull_grey("ring_backplate", value=0.092, wear=0.67)
flange = sr.mat.paint("ring_panel", (0.22, 0.26, 0.235), rough=0.39, wear=0.50)
steel = sr.mat.metal_bright("ring_polished_edge", rough=0.31)
shadow = sr.mat.metal_dark("ring_recess", rough=0.49)
pin = sr.mat.emit("ring_inspection_light", (0.72, 0.80, 0.73), 1.15)


def polar(angle, radius, z=0):
    return Vector((radius * math.cos(angle), radius * math.sin(angle), z))


def local(a, r, tangent, z):
    return polar(a, r, z) + polar(a + math.pi / 2, tangent)


def kit_material(obj, mat):
    for index in range(len(obj.data.materials)):
        obj.data.materials[index] = mat
    return obj


def deck(name, inner, outer, bottom, top, ranges, material):
    """Extrude genuine curved plates with a shallow chamfer around each lip."""
    verts, faces = [], []
    face_mats = []
    chamfer = min(0.10, (outer - inner) * 0.19, (top - bottom) * 0.20)
    profile = [(inner + chamfer, bottom), (outer - chamfer, bottom),
               (outer, bottom + chamfer), (outer, top - chamfer),
               (outer - chamfer, top), (inner + chamfer, top),
               (inner, top - chamfer), (inner, bottom + chamfer)]
    for start, end in ranges:
        steps = max(1, math.ceil((end - start) / 3))
        base = len(verts)
        for j in range(steps + 1):
            angle = math.radians(start + (end - start) * j / steps)
            verts.extend(polar(angle, r, z) for r, z in profile)
        count = len(profile)
        faces.append(tuple(base + j for j in range(count)))
        face_mats.append(0)
        for j in range(steps):
            idx = base + j * count
            for k in range(count):
                k1 = (k + 1) % count
                faces.append((idx + k, idx + count + k, idx + count + k1, idx + k1))
                face_mats.append(1 if k in (1, 7) else 0)
        faces.append(tuple(reversed([base + steps * count + j for j in range(count)])))
        face_mats.append(0)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(material)
    mesh.materials.append(flange)
    mesh.polygons.foreach_set("material_index", face_mats)
    obj = bpy.data.objects.new(name, mesh)
    sc.collection.objects.link(obj)
    return obj


def runs(count, gap=0.5, skip=()):
    step = 360 / count
    return [(i * step + gap / 2, (i + 1) * step - gap / 2) for i in range(count) if i not in skip]


def lattice_rims():
    kit_material(sr.kit.ring_truss(RADIUS, 2.05, 11, segments=48, name="Outer_Warren_web"), flange)
    deck("Outer_interruptible_flange", 39.75, 41.05, 0.56, 1.22, runs(12, 1.2), shell)
    deck("Outer_silver_lip", 40.90, 41.10, -1.04, -0.82, runs(12, 0.95), flange)
    deck("Guide_sill", 27.5, 30.0, -1.70, -0.13, runs(16, 0.7), shell)
    deck("Inside_flange", 27.35, 27.75, -1.72, -1.51, runs(16, 0.65), flange)
    deck("Rear_sill", 28.25, 29.9, 1.1, 1.67, runs(16, 0.45), iron)


def lattice_bridges():
    b = sr.kit._B()
    for i in range(12):
        a = TAU * i / 12 + math.radians(4)
        width = 1.4 if i % 3 == 0 else 0.78
        b.bar(polar(a, 29.3, -0.7), polar(a, 39.3, 0.18), width, 0.52, shell)
        b.bar(polar(a, 29.3, 1.38), polar(a, 39.3, 0.89), width * 0.7, 0.23, flange)
        for side in (-1, 1):
            b.bar(local(a, 29.5, 1.9 * side, -1.12), local(a, 34.2, 0.18 * side, -0.32), 0.26, 0.28, iron)
            b.bar(local(a, 36.4, 0.28 * side, 0.22), local(a, 39.2, 2.0 * side, 0.8), 0.20, 0.19, flange)
        b.bar(polar(a, 29.2, 1.38), polar(a + 0.17, 39.0, -0.45), 0.16, 0.18, flange)
        b.box((1.15, width * 2.1, 0.38), polar(a, 30.1, -1.63), (0, 0, math.degrees(a)), iron)
    b.finish("Bridge_pairs_and_knee_gussets")


def rim_fittings(radius, count, gap=False):
    b = sr.kit._B()
    for i in range(count):
        a = TAU * i / count
        if gap and 74 < math.degrees(a) < 107:
            continue
        rot = (0, 0, math.degrees(a))
        b.box((1.8, 1.03, 0.62), polar(a, radius, -1.35), rot, iron)
        b.box((0.74, 1.20, 0.31), polar(a, radius - 0.45, -1.76), rot, flange)
        for s in (-1, 1):
            b.cyl(0.125, 0.10, local(a, radius + 0.49, s * 0.28, -1.69), m=steel, verts=8)
        if i % 3 == 0:
            b.bar(local(a, radius, -2.5, -1.1), local(a, radius, -1.1, -1.1), 0.11, 0.12, pin)
            b.tube(local(a, radius - 0.44, 0.63, -1.18), local(a, radius - 0.44, 3.0, -1.18), 0.12, steel)
    b.finish("Access_shoes_pins_and_pipe")


def star_rim():
    kit_material(sr.kit.ring_truss(RADIUS, 2.10, 13, segments=48, name="Star_outer_lattice"), flange)
    kit_material(sr.kit.ring_truss(36.6, 1.38, 16, segments=42, name="Star_inner_lattice", loc=(0, 0, 1.5)), iron)
    deck("Star_rim_footplate", 39.0, 40.85, -1.28, -0.91, runs(24, 0.40), shell)
    deck("Star_inner_rail", 35.96, 36.58, 1.70, 1.99, runs(24, 0.74), flange)
    b = sr.kit._B()
    for i in range(36):
        a = TAU * i / 36
        b.bar(polar(a, 36.5, 1.38), polar(a, 39.94, -0.24), 0.33, 0.35, iron)
        if i % 2 == 0:
            b.tube(polar(a, 36.58, 0.99), polar(a + 0.1, 39.75, 0.89), 0.10, flange)
    b.finish("Star_rim_bridges")


def star_web():
    b = sr.kit._B()
    for i in range(3):
        a = TAU * i / 3
        nxt = TAU * (i + 1) / 3
        for z, width in ((-1.7, 1.60), (2.2, 1.14)):
            kit_material(sr.kit.truss_beam(polar(a, 39.5, z), polar(nxt, 39.5, z), width,
                                          seed=i, bays=19, name=f"Triangle_girder_{i}_{z}"), flange)
        # Two struts spread at the spindle shoulder and meet the back of the outer saddle.
        for s in (-1, 1):
            b.bar(local(a, 4.2, s * 2.85, -1.9), local(a, 38.3, s * 0.92, -0.2), 0.73, 1.05, shell)
            b.bar(local(a, 4.4, s * 2.83, -0.72), local(a, 38.8, s * 1.02, 0.70), 0.30, 0.24, flange)
    b.finish("Three_forked_spindle_arms")


def star_hub():
    b = sr.kit._B()
    for r, r2, z, height, mat in (
        (2.8, 4.5, -5.5, 2.0, shadow), (4.5, 5.35, -3.4, 2.3, shell),
        (5.35, 5.5, -1.9, 0.62, steel), (5.25, 5.30, -1.3, 0.55, shadow),
        (5.53, 5.6, -0.64, 0.7, flange), (5.1, 4.3, 0.8, 2.0, iron)):
        b.cyl(r, height, (0, 0, z), m=mat, verts=48, r2=r2)
    for i in range(30):
        a = TAU * i / 30
        b.bar(polar(a, 4.4, -4.05), polar(a, 5.06, -2.43), 0.19, 0.18, flange)
    b.finish("Spindle_shoulder_and_ribs")


def star_saddles():
    b = sr.kit._B()
    for k in range(3):
        a = TAU * k / 3
        rot = (0, 0, math.degrees(a))
        for t in (-2.1, 2.1):
            # Rollers run along the tether axis. Their raised rings catch a narrow grazing highlight.
            b.cyl(2.12, 8.20, local(a, 40.6, t, 0.55), m=iron, verts=24)
            for z in (-3.0, -1.85, 1.40, 3.6):
                b.cyl(2.28, 0.45, local(a, 40.6, t, z), m=flange, verts=24)
            b.cyl(1.75, 0.28, local(a, 40.6, t, -3.63), m=shadow, verts=24)
            b.cyl(1.10, 0.30, local(a, 40.6, t, -3.79), m=shell, verts=20)
        for t in (-4.25, 4.25):
            b.box((7.25, 0.8, 6.30), local(a, 40, t, -0.2), rot, shell, bevel=0.28)
            b.box((3.08, 1.05, 0.56), local(a, 41.1, t, -3.45), rot, flange)
        b.box((1.37, 8.4, 2.8), local(a, 43.37, 0, -0.15), rot, iron)
        b.box((1.25, 8.0, 2.2), local(a, 37.20, 0, 0.7), rot, shell)
    b.finish("Three_double_saddles")


def clamp_sectors():
    step = 360 / 32
    available = [i for i in range(32) if i not in (7, 8)]
    # Solid sills alternate with two exposed cable channels next to each servicing cradle.
    solid = [i for i in available if i not in (1, 2, 11, 12, 27, 28)]
    ranges = [(i * step + .32, (i + 1) * step - .32) for i in solid]
    deck("Segmented_cast_sill", 37.2, 40.84, -1.64, 1.12, ranges, shell)
    deck("Raised_outer_stringer", 40.06, 40.65, -1.73, -1.50, runs(32, 0.48, (7, 8)), flange)
    deck("Recessed_inner_lip", 37.2, 37.59, -1.64, -1.25, runs(32, 0.5, (7, 8)), iron)
    for j, radius in enumerate((37.7, 38.8, 39.65)):
        deck(f"Service_conduit_{j}", radius, radius + 0.26, -0.87, -0.59,
             runs(32, 0.30, (7, 8)), steel if j == 1 else iron)
    b = sr.kit._B()
    for i in available:
        a = math.radians(i * step)
        b.box((3.83, 0.44, 3.00), polar(a, 39.0, -0.17), (0, 0, i * step), iron)
        for s in (0.9, 3.5, 5.4):
            b.cyl(0.105, 0.16, local(a, 39.8, s, -1.77), m=steel, verts=8)
    b.finish("Access_plate_fasteners")


def docking_clamps():
    b = sr.kit._B()
    for index, deg in enumerate((-72, 18, 143, -155)):
        a = math.radians(deg)
        rot = (0, 0, deg)
        width = 6.3 if index == 0 else 4.8
        tip = -8.9 if index == 0 else -7.25
        for side in (-1, 1):
            t = side * width / 2
            b.box((3.8, 0.93, 3.6), local(a, 39.1, t, -0.3), rot, iron, bevel=.24)
            b.bar(local(a, 38.6, t, -1), local(a, 43.3, t, tip), 0.9, 1.28, shell)
            b.bar(local(a, 40.3, t, -0.8), local(a, 45.7, t, tip + 1.2), 1.06, 1.02, iron)
            b.bar(local(a, 43.2, t, tip), local(a, 45.7, t, tip + 1.1), 1.05, 1.22, flange)
        for z, r in ((-2.2, 39.4), (tip * .61, 41.35), (tip, 43.40)):
            b.box((1.55, width + 1.03, 1.12), local(a, r, 0, z), rot, shell, bevel=.15)
        b.bar(local(a, 39.5, 0, -2), local(a, 43.1, 0, tip + 0.4), 0.75, 0.93, iron)
    for deg in (-99, -124, -48, -9, 50, 172):
        a = math.radians(deg)
        for side in (-1, 1):
            t = 2.3 * side
            b.bar(local(a, 39.4, t, -0.2), local(a, 43.8, t, -7.85), 0.73, 0.88, iron)
            b.bar(local(a, 43.8, t, -7.85), local(a, 42.7, t * .84, -8.65), 0.64, 0.62, flange)
            b.tube(local(a, 40.0, t + 0.32, -2.0), local(a, 43.4, t + 0.32, -7.9), 0.20, steel)
    b.finish("Service_cradles_bifurcated_forks")


parts = []
for variant, builders in (
        ("lattice", (lattice_rims, lattice_bridges, lambda: rim_fittings(29.5, 24))),
        ("star", (star_rim, star_web, star_hub, star_saddles, lambda: rim_fittings(39.9, 24))),
        ("clamp", (clamp_sectors, docking_clamps, lambda: rim_fittings(39.25, 32, gap=True)))):
    before = set(sc.objects)
    for builder in builders:
        builder()
    for obj in set(sc.objects) - before:
        obj["ring_variant"] = variant
        obj.location.x += DISPLAY_X[variant]
        parts.append(obj)
sr.asset.save(sr.geo.collection("ring", parts), "ring")
