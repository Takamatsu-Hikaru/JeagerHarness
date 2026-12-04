"""x07_topdown — top-down view of the SEV-02 car roof climbing over the sea. Frames 829-930.

Build:  bash tools/bl.sh shots/x07_topdown/build.py
All tunable numbers are in CONFIG. Scene metres, car local frame: car at origin, long axis X,
roof +Z (asset coords, roof pad z=13.95). Camera fitted from the lead's traced roof-pad corners
at frame 870 (NOTES.md, tools/fitcam.py): loc (-95.6,15.2,110.0), camera-to-world euler
(38.947,12.608,-118.535), 51.39 mm.
"""
import math
import os
import random
import sys

sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy  # noqa: E402
from mathutils import Euler, Vector  # noqa: E402

import sr  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
F0, F1 = 829, 930
ARGS = set(sys.argv[sys.argv.index('--') + 1:]) if '--' in sys.argv else set()
SMOKE = '--nosmoke' not in ARGS
CABLES = '--nocables' not in ARGS

# ------------------------------------------------------------------ CONFIG
LENS = 54.223                 # mm (36 mm sensor)
CAM_LOC = (-110.64, 21.41, 125.04)
CAM_ROT = (38.118, 14.916, -122.36)   # camera-to-world XYZ euler deg
FOCUS = 158.0                  # m: roof pad
FSTOP = 2.8

SUN_ROT = (36.0, 0.0, 54.0)    # from +X,-Y, high (shadows fall to lower-left, as in the film)
SUN_STR = 3.8
SKY_HAZE = 0.55
SKY_STR = 0.32
FOG = 0.00024
GRADE = dict(glow=0.34, vignette=0.14, grain=0.02, exposure=-0.16, saturation=1.06)

SEA_Z = -800.0
SEA_CENTER = (700.0, -250.0)
SEA_SIZE = 9000.0

DECK_Z = -60.0
GROUND_V = 1.8                 # m/frame: everything on the ground falls away as the car climbs
DECK_FALL = 4.5                # extra m/frame for the launch deck: it clears the frame by ~858
ISLAND_LIFT = GROUND_V * (F1 - F0)   # island slabs are placed by their frame-930 image rect
DECK_RECT = (700.0, -240.0, 1500.0, 360.0)   # image px at frame 829

# ------------------------------------------------------------------ scene
sc = sr.scene.reset("x07_topdown", F0, F1)
# the scene default volumetric range ends at 100 m, our smoke sits 100-1000 m out
sc.eevee.use_volume_custom_range = True
sc.eevee.volumetric_start = 1.0
sc.eevee.volumetric_end = 1200.0
PIXF = LENS / 36.0 * 1280.0

CAM_R = Euler([math.radians(a) for a in CAM_ROT], 'XYZ').to_matrix()


def ground_point(px, py, z0):
    d = CAM_R @ Vector(((px - 640.0) / PIXF, (282.0 - py) / PIXF, -1.0))
    C = Vector(CAM_LOC)
    return C + d * ((C.z - z0) / (-d.z))


def at_depth(px, py, depth):
    """World point at `depth` m along the camera view axis for image pixel (px,py)."""
    C = Vector(CAM_LOC)
    fwd = CAM_R @ Vector((0, 0, -1))
    right = CAM_R @ Vector((1, 0, 0))
    up = CAM_R @ Vector((0, 1, 0))
    d = fwd + right * ((px - 640.0) / PIXF) + up * ((282.0 - py) / PIXF)
    return C + d.normalized() * depth


