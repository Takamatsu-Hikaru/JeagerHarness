"""n01_seat_lock -- interior macro insert, frames 204-254 (round 2).

Two black seat-lock housings, each a long tilted slab (roll -25 deg on screen) with a
glowing white triangle badge on a raised tab, a pale warning sticker, a long arm plate
carrying a round button and a near-square deep-red LED that switches on at frame 237,
plus a thin defocused pale strap edge at the left, a blurred red lamp at the left edge
and a cluttered dark background with warm accents.  Layout is anchored to measured
reference pixels: part positions in the cfgs below are reference pixels at frame 254,
relative to each unit's badge centroid, converted to metres with that unit's depth.

Run:  bash tools/bl.sh shots/n01_seat_lock/build.py
"""
import math
import os
import sys

sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
from mathutils import Vector

import sr

SHOT = "n01_seat_lock"
ROOT = r"D:\Craft\projects\shot-replica"
SAVE = os.path.join(ROOT, "shots", SHOT, "scene.blend")

# ------------------------------------------------------------------ tunables
CAM_LOC = (0.0, -1.35, 0.03)
LENS = 85.0
SENSOR = 36.0
FSTOP = 3.5
ROLL = -25.0                    # housing roll about the view axis (screen deg)
YAW = 0.0                       # no turn: the measured layout was solved at zero yaw

D_R = 1.32                      # right (near, sharp) housing plane depth, m
D_L = 1.30                      # left housing plane depth
BADGE_R_PX = (0.657 * 1280.0, 0.134 * 564.0)     # measured f254 right badge centroid
BADGE_L_PX = (0.419 * 1280.0, 0.127 * 564.0)     # measured f254 left badge centroid

LED_ON = 237
LED_EMIT_ON = 0.80
LED_EMIT_OFF = 0.02
LED_FAR_ON = 0.45
BADGE_R_EMIT = 8.0
BADGE_L_MAX = 1.45

# right badge screen path measured from the reference (sx, sy as frame fractions)
REF_EMBLEM = [
    (204, 1.000, 0.100), (205, 0.971, 0.100), (206, 0.967, 0.100), (207, 0.930, 0.110),
    (208, 0.870, 0.147), (209, 0.828, 0.171), (210, 0.819, 0.162), (211, 0.808, 0.161),
    (212, 0.787, 0.171), (213, 0.771, 0.178), (214, 0.763, 0.174), (215, 0.759, 0.172),
    (216, 0.755, 0.168), (217, 0.749, 0.161), (218, 0.742, 0.156), (219, 0.737, 0.145),
    (220, 0.733, 0.144), (221, 0.730, 0.143), (222, 0.722, 0.141), (223, 0.715, 0.140),
    (224, 0.710, 0.138), (225, 0.705, 0.136), (226, 0.705, 0.136), (227, 0.700, 0.135),
    (228, 0.695, 0.135), (229, 0.690, 0.134), (230, 0.687, 0.134), (231, 0.685, 0.133),
    (232, 0.682, 0.133), (233, 0.679, 0.133), (234, 0.677, 0.133), (235, 0.676, 0.133),
    (236, 0.675, 0.133), (237, 0.673, 0.129), (238, 0.669, 0.134), (239, 0.667, 0.134),
    (240, 0.666, 0.134), (241, 0.665, 0.135), (242, 0.664, 0.135), (243, 0.663, 0.135),
    (244, 0.661, 0.135), (245, 0.661, 0.135), (246, 0.660, 0.135), (247, 0.660, 0.136),
    (248, 0.659, 0.136), (249, 0.658, 0.137), (250, 0.657, 0.137), (251, 0.657, 0.137),
    (252, 0.657, 0.137), (253, 0.657, 0.137), (254, 0.657, 0.134),
]
SY_SHIFT = 0.0
SX_SHIFT = 0.0

FOCUS_KEYS = {204: 0.45, 206: 0.62, 208: 0.85, 210: 1.05, 214: 1.20, 218: 1.24,
              224: 1.28, 232: 1.305, 240: 1.312, 246: 1.317, 254: 1.32}


# ------------------------------------------------------------------ helpers
def _parent(obj, empty):
    obj.parent = empty
    return obj


def _new_empty(name, loc, rot_y=0.0):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.02
    bpy.context.scene.collection.objects.link(e)
    e.location = loc
    e.rotation_mode = 'ZYX'         # roll applied after the yaw
    e.rotation_euler = (0.0, math.radians(rot_y), math.radians(YAW))
    return e


def _box(name, size_m, loc, mat, bevel=0.001, rot=(0, 0, 0), parent=None):
    o = sr.geo.box(name, size_m, loc=loc, rot=rot, bevel=bevel, mat=mat)
    return _parent(o, parent) if parent else o


def _cyl(name, radius, depth, loc, mat, rot=(90, 0, 0), verts=24, bevel=0.0, parent=None):
    o = sr.geo.cyl(name, radius, depth, loc=loc, rot=rot, verts=verts, bevel=bevel, mat=mat)
    return _parent(o, parent) if parent else o


def _ring(name, radius, minor, loc, mat, rot=(90, 0, 0), parent=None):
    o = sr.geo.ring(name, radius, minor, loc=loc, rot=rot, segs=32, mat=mat)
    return _parent(o, parent) if parent else o


def _poly_area_centroid(pts):
    a = 0.0
    cx = 0.0
    cz = 0.0
    n = len(pts)
    for i in range(n):
        x0, z0 = pts[i]
        x1, z1 = pts[(i + 1) % n]
        cr = x0 * z1 - x1 * z0
        a += cr
        cx += (x0 + x1) * cr
        cz += (z0 + z1) * cr
    a *= 0.5
    if abs(a) < 1e-9:
        return (sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n)
    return (cx / (6.0 * a), cz / (6.0 * a))


def _poly_px(name, pts_px, s, y, mat, parent, rot_deg=0.0, center=True):
    """Flat polygon in the housing XZ plane, object origin at its area centroid."""
    pts = list(pts_px)
    if center:
        cx, cz = _poly_area_centroid(pts)
        pts = [(x - cx, z - cz) for x, z in pts]
    else:
        cx = cz = 0.0
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x * s, 0.0, z * s) for x, z in pts], [], [list(range(len(pts)))])
    me.update()
    ob = bpy.data.objects.new(name, me)
    ob.location = (cx * s, y, cz * s)
    ob.rotation_euler = (0.0, math.radians(rot_deg), 0.0)
    if mat:
        ob.data.materials.append(mat)
    bpy.context.scene.collection.objects.link(ob)
    if parent:
        ob.parent = parent
    return ob


def _seg_box(name, a_px, b_px, width_px, depth_m, s, y, mat, bevel_px=0.0, parent=None,
             extra_px=0.0):
    """Box whose long axis runs between two px points in the local XZ plane."""
    ax, az = a_px
    bx, bz = b_px
    dx = bx - ax
    dz = bz - az
    L = math.hypot(dx, dz)
    cx = (ax + bx) * 0.5 * s
    cz = (az + bz) * 0.5 * s
    ry = math.degrees(math.atan2(dx, dz))
    return _box(name, (width_px * s, depth_m, (L + extra_px) * s),
                (cx, y, cz), mat, bevel=bevel_px * s, rot=(0, ry, 0), parent=parent)


