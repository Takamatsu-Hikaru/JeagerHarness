"""x04_clamp -- frames 294..341.  Close exterior, daylight with steam.

A white-grey articulated hydraulic clamp arm enters high from the right and drops onto the car's
latch pin between f297 and f312 (small overshoot, settle by f322); the jaws close during the drop.
Steam rolls out of the joint and across the lower-right frame.  Left third: dark car hull in
shadow, vertical red/black cables, rough foreground plate.  Upper right: bright hazy sky.

Rebuild:
    bash tools/bl.sh shots/x04_clamp/build.py
"""
import math
import os
import sys

sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
import bmesh
from mathutils import Matrix, Vector

import sr

SHOT = "x04_clamp"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
F0, F1 = 294, 341

# ---------------------------------------------------------------------------------------------
# CONSTANTS (all tunable numbers live here)

LENS = 40.0
SENSOR = 36.0
CAM_LOC = (0.0, 0.0, 0.0)
CAM_LOOK = (0.0, 1.0, 0.0)
CAM_ROLL = 0.0
FOCUS = 4.6
FSTOP = 2.8

# materials / colours
ARM_VALUE = 0.52                    # linear base of the grey-green arm paint
ARM_PANEL = 0.55
ARM_WEAR = 0.90
ARM_TINT = (0.94, 1.05, 0.92)       # multiply -> grey-green cast
HULL_VALUE = 0.024
CAR_VALUE = 0.028
PLATE_RGB = (0.034, 0.028, 0.019)
RED_CABLE = (0.55, 0.085, 0.035)
BRASS = (0.68, 0.47, 0.16)

# sun: upper right, ~55 deg elevation, slightly behind camera
SUN_ROT = (5.7, 48.9, 0.0)
SUN_STRENGTH = 7.0
SUN_RGB = (1.0, 0.975, 0.94)
SKY_HAZE = 0.92
SKY_STRENGTH = 5.0
SKY_AMBIENT = 0.34
FILL_POWER = 480.0
BOUNCE_POWER = 170.0

# compositor
EXPOSURE = -0.78
GLOW = 0.68
VIGNETTE = 0.34
GRAIN = 0.028
SATURATION = 1.0

# Projected centres of downstream clouds. The middle distance stays partly open so that
# the blue service ledge can show through gaps between the rolling masses.
# name, screen (u,v,depth), XYZ extents in metres, density, scatter fill, lobe radius, seed
BANKS = [
    ("vent_crown", (.81,.48,7.5), (3.35,2.55,2.15), 1.24,1.94,.49,11),
    ("right_crown",(1.01,.46,8.0), (2.90,2.70,2.6), 1.55,1.83,.59,8),
    ("right_fold", (.98,.83,6.3), (2.15,2.24,1.75), 1.72,.26,.43,29),
    ("lower_fold", (.77,1.05,6.2), (3.20,2.30,1.65), 1.48,.14,.48,2),
    ("ledge_curl", (.91,.74,5.9), (1.44,1.12,1.35), 1.65,.59,.27,31),
    ("lower_wake", (.61,.91,7.5), (2.60,1.75,1.5), .58,.27,.49,15),
    ("gap_column", (.48,.16,6.63),(1.69,1.65,3.35), 2.35,.45,.34,4),
    ("sky_wash",   (.78,.10,10.2),(5.8,3.9,3.5),    .68,1.12,1.20,21),
]
STEAM_TINT = (.82, .91, .78)
BANK_DRIFT = (.46, -.05, .17)
# Fixed car-side outlet and the downstream end of the blast, behind the moving wrist.
JOINT_FLOW = ((.513,.554,4.57), (1.105,.610,5.55), 2.05, 1.77, 3.85, 4.5, 2.85)
# A smaller branch spills back up the car edge, in front of the rear wall.
RETURN_FLOW = ((.51,.56,4.82), (.338,-.17,5.38), 1.37, 1.30, 1.90, 1.18, .48)

# ---------------------------------------------------------------------------------------------
# local helpers

def sp(u, v, d):
    return Vector(((u - 0.5) * 0.9 * d, d, (0.5 - v) * 0.39656 * d))