# ------------------------------------------------------------------ materials
def sea_material():
    m = bpy.data.materials.new("sea")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tex = nt.nodes.new("ShaderNodeTexCoord")
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 0.010
    n1.inputs["Detail"].default_value = 7.0
    n1.inputs["Roughness"].default_value = 0.6
    nt.links.new(tex.outputs["Object"], n1.inputs["Vector"])
    n2 = nt.nodes.new("ShaderNodeTexNoise")
    n2.inputs["Scale"].default_value = 0.42
    n2.inputs["Detail"].default_value = 5.0
    n2.inputs["Roughness"].default_value = 0.58
    nt.links.new(tex.outputs["Object"], n2.inputs["Vector"])
    b1 = nt.nodes.new("ShaderNodeBump")
    b1.inputs["Strength"].default_value = 0.25
    b1.inputs["Distance"].default_value = 0.5
    nt.links.new(n1.outputs["Fac"], b1.inputs["Height"])
    b2 = nt.nodes.new("ShaderNodeBump")
    b2.inputs["Strength"].default_value = 0.45
    b2.inputs["Distance"].default_value = 0.05
    nt.links.new(n2.outputs["Fac"], b2.inputs["Height"])
    nt.links.new(b1.outputs["Normal"], b2.inputs["Normal"])
    # tiled wave height texture (generated, tileable) on top
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0 / 13.0, 1.0 / 13.0, 1.0 / 13.0)
    nt.links.new(tex.outputs["Object"], mp.inputs["Vector"])
    img = nt.nodes.new("ShaderNodeTexImage")
    img.image = bpy.data.images.load(os.path.join(HERE, "tex", "waves.png"), check_existing=True)
    img.extension = 'REPEAT'
    img.interpolation = 'Linear'
    nt.links.new(mp.outputs["Vector"], img.inputs["Vector"])
    b3 = nt.nodes.new("ShaderNodeBump")
    b3.inputs["Strength"].default_value = 0.55
    b3.inputs["Distance"].default_value = 0.35
    nt.links.new(img.outputs["Color"], b3.inputs["Height"])
    nt.links.new(b2.outputs["Normal"], b3.inputs["Normal"])
    # fine ripples: tiny noise bump -> the sun breaks into many small glints (film's sea sparkle)
    n3 = nt.nodes.new("ShaderNodeTexNoise")
    n3.inputs["Scale"].default_value = 2.6
    n3.inputs["Detail"].default_value = 4.0
    n3.inputs["Roughness"].default_value = 0.55
    nt.links.new(tex.outputs["Object"], n3.inputs["Vector"])
    b4 = nt.nodes.new("ShaderNodeBump")
    b4.inputs["Strength"].default_value = 0.10
    b4.inputs["Distance"].default_value = 0.06
    nt.links.new(n3.outputs["Fac"], b4.inputs["Height"])
    nt.links.new(b3.outputs["Normal"], b4.inputs["Normal"])
    nt.links.new(b4.outputs["Normal"], bsdf.inputs["Normal"])
    mix = nt.nodes.new("ShaderNodeMixRGB")
    mix.inputs[2].default_value = (0.003, 0.010, 0.011, 1.0)      # deep (lighting barely adds)
    mix.inputs[1].default_value = (0.006, 0.016, 0.018, 1.0)      # wind patches
    nt.links.new(n1.outputs["Fac"], mix.inputs[0])
    nt.links.new(mix.outputs[0], bsdf.inputs["Base Color"])
    rr = nt.nodes.new("ShaderNodeMapRange")
    rr.inputs["From Min"].default_value = 0.30
    rr.inputs["From Max"].default_value = 0.75
    rr.inputs["To Min"].default_value = 0.35
    rr.inputs["To Max"].default_value = 0.55
    nt.links.new(n2.outputs["Fac"], rr.inputs["Value"])
    nt.links.new(rr.outputs[0], bsdf.inputs["Roughness"])
    bsdf.inputs["IOR"].default_value = 1.33
    bsdf.inputs["Specular IOR Level"].default_value = 0.0
    # Self-lit water colour: the film's sea is a deep flat teal with fine white sparkle.
    # Driving it by emission keeps it independent of the (bright, hazy) sky that lights the car.
    base_col = nt.nodes.new("ShaderNodeMixRGB")
    base_col.inputs[2].default_value = (0.062, 0.148, 0.168, 1.0)     # deep teal
    base_col.inputs[1].default_value = (0.090, 0.182, 0.198, 1.0)     # wind-patch teal
    nt.links.new(n1.outputs["Fac"], base_col.inputs[0])
    # sun glitter: sparse high-frequency speckles, patchy so it reads like roughened water
    gn = nt.nodes.new("ShaderNodeTexNoise")
    gn.inputs["Scale"].default_value = 0.55
    gn.inputs["Detail"].default_value = 2.0
    gn.inputs["Roughness"].default_value = 0.5
    nt.links.new(tex.outputs["Object"], gn.inputs["Vector"])
    gmr = nt.nodes.new("ShaderNodeMapRange")
    gmr.inputs["From Min"].default_value = 0.63
    gmr.inputs["From Max"].default_value = 0.77
    gmr.inputs["To Min"].default_value = 0.0
    gmr.inputs["To Max"].default_value = 0.65
    nt.links.new(gn.outputs["Fac"], gmr.inputs["Value"])
    gmp = nt.nodes.new("ShaderNodeMapRange")
    gmp.inputs["From Min"].default_value = 0.35
    gmp.inputs["From Max"].default_value = 0.70
    gmp.inputs["To Min"].default_value = 0.15
    gmp.inputs["To Max"].default_value = 1.0
    nt.links.new(n1.outputs["Fac"], gmp.inputs["Value"])
    gmul = nt.nodes.new("ShaderNodeMath")
    gmul.operation = 'MULTIPLY'
    nt.links.new(gmr.outputs[0], gmul.inputs[0])
    nt.links.new(gmp.outputs[0], gmul.inputs[1])
    glint = nt.nodes.new("ShaderNodeMixRGB")
    glint.inputs[2].default_value = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(base_col.outputs[0], glint.inputs[1])
    nt.links.new(gmul.outputs[0], glint.inputs[0])
    # wave texture modulates the surface brightness (gives the sea its fine directional grain)
    wv = nt.nodes.new("ShaderNodeMapRange")
    wv.inputs["From Min"].default_value = 0.15
    wv.inputs["From Max"].default_value = 0.85
    wv.inputs["To Min"].default_value = 0.86
    wv.inputs["To Max"].default_value = 1.14
    nt.links.new(img.outputs["Color"], wv.inputs["Value"])
    wm = nt.nodes.new("ShaderNodeMixRGB")
    wm.blend_type = 'MULTIPLY'
    wm.inputs[0].default_value = 1.0
    nt.links.new(glint.outputs[0], wm.inputs[1])
    nt.links.new(wv.outputs[0], wm.inputs[2])
    bsdf.inputs["Emission Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(wm.outputs[0], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.45
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    return m


def concrete_material(name, value=0.55):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (value, value * 0.99, value * 0.93, 1.0)
    b.inputs["Roughness"].default_value = 0.86
    return m


# ------------------------------------------------------------------ geometry helpers
def slab_from_px(name, rect, z_top, thickness, mat):
    """Prism whose TOP face projects to the image rect (x0,y0,x1,y1) at height z_top."""
    x0, y0, x1, y1 = rect
    c = [ground_point(x0, y0, z_top), ground_point(x1, y0, z_top),
         ground_point(x1, y1, z_top), ground_point(x0, y1, z_top)]
    verts = [(p.x, p.y, p.z) for p in c] + [(p.x, p.y, p.z - thickness) for p in c]
    faces = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    ob.data.materials.append(mat)
    sc.collection.objects.link(ob)
    return ob


def mark_line(name, p0, p1, width, z, mat):
    d = p1 - p0
    L = d.length
    ob = sr.geo.box(name, (L, width, 0.10), loc=((p0.x + p1.x) / 2, (p0.y + p1.y) / 2, z), mat=mat)
    ob.rotation_euler = (0, 0, math.atan2(d.y, d.x))
    return ob


# ------------------------------------------------------------------ car
car = sr.asset.load("car")
CARCOLL = bpy.data.collections["car"]


def _bsdf(mat):
    if not mat or not mat.use_nodes:
        return None
    return next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)