def _quad3(name, pts, mat, parent=None):
    """Flat quad from four 3D points (metres, local housing frame)."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in pts], [], [[0, 1, 2, 3]])
    me.update()
    ob = bpy.data.objects.new(name, me)
    if mat:
        ob.data.materials.append(mat)
    bpy.context.scene.collection.objects.link(ob)
    if parent:
        ob.parent = parent
    return ob


def _gloss(name, rgb, rough, coat=1.0, coat_rough=0.06):
    """Local helper: near-black glossy moulded housing plastic (sr.mat.paint has no coat control)."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (400, 0)
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    b.location = (100, 0)
    b.inputs["Base Color"].default_value = (*rgb, 1.0)
    b.inputs["Roughness"].default_value = float(rough)
    b.inputs["Coat Weight"].default_value = float(coat)
    b.inputs["Coat Roughness"].default_value = float(coat_rough)
    b.inputs["Specular IOR Level"].default_value = 0.5
    # slight roughness mottle so long reflections break up like the film's moulded parts
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-700, -200)
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.location = (-500, -200)
    nz.inputs["Scale"].default_value = 26.0
    nz.inputs["Detail"].default_value = 2.0
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.location = (-280, -200)
    mr.inputs["From Min"].default_value = 0.3
    mr.inputs["From Max"].default_value = 0.7
    mr.inputs["To Min"].default_value = max(0.03, rough - 0.06)
    mr.inputs["To Max"].default_value = rough + 0.08
    nt.links.new(nz.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], b.inputs["Roughness"])
    nt.links.new(b.outputs[0], out.inputs[0])
    return m