def screen_bar(name, p0, p1, hz, hy, mat, bevel=0.012, y_off=0.0, z_off=0.0):
    """Box girder whose local X runs p0->p1 projected on XZ, hz tall, hy deep."""
    p0, p1 = Vector(p0), Vector(p1)
    dx, dz = p1.x - p0.x, p1.z - p0.z
    L = math.hypot(dx, dz)
    ang = -math.atan2(dz, dx)
    c = (p0 + p1) / 2.0 + Vector((0.0, y_off, z_off))
    return sr.geo.box(name, (L, hy, hz), loc=c, rot=(0.0, math.degrees(ang), 0.0),
                      bevel=bevel, mat=mat)


def plate_xz(name, pts, y, depth, mat, bevel=0.0):
    """Extruded polygon in the XZ plane (pts = [(x, z), ...], given CCW in XZ view)."""
    bm = bmesh.new()
    front = [bm.verts.new((x, y - depth / 2.0, z)) for x, z in pts]
    back = [bm.verts.new((x, y + depth / 2.0, z)) for x, z in pts]
    bm.faces.new(front)
    bm.faces.new(list(reversed(back)))
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((front[i], front[j], back[j], back[i]))
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=float(bevel), offset_type='OFFSET',
                        segments=2, profile=0.5, affect='EDGES', clamp_overlap=True)
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(35.0))
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    sr.util.set_material(ob, mat)
    return ob


def curve_tube(name, pts, radius, mat, cyclic=False, res=10, radii=None, smooth=False):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.fill_mode = 'FULL'
    cu.bevel_depth = radius
    cu.bevel_resolution = 2
    cu.resolution_u = res
    if smooth:
        sp_ = cu.splines.new('BEZIER')
        sp_.bezier_points.add(len(pts) - 1)
        for i, p in enumerate(pts):
            bp = sp_.bezier_points[i]
            bp.co = (p[0], p[1], p[2])
            bp.handle_left_type = bp.handle_right_type = 'AUTO'
            if radii:
                bp.radius = radii[i]
    else:
        sp_ = cu.splines.new('POLY')
        sp_.points.add(len(pts) - 1)
        for i, p in enumerate(pts):
            sp_.points[i].co = (p[0], p[1], p[2], 1.0)
            if radii:
                sp_.points[i].radius = radii[i]
    sp_.use_cyclic_u = cyclic
    ob = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(ob)
    if mat:
        cu.materials.append(mat)
    return ob