def scale_base(name, factor, rgb=None):
    """Scale every constant colour reachable from a material's Base Color (per-shot look override)."""
    b = _bsdf(bpy.data.materials.get(name))
    if b is None or not b.inputs["Base Color"].is_linked:
        return
    k = rgb or (factor, factor, factor)
    seen = set()

    def walk(sock, depth):
        if depth > 6 or not sock.is_linked:
            return
        node = sock.links[0].from_node
        if node.name in seen:
            return
        seen.add(node.name)
        for inp in node.inputs:
            if inp.type == 'RGBA':
                if inp.is_linked:
                    walk(inp, depth + 1)
                else:
                    c = inp.default_value
                    inp.default_value = (c[0] * k[0], c[1] * k[1], c[2] * k[2], 1.0)

    for inp in b.inputs["Base Color"].links[0].from_node.inputs:
        if inp.type == 'RGBA':
            if inp.is_linked:
                walk(inp, 1)
            else:
                c = inp.default_value
                inp.default_value = (c[0] * k[0], c[1] * k[1], c[2] * k[2], 1.0)


# Per-shot surface rebuild (DESIGN section 13A): the asset's panel texture reads as a strong
# regular tile grid at this distance; the film shows smooth warm off-white with subtle seams.
def rebuild_surface(name, base_rgb, rough=0.55, noise_large=0.22, noise_fine=6.0,
                    variation=0.14, seam=0.0, seam_scale=0.18, bump=0.06):
    m = bpy.data.materials.get(name)
    if not m:
        return
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tex = nt.nodes.new("ShaderNodeTexCoord")
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = noise_large
    n1.inputs["Detail"].default_value = 3.0
    n1.inputs["Roughness"].default_value = 0.5
    nt.links.new(tex.outputs["Object"], n1.inputs["Vector"])
    n2 = nt.nodes.new("ShaderNodeTexNoise")
    n2.inputs["Scale"].default_value = noise_fine
    n2.inputs["Detail"].default_value = 5.0
    n2.inputs["Roughness"].default_value = 0.55
    nt.links.new(tex.outputs["Object"], n2.inputs["Vector"])
    mr1 = nt.nodes.new("ShaderNodeMapRange")
    mr1.inputs["From Min"].default_value = 0.3
    mr1.inputs["From Max"].default_value = 0.7
    mr1.inputs["To Min"].default_value = 1.0 - variation
    mr1.inputs["To Max"].default_value = 1.0 + variation * 0.5
    nt.links.new(n1.outputs["Fac"], mr1.inputs["Value"])
    mr2 = nt.nodes.new("ShaderNodeMapRange")
    mr2.inputs["From Min"].default_value = 0.3
    mr2.inputs["From Max"].default_value = 0.7
    mr2.inputs["To Min"].default_value = 0.94
    mr2.inputs["To Max"].default_value = 1.04
    nt.links.new(n2.outputs["Fac"], mr2.inputs["Value"])
    c0 = nt.nodes.new("ShaderNodeMixRGB")
    c0.blend_type = 'MULTIPLY'
    c0.inputs[0].default_value = 1.0
    c0.inputs[1].default_value = (*base_rgb, 1.0)
    nt.links.new(mr1.outputs[0], c0.inputs[2])
    c1 = nt.nodes.new("ShaderNodeMixRGB")
    c1.blend_type = 'MULTIPLY'
    c1.inputs[0].default_value = 1.0
    nt.links.new(c0.outputs[0], c1.inputs[1])
    nt.links.new(mr2.outputs[0], c1.inputs[2])
    col_out = c1.outputs[0]
    if seam > 0:
        br = nt.nodes.new("ShaderNodeTexBrick")
        br.inputs["Scale"].default_value = seam_scale
        br.inputs["Mortar Size"].default_value = 0.012
        br.inputs["Brick Width"].default_value = 0.5
        br.inputs["Row Height"].default_value = 0.25
        br.inputs["Color1"].default_value = (0, 0, 0, 1)
        br.inputs["Color2"].default_value = (0, 0, 0, 1)
        br.inputs["Mortar"].default_value = (0, 0, 0, 1)
        nt.links.new(tex.outputs["Object"], br.inputs["Vector"])
        # mortar Fac = 1 on the seam line: multiply the surface colour down there
        sc = nt.nodes.new("ShaderNodeMath")
        sc.operation = 'MULTIPLY'
        sc.inputs[1].default_value = seam
        nt.links.new(br.outputs["Fac"], sc.inputs[0])
        inv = nt.nodes.new("ShaderNodeMath")
        inv.operation = 'SUBTRACT'
        inv.inputs[0].default_value = 1.0
        nt.links.new(sc.outputs[0], inv.inputs[1])
        mixd = nt.nodes.new("ShaderNodeMixRGB")
        mixd.blend_type = 'MULTIPLY'
        mixd.inputs[0].default_value = 1.0
        nt.links.new(col_out, mixd.inputs[1])
        nt.links.new(inv.outputs[0], mixd.inputs[2])
        col_out = mixd.outputs[0]
    nt.links.new(col_out, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Specular IOR Level"].default_value = 0.25
    bmp = nt.nodes.new("ShaderNodeBump")
    bmp.inputs["Strength"].default_value = bump
    bmp.inputs["Distance"].default_value = 0.02
    nt.links.new(n2.outputs["Fac"], bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])