def _emblem_mat(name, rgb, strength):
    """Emissive badge with a bright centre falling off toward the rim (like the back-lit gem).
    Emission strength stays a keyframable number (used by the left-badge ramp)."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (500, 0)
    e = nt.nodes.new("ShaderNodeEmission")
    e.location = (200, 0)
    e.inputs["Strength"].default_value = float(strength)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-700, 0)
    ln = nt.nodes.new("ShaderNodeVectorMath")
    ln.operation = 'LENGTH'
    ln.location = (-500, 0)
    nt.links.new(tc.outputs["Object"], ln.inputs[0])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.location = (-300, 0)
    mr.inputs["From Min"].default_value = 0.0
    mr.inputs["From Max"].default_value = 0.0115
    mr.inputs["To Min"].default_value = 1.0
    mr.inputs["To Max"].default_value = 0.30
    nt.links.new(ln.outputs["Value"], mr.inputs["Value"])
    mul = nt.nodes.new("ShaderNodeVectorMath")
    mul.operation = 'MULTIPLY'
    mul.location = (0, 0)
    mul.inputs[0].default_value = (*rgb,)
    nt.links.new(mr.outputs["Result"], mul.inputs[1])
    nt.links.new(mul.outputs["Vector"], e.inputs["Color"])
    nt.links.new(e.outputs[0], out.inputs[0])
    return m


def _anim_emit(mat, keys, constant=False):
    node = next(n for n in mat.node_tree.nodes if n.type == 'EMISSION')
    sock = node.inputs["Strength"]
    for f, v in keys:
        sock.default_value = v
        sock.keyframe_insert("default_value", frame=f)
    if constant:
        for fc in mat.node_tree.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = 'CONSTANT'


def _aim_point(sx, sy):
    tan_h = (SENSOR * 0.5) / LENS
    tan_v = tan_h * 564.0 / 1280.0
    return math.atan((sx + SX_SHIFT - 0.5) * 2.0 * tan_h), \
        math.atan((sy + SY_SHIFT - 0.5) * 2.0 * tan_v)


def px_scale(depth):
    return 2.0 * depth * (SENSOR * 0.5 / LENS) / 1280.0


# ------------------------------------------------------------------ materials
def make_materials():
    m = {}
    # glossy moulded black housing parts: the film look is almost all specular reflection
    m["black"] = _gloss("lock_black_g", (0.0048, 0.0056, 0.0052), rough=0.26, coat=1.0,
                        coat_rough=0.10)
    m["black2"] = _gloss("lock_black2_g", (0.0080, 0.0098, 0.0090), rough=0.22, coat=1.0,
                         coat_rough=0.07)
    m["dark"] = _gloss("lock_dark_g", (0.0030, 0.0035, 0.0032), rough=0.40, coat=0.55,
                       coat_rough=0.14)
    m["arm"] = _gloss("lock_arm_g", (0.0180, 0.0225, 0.0210), rough=0.24, coat=0.9,
                      coat_rough=0.08)
    m["trim"] = _gloss("lock_trim_g", (0.060, 0.071, 0.068), rough=0.18, coat=1.0,
                       coat_rough=0.05)
    m["pale"] = _gloss("lock_pale_edge_g", (0.20, 0.235, 0.240), rough=0.22, coat=1.0,
                       coat_rough=0.04)
    m["bolt"] = sr.mat.paint("lock_bolt", (0.40, 0.44, 0.44), rough=0.22, wear=0.02)
    m["sticker"] = sr.mat.paint("sticker_grey", (0.30, 0.325, 0.315), rough=0.60, wear=0.02)
    m["mark"] = sr.mat.paint("mark_dark", (0.010, 0.011, 0.011), rough=0.60, wear=0.0)
    m["emblem_r"] = _emblem_mat("emblem_white_r", (0.82, 0.93, 1.0), BADGE_R_EMIT)
    m["emblem_l"] = _emblem_mat("emblem_white_l", (0.82, 0.93, 1.0), 2.0)
    m["emblem_halo"] = sr.mat.emit("emblem_halo", (0.80, 0.93, 1.0), 1.4)
    m["led"] = sr.mat.emit("led_red", (1.0, 0.0, 0.11), LED_EMIT_OFF)
    m["led_core"] = sr.mat.emit("led_core", (1.0, 0.01, 0.16), 0.02)
    m["led_far"] = sr.mat.emit("led_red_far", (1.0, 0.006, 0.028), LED_EMIT_OFF)
    m["strap"] = sr.mat.paint("strap_grey", (0.045, 0.054, 0.058), rough=0.55, wear=0.15)
    m["strap_edge"] = sr.mat.paint("strap_edge", (0.86, 0.90, 0.90), rough=0.40, wear=0.05)
    m["cable"] = sr.mat.paint("cable_edge", (0.13, 0.15, 0.155), rough=0.40, wear=0.05)
    m["bolster"] = sr.mat.paint("bolster_grey", (0.0014, 0.0018, 0.0019), rough=0.62, wear=0.22)
    m["bracket"] = sr.mat.paint("bracket_dark", (0.0013, 0.0016, 0.0017), rough=0.56, wear=0.18)
    m["wall"] = sr.mat.paint("bg_wall_teal", (0.0007, 0.0013, 0.0009), rough=0.75, wear=0.05)
    m["wall2"] = sr.mat.paint("bg_wall2", (0.0026, 0.0040, 0.0028), rough=0.7, wear=0.05)
    m["rail"] = sr.mat.paint("bg_rail", (0.085, 0.102, 0.098), rough=0.42, wear=0.05)
    m["mach"] = sr.mat.paint("bg_mach", (0.0014, 0.0018, 0.0013), rough=0.65, wear=0.10)
    m["mach2"] = sr.mat.paint("bg_mach2", (0.0032, 0.0040, 0.0028), rough=0.6, wear=0.1)
    m["olive"] = sr.mat.paint("bg_olive", (0.0100, 0.0095, 0.0040), rough=0.7, wear=0.10)
    m["warm"] = sr.mat.paint("bg_yellow", (0.028, 0.021, 0.007), rough=0.62, wear=0.12)
    m["copper"] = sr.mat.paint("bg_copper", (0.062, 0.029, 0.009), rough=0.45, wear=0.1)
    m["orange"] = sr.mat.paint("fabric_orange", (0.052, 0.026, 0.005), rough=0.90, wear=0.10)
    m["floor"] = sr.mat.paint("bg_floor", (0.0130, 0.0115, 0.0065), rough=0.75, wear=0.15)
    m["bg_label"] = sr.mat.paint("bg_label", (0.10, 0.112, 0.107), rough=0.55, wear=0.03)
    m["warmdot"] = sr.mat.emit("bg_warm_dot", (1.0, 0.42, 0.10), 0.15)
    return m


# ------------------------------------------------------------------ housing
# badge outline in local px, derived by unrolling the traced screen polygon (f254)
BADGE_PTS = [(12.6, 38.9), (24.5, 19.1), (25.3, -9.3), (14.7, -38.0),
             (-5.2, -20.0), (-21.4, -18.7), (-22.3, 6.6), (-10.4, 29.2)]
# inside grooves: thin polylines in badge-local px (badge centre at 0,0)
BADGE_GROOVES = [
    [(15.0, 27.0), (21.5, -18.0)],
    [(7.0, 24.0), (13.5, -20.0)],
    [(-15.0, -2.0), (-7.0, -13.0)],
    [(-10.0, -12.0), (-1.0, -3.0), (6.0, -14.0)],
    [(-2.0, -18.0), (5.0, -22.0)],
]


def build_housing(name, cfg, s, mats, loc, emblem_mat, badge_light_power):
    """Local frame: -Y is toward the camera. The badge polygon lies in the y=0 plane and the
    empty origin is the badge's area centroid, so the empty can be aimed from measured pixels.
    Everything else is layered behind the badge."""
    e = _new_empty(name, loc, ROLL)
    black, black2, dark = mats["black"], mats["black2"], mats["dark"]
    trim = mats["trim"]
    b = cfg["block"]
    d_block = b["d"] * s
    y_face = cfg["y_face"]                      # block front face (small positive Y)
    yb_center = y_face + d_block * 0.5
    y_sticker = y_face - 0.0006
    sticker_gfx = y_sticker - 0.0007

    # --- main slab + a thinner plate behind it (stepped silhouette)
    _box(f"{name}_block", (b["w"] * s, d_block, b["h"] * s),
         (b["c"][0] * s, yb_center, b["c"][1] * s), black,
         bevel=b["bev"] * s, parent=e)
    bk = cfg["back"]
    d_back = bk["d"] * s
    y_back = y_face + d_block + d_back * 0.5 + 0.0025
    _box(f"{name}_back", (bk["w"] * s, d_back, bk["h"] * s),
         (bk["c"][0] * s, y_back, bk["c"][1] * s), black2,
         bevel=bk["bev"] * s, parent=e)
    # slim pale chamfer strip along the block's upper edge (the bright rim)
    top_a = (b["c"][0] - b["w"] * 0.40, b["c"][1] + b["h"] * 0.47)
    top_b = (b["c"][0] + b["w"] * 0.42, b["c"][1] + b["h"] * 0.35)
    _seg_box(f"{name}_chamfer", top_a, top_b, 12.0, 0.004, s, y_face - 0.0014,
             trim, bevel_px=2.2, parent=e)
    # long soft rim along the block's left silhouette (glossy moulded edge catching the key)
    _seg_box(f"{name}_leftrim",
             (b["c"][0] - b["w"] * 0.50 + 2.0, b["c"][1] - b["h"] * 0.40),
             (b["c"][0] - b["w"] * 0.50 + 4.0, b["c"][1] + b["h"] * 0.34),
             6.0, 0.0035, s, y_face - 0.0012, trim, bevel_px=2.0, parent=e)
    _seg_box(f"{name}_chamfer2",
             (top_a[0] + 2.0, top_a[1] - 9.0), (top_b[0] + 2.0, top_b[1] - 9.0),
             8.0, 0.003, s, y_face - 0.0010, black2, bevel_px=2.0, parent=e)
    # sloped top-front chamfer facet (the wide pale "roof" along the upper edge)
    z_top = (b["c"][1] + b["h"] * 0.5) * s
    x0 = (b["c"][0] - b["w"] * 0.47) * s
    x1 = (b["c"][0] + b["w"] * 0.40) * s
    _quad3(f"{name}_roof",
           [(x0, y_face - 0.0016, z_top - 0.0030),
            (x1, y_face - 0.0016, z_top - 0.0080),
            (x1, y_face - 0.0016 + 0.022, z_top + 0.012),
            (x0, y_face - 0.0016 + 0.022, z_top + 0.017)],
           mats["trim"], e)
    # front step plate (raised patch on the lower right of the block)
    fp = cfg.get("front_pad")
    if fp:
        d_fp = fp["d"] * s
        _box(f"{name}_frontpad", (fp["w"] * s, d_fp, fp["h"] * s),
             (fp["c"][0] * s, y_face - 0.0015 - d_fp * 0.5, fp["c"][1] * s), black2,
             bevel=fp["bev"] * s, rot=(0, fp.get("rot", 0.0), 0), parent=e)

    # faint panel seams on the front face
    for k, (za, zb) in enumerate(((-0.30, -0.30), (-0.62, -0.62))):
        zz = (b["c"][1] + b["h"] * 0.5 * (1.0 + za)) * s
        _box(f"{name}_seam{k}", (b["w"] * 0.86 * s, 0.0006, 0.0018),
             (b["c"][0] * s, y_face - 0.0004, zz), mats["mark"], bevel=0.0002,
             parent=e)
    # --- warning sticker
    st = cfg["sticker"]
    rot = st.get("rot", 0.0)
    _box(f"{name}_sticker_border", (st["w"] * s, 0.0012, (st["h"] + 4) * s),
         (st["c"][0] * s, y_sticker + 0.0006, st["c"][1] * s), mats["mark"],
         bevel=0.0005, rot=(0, rot, 0), parent=e)
    _box(f"{name}_sticker", (st["w"] * s, 0.0010, st["h"] * s),
         (st["c"][0] * s, y_sticker, st["c"][1] * s), mats["sticker"],
         bevel=0.0006, rot=(0, rot, 0), parent=e)
    # warning triangle + text lines, laid on the sticker plane
    ca, sa = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    def stick_pt(dx, dz):
        return (st["c"][0] + dx * ca + dz * sa, st["c"][1] - dx * sa + dz * ca)
    tri = [stick_pt(-0.32 * st["w"], -0.26 * st["h"]),
           stick_pt(-0.32 * st["w"], 0.30 * st["h"]),
           stick_pt(-0.10 * st["w"], 0.02 * st["h"])]
    _poly_px(f"{name}_sticker_tri", tri, s, sticker_gfx, mats["mark"], e)
    for k in range(3):
        a = stick_pt(0.02 * st["w"], (0.24 - 0.22 * k) * st["h"])
        bb = stick_pt(0.44 * st["w"], (0.24 - 0.22 * k) * st["h"])
        _seg_box(f"{name}_stk_txt{k}", a, bb, 1.4, 0.0004, s,
                 sticker_gfx, mats["mark"], parent=e)

    # --- emblem tab + glowing badge
    tb = cfg["tab"]
    d_tab = tb["d"] * s
    y_tab = 0.0008 + d_tab * 0.5
    _box(f"{name}_tab", (tb["w"] * s, d_tab, tb["h"] * s),
         (tb["c"][0] * s, y_tab, tb["c"][1] * s), dark,
         bevel=tb["bev"] * s, rot=(0, tb["rot"], 0), parent=e)
    _seg_box(f"{name}_tab_rim",
             (tb["c"][0] + tb["w"] * 0.30, tb["c"][1] - tb["h"] * 0.40),
             (tb["c"][0] + tb["w"] * 0.48, tb["c"][1] + tb["h"] * 0.46),
             3.0, 0.003, s, -0.0004, trim, bevel_px=0.8, parent=e)
    y_badge = 0.0
    # measured: badge sits a hair high/low and a few px narrow against the reference frame
    off = (0.0, -2.0)
    bpts = [(x + off[0], z * 1.08 + off[1]) for x, z in BADGE_PTS]
    emb = _poly_px(f"{name}_emblem", bpts, s, y_badge, emblem_mat, e, rot_deg=0.0)
    bv = emb.modifiers.new("round", 'BEVEL')
    bv.width = 1.2 * s
    bv.segments = 3
    for k, line in enumerate(BADGE_GROOVES):
        for j in range(len(line) - 1):
            a = (line[j][0] + off[0], line[j][1] + off[1])
            b = (line[j + 1][0] + off[0], line[j + 1][1] + off[1])
            _seg_box(f"{name}_groove{k}_{j}", a, b, 2.2, 0.0004, s,
                     y_badge - 0.0006, mats["mark"], parent=e)

    # --- arm plate (proud of the block face)
    arm = cfg["arm"]
    d_arm = arm["d"] * s
    y_arm = y_face - 0.0020 - d_arm * 0.5
    y_arm_front = y_arm - d_arm * 0.5
    _seg_box(f"{name}_arm", arm["a"], arm["b"], arm["w"], d_arm, s,
             y_arm, mats["arm"], bevel_px=arm["bev"], parent=e)
    ta, tbz = arm["a"], arm["b"]
    ra = (ta[0] + (tbz[0] - ta[0]) * 0.16, ta[1] + (tbz[1] - ta[1]) * 0.16)
    rb = (ta[0] + (tbz[0] - ta[0]) * 0.80, ta[1] + (tbz[1] - ta[1]) * 0.80)
    y_rail = y_arm_front - 0.0020
    _seg_box(f"{name}_arm_rail", ra, rb, arm["w"] * 0.52, 0.004, s,
             y_rail, black2, bevel_px=arm["bev"] * 0.6, parent=e)
    # button pad (wider head of the arm)
    bp = cfg["button_pad"]
    d_pad = 0.005
    y_pad = y_arm_front - 0.0015 - d_pad * 0.5
    _box(f"{name}_buttonpad", (bp["w"] * s, d_pad, bp["h"] * s),
         (bp["c"][0] * s, y_pad, bp["c"][1] * s), mats["arm"],
         bevel=bp["bev"] * s, rot=(0, bp["rot"], 0), parent=e)
    y_pad_front = y_pad - d_pad * 0.5
    # LED pad
    lp = cfg["led_pad"]
    _box(f"{name}_ledpad", (lp["w"] * s, d_pad, lp["h"] * s),
         (lp["c"][0] * s, y_pad, lp["c"][1] * s), mats["arm"],
         bevel=lp["bev"] * s, rot=(0, lp.get("rot", 0.0), 0), parent=e)

    # --- round button
    bu = cfg["button"]
    bx, bz = bu["c"][0] * s, bu["c"][1] * s
    _cyl(f"{name}_btn_ring", bu["r"] * 1.05 * s, 0.0035, (bx, y_pad_front - 0.00175, bz),
         mats["bolt"], rot=(90, 0, 0), verts=36, parent=e)
    _cyl(f"{name}_btn_disc", bu["r"] * 0.80 * s, 0.0045, (bx, y_pad_front - 0.0030, bz),
         dark, rot=(90, 0, 0), verts=36, bevel=0.001, parent=e)
    _cyl(f"{name}_btn_cap", bu["r"] * 0.52 * s, 0.0055, (bx, y_pad_front - 0.0045, bz),
         black2, rot=(90, 0, 0), verts=28, bevel=0.0008, parent=e)

    # --- LED (near-square, deep red, bright core)
    ld = cfg["led"]
    lx, lz = ld["c"][0] * s, ld["c"][1] * s
    lw, lh = ld["w"] * s, ld["h"] * s
    _box(f"{name}_led_frame", (lw * 1.34, 0.004, lh * 1.34),
         (lx, y_pad_front - 0.0020, lz), black2, bevel=0.0022,
         rot=(0, ld.get("rot", 0.0), 0), parent=e)
    led = _box(f"{name}_led", (lw, 0.003, lh), (lx, y_pad_front - 0.0042, lz),
               mats["led"], bevel=0.0030, rot=(0, ld.get("rot", 0.0), 0), parent=e)
    _box(f"{name}_led_core", (lw * 0.42, 0.0025, lh * 0.30),
         (lx - lw * 0.08, y_pad_front - 0.0056, lz - lh * 0.10), mats["led_core"],
         bevel=0.0018, rot=(0, ld.get("rot", 0.0), 0), parent=e)

    # --- recessed slots and screws on the arm
    for k, sl in enumerate(cfg.get("slots", [])):
        _box(f"{name}_slot{k}", (sl["w"] * s, 0.003, sl["h"] * s),
             (sl["c"][0] * s, y_arm_front - 0.0015, sl["c"][1] * s), dark,
             bevel=0.0008, rot=(0, sl.get("rot", 0.0), 0), parent=e)
    for k, sc in enumerate(cfg.get("screws", [])):
        _cyl(f"{name}_screw{k}", sc["r"] * s, 0.0022,
             (sc["c"][0] * s, y_arm_front - 0.0011, sc["c"][1] * s),
             mats["bolt"], rot=(90, 0, 0), verts=12, parent=e)
    if "big_screw" in cfg:
        bs = cfg["big_screw"]
        _cyl(f"{name}_bigscrew", bs["r"] * s, 0.003,
             (bs["c"][0] * s, y_arm_front - 0.0015, bs["c"][1] * s),
             black2, rot=(90, 0, 0), verts=20, parent=e)
        _ring(f"{name}_bigscrew_ring", bs["r"] * 0.78 * s, 0.0016,
              (bs["c"][0] * s, y_arm_front - 0.0022, bs["c"][1] * s),
              mats["bolt"], parent=e)

    # --- emblem glow light
    bl = sr.light.point(f"{name}_badge_glow", (0.0, -0.10, 0.0),
                        badge_light_power, rgb=(0.82, 0.94, 1.0), radius=0.02)
    bl.data.use_shadow = False
    _parent(bl, e)
    bl.location = (0.0, -0.10, 0.0)
    # --- LED red spill light
    ll = sr.light.point(f"{name}_led_light",
                        (lx, y_pad_front - 0.05, lz), 0.0, rgb=(1.0, 0.006, 0.002),
                        radius=0.010)
    ll.data.use_shadow = False
    _parent(ll, e)
    ll.location = (lx, y_pad_front - 0.05, lz)
    ll.data.energy = 0.0
    ll.data.keyframe_insert("energy", frame=LED_ON - 1)
    ll.data.energy = cfg.get("led_light_w", 0.02)
    ll.data.keyframe_insert("energy", frame=LED_ON)
    for fc in ll.data.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = 'CONSTANT'

    bpy.context.view_layer.update()
    return e, led, bl


def animate_led(mat):
    _anim_emit(mat, [(LED_ON - 1, LED_EMIT_OFF), (LED_ON, LED_EMIT_ON)], constant=True)


def animate_led_core(mat):
    _anim_emit(mat, [(LED_ON - 1, 0.02), (LED_ON, 1.35)], constant=True)


def animate_left_badge(mat, light):
    _anim_emit(mat, [(204, 0.04), (214, 0.02), (224, 0.18), (232, 0.45), (240, 0.85),
                     (248, 1.25), (254, BADGE_L_MAX)])
    light.data.energy = 0.002
    light.data.keyframe_insert("energy", frame=204)
    light.data.energy = 0.004
    light.data.keyframe_insert("energy", frame=228)
    light.data.energy = 0.014
    light.data.keyframe_insert("energy", frame=254)


# ------------------------------------------------------------------ camera
def build_camera(target_world):
    cam = sr.cam.make("cam", lens=LENS, sensor=SENSOR)
    cam.data.clip_start = 0.03
    C = Vector(CAM_LOC)
    keys = []
    fs = sorted(FOCUS_KEYS)
    for f, sx, sy in REF_EMBLEM:
        d = target_world - C
        az = math.atan2(d.x, d.y)
        el = math.atan2(d.z, math.hypot(d.x, d.y))
        dh, dv = _aim_point(sx, sy)
        yaw = az - dh
        pitch = el + dv
        fwd = Vector((math.sin(yaw) * math.cos(pitch), math.cos(yaw) * math.cos(pitch),
                      math.sin(pitch)))
        look = C + fwd
        if f <= fs[0]:
            focus = FOCUS_KEYS[fs[0]]
        elif f >= fs[-1]:
            focus = FOCUS_KEYS[fs[-1]]
        else:
            for a, b in zip(fs, fs[1:]):
                if a <= f <= b:
                    t = (f - a) / float(b - a)
                    focus = FOCUS_KEYS[a] * (1 - t) + FOCUS_KEYS[b] * t
                    break
        keys.append({"f": f, "loc": tuple(C), "look": tuple(look),
                     "focus": focus, "fstop": FSTOP, "interp": "BEZIER"})
    sr.cam.set_keys(cam, keys)
    sr.cam.shake(cam, 204, 254, amp_loc=0.0006, amp_rot_deg=0.09, freq=2.1, seed=7)
    sr.cam.shake(cam, 204, 254, amp_loc=0.00022, amp_rot_deg=0.04, freq=6.5, seed=19)
    return cam


# ------------------------------------------------------------------ set dressing
def _screen_box(name, cam, frame, rect, depth, mat, bevel_m=0.0, rot_y=0.0,
                thickness=0.01):
    """Box whose screen-space rect (frame fractions) is covered at the given depth."""
    x0, y0, x1, y1 = rect
    s = px_scale(depth)
    cx = (x0 + x1) * 0.5 * 1280.0
    cy = (y0 + y1) * 0.5 * 564.0
    w = (x1 - x0) * 1280.0 * s
    h = (y1 - y0) * 564.0 * s
    p = sr.proj.unproject(cam, frame, (cx, cy), depth)
    return sr.geo.box(name, (w, thickness, h), loc=tuple(p), rot=(0, rot_y, 0),
                      bevel=bevel_m, mat=mat)


def _screen_tube(name, cam, frame, p0, p1, depth, radius_m, mat, verts=12):
    a = sr.proj.unproject(cam, frame, (p0[0] * 1280.0, p0[1] * 564.0), depth)
    b = sr.proj.unproject(cam, frame, (p1[0] * 1280.0, p1[1] * 564.0), depth)
    return sr.geo.tube(name, tuple(a), tuple(b), radius_m, verts=verts, mat=mat)


def build_background(mats, cam):
    F = 254
    _screen_box("bg_wall", cam, F, (-0.05, -0.10, 1.05, 1.10), 2.9, mats["wall"])
    _screen_box("bg_band1", cam, F, (0.52, 0.36, 0.66, 0.44), 2.6, mats["wall2"])
    _screen_box("bg_band2", cam, F, (0.52, 0.62, 0.66, 0.70), 2.4, mats["wall2"])
    # pale vertical rail in the gap, plus a thinner one beside it
    _screen_box("bg_rail", cam, F, (0.557, -0.05, 0.576, 0.78), 2.15, mats["rail"],
                rot_y=-2.0, thickness=0.03)
    _screen_box("bg_rail2", cam, F, (0.584, 0.10, 0.592, 0.62), 2.0, mats["rail"],
                thickness=0.02)
    _screen_box("bg_sign_top", cam, F, (0.548, 0.022, 0.618, 0.068), 2.2, mats["rail"],
                rot_y=2.0, thickness=0.02, bevel_m=0.002)
    # cluttered machinery behind the gap
    _screen_box("bg_m1", cam, F, (0.53, 0.12, 0.60, 0.30), 2.5, mats["mach"], bevel_m=0.004)
    _screen_box("bg_m1b", cam, F, (0.535, 0.30, 0.585, 0.46), 2.45, mats["olive"], bevel_m=0.004, rot_y=4)
    _screen_box("bg_m1c", cam, F, (0.525, 0.50, 0.57, 0.72), 2.35, mats["mach2"], bevel_m=0.004, rot_y=-5)
    _screen_box("bg_m6", cam, F, (0.60, 0.36, 0.66, 0.52), 2.25, mats["mach"], bevel_m=0.004)
    _screen_box("bg_m7", cam, F, (0.555, 0.62, 0.63, 0.74), 2.4, mats["olive"], bevel_m=0.005, rot_y=12)
    _screen_box("bg_m8", cam, F, (0.63, 0.10, 0.67, 0.32), 2.55, mats["mach2"], bevel_m=0.004, rot_y=-4)
    _screen_box("bg_rail3", cam, F, (0.532, 0.0, 0.538, 0.62), 2.5, mats["rail"], thickness=0.01)
    _screen_box("bg_m2", cam, F, (0.59, 0.15, 0.66, 0.34), 2.35, mats["mach2"],
                bevel_m=0.005, rot_y=5)
    _screen_box("bg_m3", cam, F, (0.54, 0.48, 0.60, 0.62), 2.3, mats["mach2"],
                bevel_m=0.004, rot_y=-6)
    _screen_box("bg_m4", cam, F, (0.58, 0.62, 0.67, 0.80), 2.1, mats["mach"],
                bevel_m=0.004)
    _screen_box("bg_m5", cam, F, (0.52, 0.80, 0.70, 0.97), 1.95, mats["mach2"],
                bevel_m=0.005)
    _screen_box("bg_yellow", cam, F, (0.596, 0.545, 0.648, 0.625), 2.05, mats["warm"],
                bevel_m=0.004, rot_y=-8)
    # copper ring
    p = sr.proj.unproject(cam, F, (0.600 * 1280.0, 0.815 * 564.0), 2.0)
    sr.geo.ring("bg_copper_ring", 0.017, 0.0035, loc=tuple(p), rot=(90, 0, 0),
                segs=28, mat=mats["copper"])
    sr.geo.ring("bg_copper_ring2", 0.009, 0.002, loc=tuple(p + Vector((0.0, 0.005, 0.0))),
                rot=(90, 0, 0), segs=20, mat=mats["copper"])
    # warm glow from the lower background + small warm highlights
    wl = sr.light.point("bg_warm_light", tuple(sr.proj.unproject(
        cam, F, (0.615 * 1280.0, 0.58 * 564.0), 2.0)), 0.18,
        rgb=(1.0, 0.52, 0.20), radius=0.09)
    wl.data.use_shadow = False
    for k, (px, py, dd) in enumerate(((0.632, 0.565, 2.0), (0.655, 0.605, 2.6),
                                      (0.680, 0.045, 2.4))):
        sr.geo.box(f"bg_warmdot{k}", (0.005, 0.002, 0.005),
                   loc=tuple(sr.proj.unproject(cam, F, (px * 1280.0, py * 564.0), dd)),
                   mat=mats["warmdot"])
    # far right dark mass with a pale blurred label (the next seat)
    _screen_box("bg_far_mass", cam, F, (0.86, -0.10, 1.12, 0.72), 2.20, mats["mach"],
                bevel_m=0.010, rot_y=-4)
    _screen_box("bg_far_label", cam, F, (0.855, 0.018, 0.952, 0.115), 2.05,
                mats["bg_label"], bevel_m=0.002, rot_y=-6, thickness=0.006)
    _screen_box("bg_far_label2", cam, F, (0.885, 0.050, 0.908, 0.082), 2.04,
                mats["mark"], bevel_m=0.001, rot_y=-6, thickness=0.002)
    _screen_box("bg_floor", cam, F, (0.50, 0.86, 0.72, 1.10), 1.7, mats["floor"])
    # faint horizontal rail across the lower cabin behind the gap
    _screen_box("bg_rail_lo", cam, F, (0.505, 0.790, 0.700, 0.812), 2.05, mats["rail"],
                thickness=0.012)
    _screen_box("bg_rail_lo2", cam, F, (0.52, 0.83, 0.68, 0.845), 1.9, mats["mach2"],
                thickness=0.014)
    # blurred cabin hardware filling the dark left area between the near bolster and the
    # left housing: large soft masses with a faint lit top edge, nothing sharp
    _screen_box("bg_left_m1", cam, F, (0.120, 0.030, 0.290, 0.400), 2.65, mats["olive"],
                bevel_m=0.020, rot_y=7.0, thickness=0.05)
    _screen_box("bg_left_m2", cam, F, (0.140, 0.400, 0.280, 0.940), 2.40, mats["mach"],
                bevel_m=0.025, rot_y=-4.0, thickness=0.06)
    _screen_box("bg_left_edge", cam, F, (0.122, 0.020, 0.284, 0.042), 2.38, mats["rail"],
                bevel_m=0.004, rot_y=7.0, thickness=0.01)
    _screen_box("bg_left_m3", cam, F, (0.100, 0.560, 0.205, 0.860), 2.10, mats["mach2"],
                bevel_m=0.020, rot_y=12.0, thickness=0.05)
    _screen_box("bg_left_edge2", cam, F, (0.138, 0.435, 0.288, 0.452), 2.30, mats["rail"],
                bevel_m=0.003, rot_y=4.0, thickness=0.008)
    _screen_box("bg_left_vert", cam, F, (0.176, 0.055, 0.186, 0.430), 2.45, mats["rail"],
                bevel_m=0.002, thickness=0.008)
    _screen_box("bg_left_m4", cam, F, (0.205, 0.470, 0.300, 0.760), 2.20, mats["olive"],
                bevel_m=0.018, rot_y=-9.0, thickness=0.04)
    _screen_box("bg_left_m5", cam, F, (0.215, 0.455, 0.320, 0.590), 2.15, mats["mach2"],
                bevel_m=0.016, rot_y=15.0, thickness=0.04)
    _screen_box("bg_left_edge3", cam, F, (0.218, 0.448, 0.315, 0.462), 2.12, mats["rail"],
                bevel_m=0.003, rot_y=15.0, thickness=0.008)
    _screen_box("bg_left_m6", cam, F, (0.185, 0.600, 0.262, 0.780), 2.05, mats["olive"],
                bevel_m=0.014, rot_y=-12.0, thickness=0.04)
    _screen_box("bg_left_m7", cam, F, (0.245, 0.060, 0.330, 0.180), 2.50, mats["mach2"],
                bevel_m=0.012, rot_y=6.0, thickness=0.03)
    # dim vertical frame just left of the gap (the pale vertical shape reads through here)
    _screen_box("bg_gap_door", cam, F, (0.505, 0.020, 0.520, 0.700), 2.55, mats["mach2"],
                thickness=0.02)
    _screen_box("bg_rail_lo3", cam, F, (0.435, 0.858, 0.585, 0.872), 1.95, mats["rail"],
                bevel_m=0.003, thickness=0.008)
    _screen_box("bg_rail_lo4", cam, F, (0.455, 0.905, 0.560, 0.918), 2.1, mats["rail"],
                bevel_m=0.003, thickness=0.008)
    # dim warm-red glow at the extreme lower-right corner
    corner = sr.light.point("bg_corner_red", tuple(sr.proj.unproject(
        cam, F, (0.985 * 1280.0, 0.965 * 564.0), 1.4)), 0.12,
        rgb=(1.0, 0.25, 0.08), radius=0.15)
    corner.data.use_shadow = False


def build_foreground(mats, cam):
    F = 254
    # big near bolster at the left, nearly black; only its padded edges catch light
    _screen_box("fg_bolster", cam, F, (-0.34, -0.12, 0.16, 1.02), 0.95, mats["bolster"],
                bevel_m=0.035, rot_y=32.0, thickness=0.05)
    _screen_box("fg_bolster2", cam, F, (-0.30, 0.40, 0.05, 1.02), 0.80, mats["bolster"],
                bevel_m=0.03, rot_y=26.0, thickness=0.04)
    # the broad soft pale padded edge crossing the upper left (out of focus, ~25-30 px wide)
    _screen_tube("fg_pale_edge", cam, F, (0.168, -0.05), (0.128, 0.380), 0.62, 0.00080,
                 mats["strap_edge"], verts=16)
    _screen_tube("fg_pale_edge2", cam, F, (0.128, 0.380), (0.022, 0.600), 0.62, 0.00072,
                 mats["strap_edge"], verts=16)
    # broad padded strap crossing the lower-left diagonally (the X with the edge above)
    _screen_tube("fg_strap_diag", cam, F, (0.305, 0.015), (0.030, 0.640), 0.60, 0.00085,
                 mats["strap_edge"], verts=16)
    # pale padding blob high on that bolster
    _screen_box("fg_pale_pad", cam, F, (0.150, 0.170, 0.226, 0.300), 0.60, mats["strap"],
                bevel_m=0.02, rot_y=20.0, thickness=0.03)
    # thin cable crossing in front of the left housing
    _screen_tube("fg_cable", cam, F, (0.338, 0.690), (0.472, 0.105), 1.02, 0.0009,
                 mats["cable"], verts=10)
    _screen_tube("fg_cable2", cam, F, (0.205, 0.800), (0.278, 0.565), 0.90, 0.0008,
                 mats["cable"], verts=10)
    # orange fabric, very near, lower left: visible early, leaves frame by ~222
    fab = _screen_box("fg_orange_fabric", cam, 204, (0.075, 0.295, 0.355, 0.615), 0.62,
                      mats["orange"], bevel_m=0.02, rot_y=14.0, thickness=0.04)
    fold = _screen_box("fg_orange_fold", cam, 204, (0.125, 0.325, 0.265, 0.500), 0.55,
                       mats["orange"], bevel_m=0.014, rot_y=-18.0, thickness=0.03)
    fold.location.y += 0.02
    bump = _screen_box("fg_orange_bump", cam, 204, (0.255, 0.375, 0.345, 0.545), 0.60,
                       mats["orange"], bevel_m=0.010, rot_y=35.0, thickness=0.03)
    for ob, dx in ((fab, -0.006), (fold, -0.005), (bump, -0.006)):
        ob.keyframe_insert("location", frame=204)
        ob.keyframe_insert("scale", frame=204)
        ob.location.x += dx
        ob.keyframe_insert("location", frame=214)
        ob.location.x += dx
        ob.scale = (0.8, 0.8, 0.8)
        ob.keyframe_insert("location", frame=222)
        ob.keyframe_insert("scale", frame=222)
        ob.scale = (0.02, 0.02, 0.02)
        ob.keyframe_insert("scale", frame=226)
    # blurred red lamp at the very left edge (another seat's LED, comes on with the rest)
    lc = sr.proj.unproject(cam, 237, (0.035 * 1280.0, 0.508 * 564.0), 0.72)
    lamp = sr.geo.cyl("fg_red_lamp", 0.0082, 0.004, loc=tuple(lc), rot=(90, 0, 0),
                      verts=32, mat=mats["led_far"])
    lamp.scale.y = 2.1
    body = _screen_box("fg_red_body", cam, 237, (0.002, 0.370, 0.070, 0.660), 0.76,
                       mats["dark"], bevel_m=0.008, thickness=0.03)
    for ob, dx in ((lamp, -0.021), (body, -0.016)):
        ob.keyframe_insert("location", frame=237)
        ob.location.x += dx
        ob.keyframe_insert("location", frame=254)
    rl = sr.light.point("fg_red_light", tuple(sr.proj.unproject(
        cam, 237, (0.032 * 1280.0, 0.50 * 564.0), 0.70)), 0.0,
        rgb=(1.0, 0.008, 0.004), radius=0.02)
    rl.data.use_shadow = False
    rl.data.energy = 0.0
    rl.data.keyframe_insert("energy", frame=LED_ON - 1)
    rl.data.energy = 0.03
    rl.data.keyframe_insert("energy", frame=LED_ON)
    for fc in rl.data.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = 'CONSTANT'
    # blurred metal brackets low in frame (the seat frame closer to the camera)
    _screen_box("fg_bracket1", cam, F, (0.700, 0.735, 0.860, 0.910), 0.80,
                mats["bracket"], bevel_m=0.012, rot_y=-24, thickness=0.04)
    _screen_box("fg_bracket2", cam, F, (0.745, 0.860, 0.930, 1.04), 0.74,
                mats["bracket"], bevel_m=0.014, rot_y=-30, thickness=0.05)
    _screen_box("fg_bracket5", cam, F, (0.640, 0.900, 0.790, 1.04), 0.88,
                mats["bracket"], bevel_m=0.012, rot_y=8, thickness=0.05)
    _screen_box("fg_bracket3", cam, F, (0.575, 0.80, 0.745, 1.03), 0.90,
                mats["bracket"], bevel_m=0.012, rot_y=12, thickness=0.05)
    _screen_box("fg_bracket4", cam, F, (0.30, 0.86, 0.45, 1.03), 0.82,
                mats["bracket"], bevel_m=0.010, rot_y=-14, thickness=0.04)
    # small bright bevel chips on the lower brackets (speculars in the reference)
    for k, (px, py, dd, sc) in enumerate(((0.760, 0.775, 0.82, 0.0045),
                                          (0.795, 0.840, 0.78, 0.0050),
                                          (0.838, 0.905, 0.74, 0.0055),
                                          (0.700, 0.805, 0.84, 0.0035),
                                          (0.333, 0.850, 0.86, 0.0040),
                                          (0.372, 0.930, 0.82, 0.0045))):
        _screen_box(f"fg_chip{k}", cam, F, (px - sc, py - sc * 1.3, px + sc, py + sc * 1.3),
                    dd, mats["pale"], bevel_m=sc * 0.3, rot_y=-25, thickness=sc * 2)


def build_lights():
    # dim cool key from the upper right, close so falloff is strong (round-1 rig, matched mean)
    sr.light.area("key", (1.15, 0.30, 0.95), (0.02, 0.0, 0.02), size=0.30, power=26.0,
                  rgb=(0.80, 0.90, 0.86))
    sr.light.area("frontfill", (0.30, -1.20, 0.30), (0.02, 0.0, 0.04), size=0.9, power=3.0,
                  rgb=(0.58, 0.70, 0.68))
    # large ambient behind the camera: the reference's lifted cabin interior (kept low and
    # warm-green; the film's blacks stay crushed)
    sr.light.area("ambient", (0.0, -2.8, 0.25), (0.0, 0.0, 0.05), size=3.0, power=13.0,
                  rgb=(0.48, 0.62, 0.64))
    # very dim cool kicker from the left to draw the pale strap edge
    sr.light.area("kicker", (-1.3, -0.4, 0.8), (-0.15, 0.0, 0.0), size=0.6, power=4.0,
                  rgb=(0.58, 0.68, 0.68))
    # faint top rim, from behind-right
    sr.light.point("rim", (0.35, 0.45, 0.45), 0.8, rgb=(0.58, 0.70, 0.72), radius=0.06)
    # very dim cool fill from the left, draws the pale strap and the left housing rim
    sr.light.area("fill", (-1.1, -0.2, 0.35), (-0.10, 0.0, 0.0), size=0.8, power=1.3,
                  rgb=(0.52, 0.64, 0.64))
    # soft light on the near padded strap (left foreground)
    sr.light.point("strap_light", (-0.47, -0.66, 0.30), 2.2, rgb=(0.60, 0.70, 0.66),
                   radius=0.35)
    # broad soft sheen lights for the glossy moulded housings: a big source high-left makes the
    # long pale reflections along the block edges and the wide top-face gradient
    sr.light.area("sheen_left", (-0.85, -0.55, 0.80), (-0.12, 0.0, 0.10), size=0.65,
                  power=4.0, rgb=(0.72, 0.84, 0.84))
    sr.light.area("sheen_top", (0.25, -0.35, 1.25), (0.10, 0.0, 0.05), size=0.9,
                  power=3.0, rgb=(0.70, 0.82, 0.80))
    # small warm glow low in the cabin gap
    sr.light.point("warm_low", (0.10, 0.45, -0.05), 0.09, rgb=(1.0, 0.55, 0.22), radius=0.10)
    # keep shadow maps only on the main key; the rest are pure fill (faster, more robust
    # final renders with motion blur on this GPU)
    for nm in ("frontfill", "ambient", "kicker", "fill", "top", "bounce", "strap_light",
               "warm_low", "sheen_left", "sheen_top", "rim"):
        ob = bpy.data.objects.get(nm)
        if ob and ob.type == 'LIGHT':
            ob.data.use_shadow = False


# ------------------------------------------------------------------ configs
R_CFG = {
    "y_face": 0.0036,
    "block": dict(c=(7.9, -101.5), w=152, h=214, d=84, bev=28),
    "back": dict(c=(-4.0, -103.0), w=140, h=224, d=16, bev=28),
    "front_pad": dict(c=(10.0, -152.0), w=58, h=96, d=9, bev=16, rot=-8.0),
    "sticker": dict(c=(-67.9, -141.1), w=62, h=25, rot=-3.0),
    "tab": dict(c=(1.0, -2.0), w=52, h=76, d=14, bev=8, rot=-8.0),
    "arm": dict(a=(13.0, -150.0), b=(73.0, -465.0), w=100, d=30, bev=12),
    "button_pad": dict(c=(30.0, -178.0), w=112, h=104, bev=16, rot=-11.0),
    "led_pad": dict(c=(53.0, -323.0), w=98, h=84, bev=14, rot=-11.0),
    "button": dict(c=(24.9, -179.7), r=16.0),
    "led": dict(c=(35.3, -307.2), w=48, h=47, rot=8.0),
    "slots": [dict(c=(34.0, -255.0), w=16, h=26, rot=-11.0),
              dict(c=(52.0, -372.0), w=16, h=24, rot=-11.0)],
    "screws": [dict(c=(-6.0, -215.0), r=3.2), dict(c=(56.0, -215.0), r=3.2),
               dict(c=(4.0, -285.0), r=3.0), dict(c=(68.0, -285.0), r=3.0),
               dict(c=(17.0, -355.0), r=3.0), dict(c=(81.0, -355.0), r=3.0),
               dict(c=(31.0, -425.0), r=3.0), dict(c=(95.0, -425.0), r=3.0),
               dict(c=(44.0, -465.0), r=3.0), dict(c=(108.0, -462.0), r=3.0)],
    "big_screw": dict(c=(41.0, -350.0), r=10.0),
    "led_light_w": 0.075,
}
L_CFG = {
    "y_face": 0.0036,
    "block": dict(c=(22.0, -115.5), w=154, h=176, d=84, bev=28),
    "back": dict(c=(9.0, -117.0), w=142, h=186, d=16, bev=28),
    "front_pad": None,
    "sticker": dict(c=(-64.5, -135.1), w=62, h=25, rot=50.0),
    "tab": dict(c=(1.0, -2.0), w=52, h=76, d=14, bev=8, rot=-8.0),
    "arm": dict(a=(-118.0, -82.0), b=(-338.0, -273.0), w=88, d=30, bev=12),
    "button_pad": dict(c=(-147.0, -99.0), w=94, h=84, bev=16, rot=-51.6),
    "led_pad": dict(c=(-247.0, -201.0), w=88, h=80, bev=14, rot=0.0),
    "button": dict(c=(-141.4, -100.1), r=15.5),
    "led": dict(c=(-245.2, -195.6), w=46, h=45, rot=0.0),
    "slots": [dict(c=(-215.0, -150.0), w=15, h=22, rot=-30.0),
              dict(c=(-268.0, -205.0), w=15, h=20, rot=-30.0)],
    "screws": [dict(c=(-173.0, -120.0), r=3.0), dict(c=(-160.0, -137.0), r=3.0),
               dict(c=(-191.0, -146.0), r=3.0), dict(c=(-205.0, -160.0), r=3.0),
               dict(c=(-230.0, -175.0), r=3.0), dict(c=(-222.0, -198.0), r=3.0),
               dict(c=(-266.0, -219.0), r=3.0), dict(c=(-281.0, -213.0), r=3.0)],
    "big_screw": dict(c=(-262.0, -213.0), r=9.0),
    "led_light_w": 0.065,
}


def main():
    sc = sr.scene.reset(SHOT)
    mats = make_materials()
    animate_led(mats["led"])
    animate_led_core(mats["led_core"])
    animate_led(mats["led_far"])

    tan_h = (SENSOR * 0.5) / LENS
    tan_v = tan_h * 564.0 / 1280.0
    sx_r, sy_r = BADGE_R_PX[0] / 1280.0, BADGE_R_PX[1] / 564.0
    p_r = Vector((CAM_LOC[0] + (sx_r - 0.5) * 2.0 * D_R * tan_h,
                  CAM_LOC[1] + D_R,
                  CAM_LOC[2] + (0.5 - sy_r) * 2.0 * D_R * tan_v))
    _, _, r_glow = build_housing("R", R_CFG, px_scale(D_R), mats, p_r,
                                 mats["emblem_r"], badge_light_power=0.030)

    cam = build_camera(p_r)

    bpy.context.scene.frame_set(254)
    p_l = sr.proj.unproject(cam, 254, BADGE_L_PX, D_L)
    _, _, l_glow = build_housing("L", L_CFG, px_scale(D_L), mats, p_l,
                                 mats["emblem_l"], badge_light_power=0.02)
    animate_left_badge(mats["emblem_l"], l_glow)

    build_background(mats, cam)
    build_foreground(mats, cam)
    build_lights()

    sr.comp.setup(sc, glow=0.22, grade="teal_dark", vignette=0.40, grain=0.03,
                  exposure=0.20, saturation=1.38)
    # local grade correction: the reference mids are green-grey/olive, not cyan
    for n in sc.node_tree.nodes:
        if n.type == 'COLORBALANCE':
            n.inputs["Color Lift"].default_value = (0.985, 0.995, 0.998, 1.0)
            n.inputs["Color Gamma"].default_value = (0.95, 1.05, 0.995, 1.0)
            n.inputs["Color Gain"].default_value = (0.985, 1.005, 0.965, 1.0)
    sr.scene.quality("preview")
    bpy.context.scene.frame_set(204)
    sr.scene.save(SAVE)
    print("[n01r2] built", SAVE)
    print("[n01r2] badge R", tuple(round(v, 4) for v in p_r),
          "badge L", tuple(round(v, 4) for v in p_l))


main()