def bezier_pts(p0, p1, p2, n=11):
    p0, p1, p2 = Vector(p0), Vector(p1), Vector(p2)
    return [(1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t * t * p2
            for t in (i / (n - 1) for i in range(n))]


def make_metal(name, rgb, rough=0.3, metallic=1.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = (*rgb, 1.0)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(b.outputs[0], out.inputs["Surface"])
    return m


def make_matte(name, rgb, rough=0.55, spec=0.3):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = (*rgb, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Specular IOR Level"].default_value = spec
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(b.outputs[0], out.inputs["Surface"])
    return m


def all_keyed(obj, interp='BEZIER'):
    for fc in sr.util.fcurves_of(obj):
        for kp in fc.keyframe_points:
            kp.interpolation = interp
            kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
        fc.update()


def key_loc(obj, keys):
    for f, loc in keys:
        obj.location = loc
        obj.keyframe_insert("location", frame=f)
    all_keyed(obj)


def key_rot_y(obj, keys):
    for f, deg in keys:
        obj.rotation_euler[1] = math.radians(deg)
        obj.keyframe_insert("rotation_euler", index=1, frame=f)
    all_keyed(obj)


def dim_sky_ambient(sc, ambient_scale):
    """Keep the Nishita sky bright for camera rays but scale its diffuse lighting contribution.
    EEVEE: Light Path > Is Camera Ray drives the background strength between base*scale and base."""
    w = sc.world
    if w is None or not w.use_nodes:
        return
    nt = w.node_tree
    bg = next((n for n in nt.nodes if n.type == 'BACKGROUND'), None)
    if bg is None:
        return
    base = float(bg.inputs["Strength"].default_value)
    lp = nt.nodes.new("ShaderNodeLightPath")
    lp.location = (-650, -250)
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = 'MULTIPLY'
    inv.inputs[1].default_value = 1.0 - float(ambient_scale)
    inv.location = (-450, -250)
    nt.links.new(lp.outputs["Is Camera Ray"], inv.inputs[0])
    add = nt.nodes.new("ShaderNodeMath")
    add.operation = 'ADD'
    add.inputs[1].default_value = float(ambient_scale)
    add.location = (-250, -250)
    nt.links.new(inv.outputs[0], add.inputs[0])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = 'MULTIPLY'
    mul.inputs[1].default_value = base
    mul.location = (-50, -250)
    nt.links.new(add.outputs[0], mul.inputs[0])
    nt.links.new(mul.outputs[0], bg.inputs["Strength"])


def teal_grade(sc):
    """Film cast on top of sr.comp.setup: shadows/mids pushed green-teal like the reference."""
    nt = sc.node_tree
    comp = next((n for n in nt.nodes if n.type == 'COMPOSITE'), None)
    if comp is None:
        return
    link = comp.inputs['Image'].links[0]
    if link is None:
        return
    cb = nt.nodes.new('CompositorNodeColorBalance')
    cb.correction_method = 'LIFT_GAMMA_GAIN'
    cb.label = "teal_cast"
    cb.inputs["Fac"].default_value = 1.0
    cb.inputs["Color Lift"].default_value = (0.94, 1.06, 1.035, 1.0)
    cb.inputs["Color Gamma"].default_value = (0.90, 0.98, 0.96, 1.0)
    cb.inputs["Color Gain"].default_value = (1.04, 1.05, 1.02, 1.0)
    nt.links.new(link.from_socket, cb.inputs["Image"])
    nt.links.new(cb.outputs[0], comp.inputs["Image"])


# --- steam --------------------------------------------------------------------------------
def build_steam():
    for name, uv_depth, size, density, fill, lobe, seed in BANKS:
        sr.fx.smoke_volume(name, sp(*uv_depth), size, density, rgb=STEAM_TINT,
                           kind="billow", ms=fill, drift=BANK_DRIFT, lobe=lobe, seed=seed)

    for name, flow, seed in (("joint_exhaust", JOINT_FLOW, 5), ("rising_eddy", RETURN_FLOW, 23)):
        inlet, outlet, width, height, density, speed, fill = flow
        start, end = sp(*inlet), sp(*outlet)
        axis = end - start
        jet = sr.fx.smoke_volume(name, (start + end) / 2, (axis.length, width, height),
                                 density, rgb=STEAM_TINT, drift=(speed, 0, 0),
                                 ms=fill, kind="jet", noise_scale=1.55, seed=seed)
        jet.rotation_euler = axis.to_track_quat("X", "Z").to_euler()

# materials
def tint_mult(name, tint):
    """Multiply a library material's Base Color by `tint` (the library has no colour override)."""
    m = bpy.data.materials.get(name)
    if m is None or not m.use_nodes:
        return m
    nt = m.node_tree
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if bsdf is None:
        return m
    sock = bsdf.inputs["Base Color"]
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = 'RGBA'
    mix.blend_type = 'MULTIPLY'
    mix.inputs[0].default_value = 1.0
    mix.inputs[7].default_value = (*tint, 1.0)
    if sock.is_linked:
        nt.links.new(sock.links[0].from_socket, mix.inputs[6])
    else:
        mix.inputs[6].default_value = (*sock.default_value, 1.0)
    nt.links.new(mix.outputs[2], sock)
    return m


def build_materials():
    arm = sr.mat.hull_grey("arm_paint_r3", ARM_VALUE, ARM_WEAR)
    tint_mult(arm.name, ARM_TINT)
    return {
        "arm": arm,
        "arm_dark": sr.mat.hull_grey("arm_shadow_r3", 0.20, 0.55),
        "hull": sr.mat.hull_grey("hull_dark", HULL_VALUE, 0.55),
        "hull2": sr.mat.hull_grey("hull_darker", 0.012, 0.5),
        "hull_mid": sr.mat.hull_grey("hull_mid", 0.040, 0.55),
        "car": sr.mat.hull_grey("car_dark", CAR_VALUE, 0.6),
        "car_shadow": sr.mat.hull_grey("car_shadow", 0.012, 0.5),
        "plate": sr.mat.paint("fore_plate", PLATE_RGB, rough=0.72, wear=0.75),
        "plate_top": sr.mat.paint("fore_plate_top", (0.13, 0.105, 0.072), rough=0.66, wear=0.75),
        "metal": sr.mat.metal_dark("metal_dark", 0.42),
        "metal_soft": sr.mat.metal_dark("metal_soft", 0.55),
        "joint": make_metal("joint_dark_r3", (0.030, 0.038, 0.031), 0.34, metallic=0.75),
        "joint_ring": make_metal("joint_steel_r3", (0.46, 0.50, 0.46), 0.26),
        "chrome": make_metal("chrome", (0.82, 0.84, 0.85), 0.10),
        "boom": make_metal("boom_black_r3", (0.014, 0.017, 0.016), 0.13),
        "steel": make_metal("steel_dull", (0.34, 0.36, 0.37), 0.40),
        "brass": make_metal("brass_gold", BRASS, 0.19),
        "brass_dark": make_metal("brass_dark", (0.30, 0.20, 0.06), 0.42),
        "rubber": make_matte("rubber", (0.006, 0.008, 0.007), 0.55, 0.2),
        "cable_red": make_matte("cable_red", RED_CABLE, 0.55, 0.3),
        "glass": sr.mat.glass_dark("glass_dark"),
        "cyan": sr.mat.emit("cyan_led", (0.30, 0.75, 0.85), 1.6),
        "pale_blue": sr.mat.paint("bg_platform", (0.55, 0.63, 0.66), rough=0.65, wear=0.15),
        "pole": sr.mat.paint("bg_pole", (0.70, 0.76, 0.77), rough=0.5, wear=0.1),
    }


# ---------------------------------------------------------------------------------------------
# hull, car and background


def build_hull(M):
    objs = []
    hull, dark, mid = M["hull"], M["hull2"], M["hull_mid"]

    # back wall of the car (ends left of the bright sky gap)
    hull_back = sr.geo.box("hull_back", (2.85, 0.35, 3.0), loc=(-2.10, 6.35, -0.10),
                           rot=(0, -6, 0), bevel=0.02, mat=hull)
    objs.append(hull_back)
    objs.append(sr.geo.box("back_edge", (0.16, 0.42, 1.55), loc=(-0.70, 6.18, 0.72),
                           rot=(0, -6, 0), bevel=0.015, mat=dark))
    objs.append(sr.geo.box("back_edge_lit", (0.045, 0.44, 1.50), loc=(-0.60, 6.16, 0.72),
                           rot=(0, -6, 0), bevel=0.008, mat=M["steel"]))
    # upper-left shelf and its machinery
    objs.append(sr.geo.box("shelf_top", (1.15, 0.50, 0.20), loc=(-2.05, 5.95, 0.76),
                           rot=(0, -4, 0), bevel=0.015, mat=dark))
    objs.append(sr.geo.box("shelf_face", (1.15, 0.10, 0.26), loc=(-2.05, 5.72, 0.61),
                           rot=(0, -4, 0), bevel=0.01, mat=mid))
    pipe = sr.geo.cyl("vent_pipe", 0.040, 0.74, loc=(-1.93, 5.80, 0.87),
                      rot=(0, 90, 0), verts=24, bevel=0.006, mat=M["metal"])
    objs.append(pipe)
    for i, x in enumerate((-2.11, -1.97)):
        objs.append(sr.geo.cyl(f"vent_glow{i}", 0.046, 0.016, loc=(x, 5.80, 0.87),
                               rot=(0, 90, 0), verts=24, mat=M["cyan"]))
        objs.append(sr.geo.cyl(f"vent_band{i}", 0.052, 0.030, loc=(x + 0.03, 5.80, 0.87),
                               rot=(0, 90, 0), verts=24, mat=dark))
    objs.append(sr.geo.box("vent_mount", (0.55, 0.24, 0.18), loc=(-1.85, 6.05, 0.80),
                           rot=(0, -3, 0), bevel=0.012, mat=dark))
    objs.append(sr.geo.cyl("mast_thin", 0.018, 1.55, loc=(-2.50, 5.72, 1.25),
                           verts=10, mat=M["steel"]))
    objs.append(sr.geo.cyl("mast_thin2", 0.011, 1.15, loc=(-2.60, 5.68, 1.42),
                           verts=8, mat=M["steel"]))

    # wide mid ledge with grooves and a bright top rail
    objs.append(sr.geo.box("ledge", (1.85, 0.92, 0.26), loc=(-1.76, 5.86, 0.46),
                           rot=(0, -7, 0), bevel=0.02, mat=hull))
    for i in range(3):
        objs.append(sr.geo.box(f"ledge_groove{i}", (1.65, 0.04, 0.030),
                               loc=(-1.76, 5.40, 0.50 - 0.062 * i), rot=(0, -7, 0),
                               bevel=0.006, mat=dark))
    objs.append(sr.geo.box("ledge_rail", (1.66, 0.10, 0.042), loc=(-1.76, 5.40, 0.60),
                           rot=(0, -7, 0), bevel=0.008, mat=M["steel"]))
    objs.append(sr.geo.box("ledge_lip", (0.08, 0.55, 0.62), loc=(-0.92, 5.62, 0.32),
                           rot=(0, -10, 0), bevel=0.012, mat=dark))

    # foreground rough plate (bottom-left), tilted, with seams and a metal top rail
    objs.append(sr.geo.box("fore_plate", (1.38, 0.36, 1.06), loc=(-1.86, 5.22, -0.46),
                           rot=(5, -13, 2), bevel=0.02, mat=M["plate"]))
    for i in range(3):
        objs.append(sr.geo.box(f"fore_seam{i}", (1.30, 0.02, 0.020),
                               loc=(-1.86 - 0.10 * i, 5.02, 0.02 - 0.22 * i),
                               rot=(5, -13, 2), bevel=0.004, mat=dark))
    objs.append(sr.geo.box("fore_plate_edge", (1.39, 0.30, 0.05), loc=(-1.85, 5.18, 0.085),
                           rot=(5, -13, 2), bevel=0.008, mat=M["steel"]))
    objs.append(sr.geo.box("fore_plate_side", (1.24, 0.26, 0.55), loc=(-1.98, 5.28, -0.82),
                           rot=(4, -10, 2), bevel=0.02, mat=dark))
    objs.append(sr.geo.box("fore_plate_top", (1.30, 0.30, 0.045), loc=(-1.84, 5.19, 0.10),
                           rot=(5, -13, 2), bevel=0.008, mat=M["plate_top"]))
    for i, (u, v, w, h) in enumerate(((0.025, 0.58, 0.085, 0.15), (0.025, 0.78, 0.085, 0.13),
                                      (0.055, 0.92, 0.095, 0.10))):
        c = sp(u, v, 5.55)
        objs.append(sr.geo.box(f"hull_panel{i}", (w * 1.85, 0.12, h * 1.6), loc=c,
                               rot=(0, 4, 0), bevel=0.008, mat=dark))
        objs.append(sr.geo.box(f"hull_frame{i}", (w * 2.0, 0.05, h * 1.75),
                               loc=c + Vector((0, -0.085, 0)), rot=(0, 4, 0),
                               bevel=0.005, mat=M["metal"]))

    # heavy dark vertical frame just left of the cables (in front of the plate)
    objs.append(sr.geo.box("front_frame", (0.075, 0.26, 2.35), loc=(-1.375, 5.15, 0.02),
                           rot=(0, 2, 0), bevel=0.012, mat=dark))
    objs.append(sr.geo.box("front_frame_edge", (0.022, 0.27, 2.30), loc=(-1.328, 5.14, 0.02),
                           rot=(0, 2, 0), bevel=0.005, mat=M["steel"]))
    objs.append(sr.geo.box("front_frame2", (0.050, 0.22, 2.20), loc=(-1.245, 5.12, 0.05),
                           rot=(0, 2, 0), bevel=0.010, mat=dark))

    # glossy vertical strip between cables and car
    objs.append(sr.geo.box("hull_gloss", (0.30, 0.08, 2.05), loc=(-0.92, 5.60, -0.10),
                           rot=(0, 5, 0), bevel=0.01, mat=M["glass"]))
    objs.append(sr.geo.box("hull_gloss_edge", (0.030, 0.09, 2.02), loc=(-0.77, 5.59, -0.10),
                           rot=(0, 5, 0), bevel=0.005, mat=M["steel"]))
    objs.append(sr.geo.cyl("hull_pipe_v", 0.022, 2.00, loc=(-0.99, 5.50, 0.00),
                           verts=10, mat=M["steel"]))

    return objs


def build_cables(M):
    objs = []
    specs = [("cable_black_a", 0.228, 0.019, "rubber", 0.9),
             ("cable_black_b", 0.258, 0.015, "rubber", 1.1),
             ("cable_black_c", 0.205, 0.025, "rubber", 0.7),
             ("cable_red", 0.245, 0.014, "cable_red", 1.4),
             ("cable_steel", 0.236, 0.0055, "steel", 1.6)]
    for name, u, rad, mat, wav in specs:
        d = 5.15
        x = (u - 0.5) * 0.9 * d
        pts = []
        n = 24
        for i in range(n + 1):
            t = i / n
            z = 1.15 - 2.35 * t
            xx = x + math.sin(t * 7.0 + wav) * 0.012 * wav
            yy = d + math.sin(t * 4.0 + wav * 2) * 0.02
            pts.append((xx, yy, z))
        objs.append(curve_tube(name, pts, rad, M[mat], res=6, smooth=True))
    return objs


def build_background(M):
    objs = []
    # distant pale-blue platform (lower right), almost lost in steam
    objs.append(sr.geo.box("bg_platform", (9.0, 0.6, 0.38), loc=(7.0, 25.0, -2.55),
                           bevel=0.02, mat=M["pale_blue"]))
    objs.append(sr.geo.box("bg_platform_edge", (9.0, 0.7, 0.06), loc=(7.0, 24.9, -2.33),
                           bevel=0.006, mat=M["pole"]))
    objs.append(sr.geo.box("bg_platform2", (6.0, 0.5, 0.26), loc=(9.0, 40.0, -2.1),
                           bevel=0.015, mat=M["pale_blue"]))
    # faint rail at the right edge
    objs.append(sr.geo.box("bg_rail", (2.4, 0.20, 0.08), loc=(5.4, 18.0, -0.82),
                           bevel=0.008, mat=M["pale_blue"]))
    # dark silhouette bottom right
    objs.append(sr.geo.box("bg_dark", (2.0, 0.5, 0.35), loc=(4.6, 13.0, -2.55),
                           bevel=0.02, mat=M["hull2"]))
    # two bright thin poles behind the hull edge
    for i, (u, rad, d, h) in enumerate(((0.472, 0.026, 13.0, 2.6), (0.512, 0.038, 12.0, 2.9))):
        x = (u - 0.5) * 0.9 * d
        objs.append(sr.geo.cyl(f"bg_pole{i}", rad, h, loc=(x, d, 0.35),
                               verts=10, mat=M["pole"]))
    return objs


# ---------------------------------------------------------------------------------------------
# the clamp arm

# scene assembly

def main():
    sc = sr.scene.reset(SHOT)
    M = build_materials()

    build_hull(M)
    from receiver_mount import build_mount
    from gripper_motion import assemble
    build_mount(M)
    assemble()
    build_cables(M)
    build_background(M)

    # lights
    sr.light.sun("sun", SUN_ROT, SUN_STRENGTH, SUN_RGB, angle_deg=2.0)
    sr.sky.daylight(SUN_ROT, haze=SKY_HAZE, strength=SKY_STRENGTH)
    # the visible sky stays bright (camera rays); its contribution to scene lighting is dialled
    # down so the shadowed hull keeps the reference's deep dark tones
    dim_sky_ambient(sc, SKY_AMBIENT)
    sr.light.area("fill_right", (5.0, 1.5, 3.5), (0.3, 4.5, 0.1), 8.0, FILL_POWER,
                  rgb=(0.86, 0.92, 1.0))
    sr.light.area("fill_front", (0.0, -0.5, 1.2), (0.0, 4.0, 0.1), 10.0, 60.0,
                  rgb=(0.90, 0.95, 1.0))
    sr.light.area("bounce_steam", (2.6, 6.5, -2.4), (0.2, 4.8, -0.2), 6.0, BOUNCE_POWER,
                  rgb=(1.0, 0.96, 0.9))

    # steam (after lights: sr.fx derives its multiple-scattering fill from sun + sky)
    build_steam()

    # camera
    cam = sr.cam.make("cam", lens=LENS, sensor=SENSOR)
    sr.cam.set_keys(cam, [{"f": F0, "loc": CAM_LOC, "look": CAM_LOOK,
                           "roll": CAM_ROLL, "focus": FOCUS, "fstop": FSTOP}])
    cam.data.dof.use_dof = True

    sr.comp.setup(sc, glow=GLOW, grade="day_haze", vignette=VIGNETTE, grain=GRAIN,
                  exposure=EXPOSURE, saturation=SATURATION)
    teal_grade(sc)

    sc.frame_set(F0)
    sr.scene.save(os.path.join(HERE, "scene.blend"))


main()