rebuild_surface("car_white", (0.46, 0.44, 0.375), rough=0.58, variation=0.10, seam=0.13,
                seam_scale=0.085, bump=0.04)
rebuild_surface("car_plate_white", (0.42, 0.41, 0.35), rough=0.6, variation=0.09, seam=0.18,
                seam_scale=0.11, bump=0.03)
rebuild_surface("car_pad", (0.060, 0.075, 0.062), rough=0.84, noise_large=0.45,
                noise_fine=60.0, variation=0.22, seam=0.12, seam_scale=0.07, bump=0.12)
_g = bpy.data.materials.get("car_glass")
_b = _bsdf(_g)
if _b:
    _b.inputs["Base Color"].default_value = (0.020, 0.032, 0.030, 1.0)
    _b.inputs["Roughness"].default_value = 0.14
    _b.inputs["Specular IOR Level"].default_value = 0.6
    _b.inputs["Coat Weight"].default_value = 0.5
    _b.inputs["Emission Color"].default_value = (0.020, 0.034, 0.032, 1.0)
    _b.inputs["Emission Strength"].default_value = 1.0

# per-shot glazing trough (DESIGN §13A: the picture first). The film's roof shows a wide dark
# glazed band between the pad's lower-right edge and the pod; the asset only has a narrow strip,
# so a flat decal sits just in front of the shoulder and is only ever seen from this camera.
GLASS = sr.mat.glass_dark("x07_glass")
_b = _bsdf(bpy.data.materials.get("x07_glass"))
if _b:
    _b.inputs["Base Color"].default_value = (0.006, 0.011, 0.011, 1.0)
    _b.inputs["Roughness"].default_value = 0.34
    _b.inputs["Coat Weight"].default_value = 0.15
    _b.inputs["Specular IOR Level"].default_value = 0.35
FRAME = sr.mat.paint("x07_frame_white", (0.55, 0.55, 0.52), rough=0.5, wear=0.2)
YELLOW = sr.mat.paint("x07_hazard", (0.62, 0.42, 0.05), rough=0.55, wear=0.3)

# ------------------------------------------------------------------ ground group (falls away)
ground = bpy.data.objects.new("ground", None)
ground.empty_display_type = 'PLAIN_AXES'
sc.collection.objects.link(ground)

# ------------------------------------------------------------------ sea
sea = sr.geo.box("sea", (SEA_SIZE, SEA_SIZE, 2.0),
                 loc=(SEA_CENTER[0], SEA_CENTER[1], SEA_Z - 1.0), mat=sea_material())
sea.visible_shadow = False
sea.parent = ground

# ------------------------------------------------------------------ offshore base (far, sea level)
CONC = concrete_material("base_concrete", 0.42)
CONC_D = concrete_material("base_concrete_dark", 0.22)
CONC_B = concrete_material("base_building", 0.52)
CONC_L = concrete_material("base_deck_light", 0.62)

SLABS = [   # image rects measured on frame 930; tall piers so their shaded sides read at 1.3 km
    ("pier_a", (700, 110, 1015, 282), 52, 120, CONC),
    ("pier_a2", (772, 60, 905, 196), 66, 100, CONC_B),
    ("pier_a3", (818, 196, 950, 262), 40, 90, CONC_D),
    ("pier_b", (1000, 448, 1215, 546), 42, 120, CONC),
    ("pier_b2", (1062, 494, 1196, 554), 34, 90, CONC_B),
    ("pier_c", (598, 504, 786, 564), 40, 100, CONC),
    ("pier_d", (1122, 286, 1218, 344), 30, 70, CONC_D),
]
for nm, rect, h, th, mat in SLABS:
    ob = slab_from_px(nm, rect, SEA_Z + h + ISLAND_LIFT, th, mat)
    ob.parent = ground
# pale deck strips / buildings standing on the piers (long horizontal lines in the film)
for i, (x0, y0, x1, y1, base, h) in enumerate((
        (712, 196, 990, 224, 52, 5), (726, 236, 940, 254, 52, 3),
        (1016, 468, 1196, 484, 42, 4), (1074, 516, 1184, 528, 34, 3))):
    ob = slab_from_px(f"pier_strip_{i}", (x0, y0, x1, y1), SEA_Z + base + h + ISLAND_LIFT,
                      h, CONC_L)
    ob.parent = ground
for i, (x0, y0, x1, y1, base, h, mat) in enumerate((
        (730, 150, 802, 196, 52, 34, CONC_B),
        (816, 158, 872, 200, 52, 22, CONC_D),
        (1084, 458, 1150, 490, 42, 26, CONC_B),
        (1140, 300, 1194, 334, 30, 18, CONC_B))):
    ob = slab_from_px(f"pier_bld_{i}", (x0, y0, x1, y1), SEA_Z + base + h + ISLAND_LIFT, h, mat)
    ob.parent = ground

RAIL = sr.mat.paint("base_white", (0.72, 0.73, 0.68), rough=0.6)
for i, (x0, y0, x1, y1, base) in enumerate(((706, 128, 1008, 142, 52), (706, 268, 1008, 278, 52),
                                            (1006, 452, 1210, 466, 42))):
    ob = slab_from_px(f"pier_parapet_{i}", (x0, y0, x1, y1), SEA_Z + base + 4 + ISLAND_LIFT, 4, RAIL)
    ob.parent = ground

# masts / antennas (thin bright lines above the base in the film)
for i, (px, py, base, hgt) in enumerate(((890, 196, 52, 130), (1050, 482, 34, 85),
                                         (1160, 310, 30, 60), (760, 214, 52, 48))):
    base_p = ground_point(px, py, SEA_Z + base + ISLAND_LIFT)
    m = sr.geo.tube(f"mast_{i}", base_p, base_p + Vector((0, 0, hgt)), 0.9, 8, mat=RAIL)
    arm = sr.geo.tube(f"mast_arm_{i}", base_p + Vector((-hgt * 0.18, 0, hgt * 0.78)),
                      base_p + Vector((hgt * 0.18, 0, hgt * 0.80)), 0.6, 6, mat=RAIL)
    for _m in (m, arm):
        _m.parent = ground

# ------------------------------------------------------------------ launch deck (near, sweeps away)
deck_mat = concrete_material("deck_concrete", 0.33)
MARK = sr.mat.paint("deck_mark", (0.58, 0.59, 0.55), rough=0.7)
DECK_SHADOW = sr.mat.paint("deck_shadow", (0.12, 0.13, 0.12), rough=0.9)
deck = slab_from_px("deck", DECK_RECT, DECK_Z, 40.0, deck_mat)
marks = []


def deck_poly(name, pts_px, width, mat=MARK, z=DECK_Z + 0.15):
    pts = [ground_point(x, y, z) for x, y in pts_px]
    for i in range(len(pts) - 1):
        if (pts[i] - pts[i + 1]).length > 0.02:
            marks.append(mark_line(f"{name}_{i}", pts[i], pts[i + 1], width, z, mat))


def deck_ellipse(name, cx, cy, rx, ry, rot_deg, width, mat=MARK, n=64):
    ca, sa = math.cos(math.radians(rot_deg)), math.sin(math.radians(rot_deg))
    pts = []
    for k in range(n + 1):
        a = 2.0 * math.pi * k / n
        ex, ey = rx * math.cos(a), ry * math.sin(a)
        pts.append((cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
    deck_poly(name, pts, width, mat)


# the film's launch deck: a big white handling-loop / racetrack with duplicate lanes, plus
# approach roads; motion-smeared in the moving shot
for k, (rx, ry, w) in enumerate(((235, 118, 1.7), (272, 137, 1.2), (330, 166, 0.9), (392, 198, 0.9))):
    deck_ellipse(f"deck_loop_{k}", 1090, 132, rx, ry, -12, w)
# a couple of approach roads and one lane band
for i, pts in enumerate((((600, 80), (1290, 320)), ((700, 30), (1290, 200)),
                         ((560, 260), (1290, 520)))):
    deck_poly(f"deck_road_{i}", list(pts), 1.6)
for i in range(3):
    x0 = 640 + i * 110
    deck_poly(f"deck_lane_{i}", [(x0, 500), (x0 + 330, -160)], 0.9)
# dark panel seams / shadow bands
for i in range(4):
    y = 30 + i * 90
    deck_poly(f"deck_seam_{i}", [(-200, y), (1500, y + 180)], 2.0, DECK_SHADOW)
sh = slab_from_px("deck_shadow", (680, 110, 1280, 310), DECK_Z + 0.25, 0.10, DECK_SHADOW)
sh.parent = deck
for m in marks:
    m.parent = deck
deck.parent = ground
deck.location = (0, 0, 0)
deck.keyframe_insert("location", frame=F0)
deck.location = (0, 0, -DECK_FALL * (F1 - F0))
deck.keyframe_insert("location", frame=F1)
deck.location = (0, 0, 0)
for fc in deck.animation_data.action.fcurves:
    for kp in fc.keyframe_points:
        kp.interpolation = 'LINEAR'
# the whole ground falls away as the car climbs
ground.location = (0, 0, 0)
ground.keyframe_insert("location", frame=F0)
ground.location = (0, 0, -GROUND_V * (F1 - F0))
ground.keyframe_insert("location", frame=F1)
ground.location = (0, 0, 0)
for fc in ground.animation_data.action.fcurves:
    for kp in fc.keyframe_points:
        kp.interpolation = 'LINEAR'

# ------------------------------------------------------------------ cables
CABLE_MAT = sr.mat.paint("cable_dark_metal", (0.035, 0.035, 0.04), rough=0.55)
ORANGE = sr.mat.paint("cable_orange", (0.62, 0.15, 0.035), rough=0.40)
BRASS = sr.mat.paint("cable_brass", (0.45, 0.32, 0.12), rough=0.32)


def cable(name, p0, p1, radius, mat, speed=0.0, verts=12, ext=0.0):
    if ext:
        d0 = (p1 - p0).normalized()
        p0 = p0 - d0 * ext
        p1 = p1 + d0 * ext
    ob = sr.geo.tube(name, p0, p1, radius, verts, mat=mat)
    if speed:
        d = (p1 - p0).normalized()
        ob.location = p0
        ob.keyframe_insert("location", frame=F0)
        ob.location = p0 - d * speed * (F1 - F0)
        ob.keyframe_insert("location", frame=F1)
        ob.location = p0
        for fc in ob.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
    return ob


# guide cables through the four pod sleeves (thin, sharp, run up past the camera)
for tag in "ABCD":
    e = bpy.data.objects.get("guide_" + tag)
    if e is None:
        continue
    p = e.matrix_world.translation
    cable("guide_cable_" + tag, p + Vector((0, 0, -1200)), p + Vector((0, 0, 95)), 0.16, CABLE_MAT, 0.8)

# near cables: soft-edged tubes fake the strong motion blur of the close strands
def soft_material(name, rgb, alpha_core=0.9):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = (*rgb, 1.0)
    b.inputs["Roughness"].default_value = 0.55
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], inv.inputs[1])
    pw = nt.nodes.new("ShaderNodeMath")
    pw.operation = 'POWER'
    pw.inputs[1].default_value = 1.6
    nt.links.new(inv.outputs[0], pw.inputs[0])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = 'MULTIPLY'
    mul.inputs[1].default_value = alpha_core
    nt.links.new(pw.outputs[0], mul.inputs[0])
    nt.links.new(mul.outputs[0], b.inputs["Alpha"])
    nt.links.new(b.outputs[0], out.inputs["Surface"])
    m.surface_render_method = 'BLENDED'
    m.use_backface_culling = False
    return m


def soft_cable(name, a, b, dep, r_core, r_halo, mat_core, halo_rgb, speed, ext=300, halo_alpha=0.55):
    p0 = at_depth(a[0], a[1], dep)
    p1 = at_depth(b[0], b[1], dep + 6)
    d = (p1 - p0).normalized()
    p0 = p0 - d * ext
    p1 = p1 + d * ext
    halo = sr.geo.tube(name + "_halo", p0, p1, r_halo, 10, mat=soft_material(name + "_halom", halo_rgb, halo_alpha))
    halo.visible_shadow = False
    core = cable(name, p0, p1, r_core, mat_core, 0.0, verts=10)
    for ob in (halo, core):
        ob.location = p0
        ob.keyframe_insert("location", frame=F0)
        ob.location = p0 - d * speed * (F1 - F0)
        ob.keyframe_insert("location", frame=F1)
        ob.location = p0
        for fc in ob.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
    return core


# near cables, positions read off frame 870 (grid overlay in tools/ref870_grid.jpg).
# The guide bundle crosses at (840,250) -> (1200,0); in the film it is a grey-white band plus a
# thin orange-red strand and two dark ones, all near the car's depth so they stay fairly sharp.
def bundle(prefix, a, b, dep, strands):
    for i, (off_px, rc, rh, mat, rgb) in enumerate(strands):
        d = Vector((b[0] - a[0], b[1] - a[1]))
        L = d.length
        n = Vector((-d.y, d.x)) / L * off_px
        soft_cable(f"{prefix}_{i}", (a[0] + n.x, a[1] + n.y), (b[0] + n.x, b[1] + n.y),
                   dep, rc, rh, mat, rgb, 0.0, ext=500)


# orange-red guide cable bundle through the pod-C corner: one bright strand with a pale
# grey companion band to its upper-left (as in the film)
bundle("cable_orange", (700, 420), (1250, -60), 168, [
    (0, 0.085, 0.28, ORANGE, (0.46, 0.12, 0.035)),
    (-16, 0.13, 0.55, CABLE_MAT, (0.46, 0.47, 0.44)),
])
# a second, softer cable at the very top right, out of focus
bundle("cable_top", (960, 30), (1290, -150), 210, [
    (0, 0.09, 0.30, ORANGE, (0.32, 0.09, 0.03)),
])
# dark strands from the upper left down through the pod-A area (thin and sharp-ish)
bundle("cable_dark", (20, 70), (470, 360), 158, [
    (0, 0.07, 0.18, CABLE_MAT, (0.05, 0.05, 0.055)),
    (18, 0.055, 0.14, CABLE_MAT, (0.04, 0.04, 0.045)),
])
# a warmer cable low across the frame, half lost in the smoke (only at the start)
bundle("cable_low", (330, 600), (760, 470), 172, [
    (0, 0.06, 0.18, ORANGE, (0.30, 0.09, 0.03)),
])

# the launch tower / tether assembly at the left edge: pale bars, far out of focus
for i, (a, b, dep, rc, rh, sp) in enumerate((((-90, -200), (150, 760), 34, 0.30, 1.05, 0.5),
                                             ((30, -200), (235, 760), 41, 0.22, 0.85, 0.4),
                                             ((-30, 220), (120, 800), 29, 0.26, 0.95, 0.6),
                                             ((120, -120), (285, 620), 47, 0.16, 0.70, 0.3),
                                             ((-160, -80), (60, 700), 52, 0.20, 0.80, 0.4))):
    soft_cable(f"tether_{i}", a, b, dep, rc, rh, CABLE_MAT, (0.55, 0.57, 0.55), sp, ext=200, halo_alpha=0.22)

# brass-fitted cable cluster near pod A (top-left) and by pod C
for i, (px, py, dep) in enumerate(((210, 50, 120), (255, 90, 118), (300, 30, 116), (330, 120, 122))):
    p = at_depth(px, py, dep)
    q = at_depth(px - 260, py - 380, dep + 30)
    cable(f"brass_cable_{i}", p, q, 0.18, CABLE_MAT if i % 2 else BRASS, 0.0)
    col = sr.geo.cyl(f"brass_collar_{i}", 0.5, 1.6, loc=p, rot=(0, 0, 0), verts=14, mat=BRASS)
    col.rotation_mode = 'QUATERNION'
    col.rotation_quaternion = (q - p).to_track_quat('Z', 'Y')

# ------------------------------------------------------------------ camera
cam = sr.cam.make("cam", lens=LENS, sensor=36.0)
keys = []
for f, (dx, dy) in ((F0, (0.0, 0.0)), ((F0 + F1) // 2, (0.08, 0.03)), (F1, (0.18, 0.06))):
    keys.append(dict(f=f, loc=(CAM_LOC[0] + dx, CAM_LOC[1] + dy, CAM_LOC[2]),
                     rot=CAM_ROT, focus=FOCUS, fstop=FSTOP, interp="LINEAR"))
sr.cam.set_keys(cam, keys)


# ------------------------------------------------------------------ steam / smoke (sprite cards)
def build_smoke():
    tex_cloud = os.path.join(HERE, "tex", "smokebank.png")
    tex_cloud2 = os.path.join(HERE, "tex", "smokebank2.png")
    tex_puff = os.path.join(HERE, "tex", "puff.png")
    tex_steam = os.path.join(HERE, "tex", "steam.png")

    def card_mat(name, tex, strength=1.0, tint=(1, 1, 1)):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        uvn = nt.nodes.new("ShaderNodeTexCoord")
        im = nt.nodes.new("ShaderNodeTexImage")
        im.image = bpy.data.images.load(tex, check_existing=True)
        im.extension = 'CLIP'
        nt.links.new(uvn.outputs["UV"], im.inputs["Vector"])
        em = nt.nodes.new("ShaderNodeEmission")
        mul = nt.nodes.new("ShaderNodeMixRGB")
        mul.blend_type = 'MULTIPLY'
        mul.inputs[0].default_value = 1.0
        nt.links.new(im.outputs["Color"], mul.inputs[1])
        mul.inputs[2].default_value = (*tint, 1.0)
        nt.links.new(mul.outputs[0], em.inputs["Color"])
        em.inputs["Strength"].default_value = strength
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(im.outputs["Alpha"], mix.inputs[0])
        nt.links.new(tr.outputs[0], mix.inputs[1])
        nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])
        m.surface_render_method = 'DITHERED'
        m.use_backface_culling = False
        return m

    def card(name, rect, depth, tex, strength=1.0, tint=(1, 1, 1), parent=None, drift=None):
        if len(rect) == 4 and isinstance(rect[0], (tuple, list)):
            corners = [(float(a), float(b)) for a, b in rect]     # already 4 pixel corners
        else:
            x0, y0, x1, y1 = rect
            corners = [(x0, y1), (x1, y1), (x1, y0), (x0, y0)]   # UV (0,0),(1,0),(1,1),(0,1)
        q = sr.proj.quad_at(name, cam, F0, corners, depth, mat=card_mat(name + "_mat", tex, strength, tint))
        if parent is not None:
            q.parent = parent
        if drift is not None:
            base = Vector(q.location)
            q.location = base
            q.keyframe_insert("location", frame=F0)
            q.location = base + Vector(drift)
            q.keyframe_insert("location", frame=F1)
            q.location = base
            for fc in q.animation_data.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = 'LINEAR'
        return q

    # launch smoke: overlapping cumulus puffs (bright crowns, grey undersides) in a dense mass
    tex_wall = os.path.join(HERE, "tex", "smokewall.png")

    def puffs(name, spots, dep, seed, strength=1.1, tint=(0.93, 0.94, 0.92)):
        rng = random.Random(seed)
        for i, (px, py, w, h) in enumerate(spots):
            card(f"{name}_{i}", (px - w / 2, py - h / 2, px + w / 2, py + h / 2),
                 dep + rng.uniform(-25, 25), tex_puff, strength * rng.uniform(0.85, 1.15),
                 tint, None, (0, 0, -30))

    # lower-left mass (dominant at 829)
    puffs("smk_LL", ((-30, 500, 460, 340), (120, 430, 380, 300), (230, 520, 420, 330),
                     (330, 470, 340, 270), (60, 590, 460, 330), (190, 610, 400, 300),
                     (380, 570, 360, 280), (20, 380, 320, 250), (270, 380, 300, 230),
                     (-80, 430, 380, 300), (150, 500, 420, 320), (300, 520, 400, 300),
                     (90, 340, 300, 230), (420, 520, 320, 250), (250, 460, 340, 260)),
          200, 11, 1.0)
    # left edge, and the lower strip
    puffs("smk_Le", ((-40, 340, 300, 260), (40, 460, 320, 300), (-60, 560, 340, 280),
                     (120, 560, 300, 240)), 250, 37, 0.8, (0.9, 0.92, 0.9))
    puffs("smk_B", ((470, 590, 320, 240), (590, 570, 300, 220), (700, 610, 300, 220),
                    (820, 560, 300, 220)), 235, 51, 1.0)
    # vapour round pod C / right
    puffs("smk_R", ((900, 470, 280, 220), (990, 520, 260, 210), (850, 400, 230, 180),
                    (1050, 500, 220, 180)), 245, 67, 0.65)
    # faint smoke behind the car top-centre at the start
    puffs("smk_T", ((780, 40, 300, 220), (900, 70, 280, 200), (700, 10, 240, 180)),
          320, 83, 0.5, (0.93, 0.94, 0.92))

    # booster exhaust glow under pod C (orange core seen through the vapour)
    tex_glow = os.path.join(HERE, "tex", "glow.png")
    card("exhaust_glow", (880, 300, 1010, 420), 150, tex_glow, 0.75, (1.0, 1.0, 1.0))
    card("exhaust_glow2", (820, 380, 900, 460), 148, tex_glow, 0.35, (1.0, 1.0, 1.0))

    # sea clouds (small, far, nearly stationary)
    for i, (rect, dep) in enumerate((((1040, 430, 1140, 500), 1150),
                                     ((940, 480, 1030, 545), 1050),
                                     ((1150, 380, 1235, 440), 1250))):
        card(f"seacloud_{i}", rect, dep, tex_puff, 0.9, (1.0, 1.0, 1.0))

    # steam jets: pod C (main), pod A, pod B
    jd = Vector((300.0, 210.0)).normalized()
    jp = Vector((-jd.y, jd.x))
    S = Vector((905.0, 350.0)); T = Vector((1170.0, 545.0))
    w = 40.0
    jet = [tuple(S - jp * w), tuple(T - jp * w), tuple(T + jp * w), tuple(S + jp * w)]
    card("steam_C", jet, 170, tex_steam, 1.3, (1, 1, 1), drift=(0, 0, -6))
    card("steam_A", (160, 20, 310, 160), 152, tex_steam, 0.8, (1, 1, 1))
    card("steam_B", (520, 470, 730, 650), 148, tex_steam, 0.95, (1, 1, 1), drift=(0, 0, -8))
    # small puffs curling round pod C (film has a white corkscrew trail)
    for i, (rect, dep) in enumerate((((880, 300, 960, 370), 158), ((950, 355, 1040, 430), 165),
                                     ((1010, 420, 1110, 500), 175), ((760, 430, 840, 500), 160))):
        card(f"puff_C{i}", rect, dep, tex_puff, 0.9, (1.0, 1.0, 1.0))


if SMOKE:
    build_smoke()

# ------------------------------------------------------------------ light / grade
sc.view_settings.view_transform = 'AgX'
nt = sr.look.day(sc, sun_rot_deg=SUN_ROT, key=SUN_STR, haze=SKY_HAZE, sky_strength=SKY_STR,
                 fog=FOG, glow=GRADE["glow"], vignette=GRADE["vignette"], grain=GRADE["grain"],
                 exposure=GRADE["exposure"], haze_rgb=(0.105, 0.155, 0.165))
hs = nt.nodes.get("saturation")
if hs:
    hs.inputs["Saturation"].default_value = GRADE["saturation"]
cb = nt.nodes.get("grade_neutral")
if cb:
    # flatter and warmer than the stock day grade: raised warm-grey blacks, warm highlights,
    # blue pulled down (the film's midtones are olive-grey, not cyan)
    cb.inputs["Color Lift"].default_value = (0.972, 0.972, 0.962, 1.0)
    cb.inputs["Color Gamma"].default_value = (0.975, 1.045, 1.0, 1.0)
    cb.inputs["Color Gain"].default_value = (1.035, 1.0, 0.95, 1.0)

sr.scene.save(os.path.join(HERE, "scene.blend"))
print("[x07] built")
