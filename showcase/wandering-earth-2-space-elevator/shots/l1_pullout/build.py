"""l1_pullout (1595-1757): window macro -> pull back along the SEV-02 hull -> full car with firing pods.

Camera: per-frame PnP solve from the hull SfM model (tools/densify_cam.py -> cam_dense.json), car frame.
The shared car supplies the hull, panel relief, modules, belly and pod faces. The shot
adds the cabin, guides, aft exhaust fairings, fire, illuminated slipstream, debris and optics.
run: bash tools/bl.sh shots/l1_pullout/build.py
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import sr  # noqa: E402

sys.path.insert(0, r"D:\Craft\projects\shot-replica\shots\l1_pullout")
import r3_vapour  # noqa: E402
import r4_fx  # noqa: E402

SHOT = r"D:\Craft\projects\shot-replica\shots\l1_pullout"
F0, F1 = 1595, 1757
ZC = 0.95                        # car asset build shift (pre-shift numbers in assets/car/build.py + ZC)

# ----------------------------------------------------------------------------- tunables
# light
SUN_ROT = (38, 0, 125)           # shines from +X,+Y,+Z (image left/front/up), elevation 52 deg
SUN_KEY = 6.0
SUN_KEY_LATE = 10.5            # space phase: pods read sunlit white (film pod A 176-191)
SUN_EARLY_SHINE = (0.60, -0.51, -0.70)
SUN_SWITCH = (1688, 1706)
FILL, RIM = 0.06, 0.08
GLOW, VIGNETTE, GRAIN = 0.6, 0.3, 0.02
HAZE_RGB = (0.20, 0.245, 0.235)  # linear veil colour of the early hazy phase
HAZE_KEYS = [(1595, 0.05), (1630, 0.04), (1655, 0.072), (1683, 0.062), (1705, 0.0)]
# porthole module (triangulated: glass 17.06..18.78 x 6.23..7.13 z, face Y 16.45)
MOD_X, MOD_Z = 17.9, 6.67
MOD_W, MOD_H, MOD_R = 2.42, 2.45, 0.38
MOD_YF, MOD_YB = 16.45, 14.4
BEZ_W, BEZ_H, BEZ_R = 2.0, 1.12, 0.32      # bezel mouth on the front face
GL_W, GL_H, GL_R = 1.70, 0.84, 0.18          # glass
GL_Y = 16.16
# window band
DZ_WIN = -0.22                   # real windows sit lower than the asset's (anchor check 1643/1667)
GRID_PITCH = 0.12
GRID_BUMP, GRID_GROOVE = 0.2, 0.38      # fine low-contrast plating grid (film 1613)
HULL_WEAR = 0.6
DZ_CARGO = -0.25                 # cargo plates / rails / brackets sit lower in the film (1649, 1667, 1691)
# cables
CABLE_R, CABLE_RING = 0.36, 2.0
CABLE_Z = (-600.0, 600.0)
FAR_CABLES = [(-48.0, -787.0), (33.0, -596.0), (-140.0, -700.0), (120.0, -820.0), (-260, -900), (240, -650)]
# fire
FLAME = dict(length=28.0, radius=1.88, rgb=(1.0, 0.25, 0.045), strength=2.2)
COLUMN = dict(length=78.0, radius=0.73)
NOZZLE_X, NOZZLE_Y, NOZZLE_Z = (34.6, 39.3), 11.4, -5.7
POD_CUT_Z = -5.6
COLUMN_EMIT, COLUMN_ALPHA = 0.96, 0.97
POD_LIGHT_W = 7200.0
GLOW_LIGHT_W = 25000.0              # 1685-1709 orange glow rising from the bottom corners
CHAMFER_BOUNCE_W = 95.0
# early hazy phase: soft fill (bounce x key) and a lifted grade, fading into the space look
FILL_KEYS = [(1595, 0.08), (1640, 0.05), (1665, 0.08), (1700, 0.055), (1712, 0.05)]
# vapour / smoke volumes: (name, centre, size, density, drift m/s, visible frames)
VAPOUR = [   # chains of overlapping lobes (spacing 0.45 x lobe height) read as streaming vapour veils
    # (name, top centre, lobe size, density, drift m/s, visible frames, lobe count, rgb)
    ("vap_module", (21.0, 18.0, 7.5), (3.5, 4.0, 5.0), 0.048, (0, 0, -3.0), (1595, 1650), 2, (0.5, 0.55, 0.55)),
    ("vap_left", (23.0, 17.2, 8.0), (6.0, 4.2, 9.0), 0.052, (0, 0, -6.0), (1640, 1708), 4, (0.32, 0.38, 0.36)),
    ("vap_roof", (12.0, 10.0, 14.1), (19.0, 9.0, 3.3), 0.050, (0, 0, -4.0), (1665, 1700), 2, (0.53, 0.58, 0.56)),
]
# lens
FOCUS_KEYS = [(1595, (17.95, 16.2, 6.67)), (1628, (17.6, 16.3, 6.67)), (1665, (12.0, 16.0, 6.5)),
              (1700, (2.0, 14.0, 2.0)), (1757, (0.0, 5.0, -2.0))]
# motion-blur shutter: the film's macro part is crisp although the solved camera jitters frame to
# frame (rivets at 1613 stay sharp) -> short shutter early, full 0.5 once the car is far and moving fast
SHUTTER_KEYS = [(1595, 0.08), (1690, 0.12), (1712, 0.5)]
FSTOP_KEYS = [(1595, 1.35), (1613, 1.8), (1625, 3.5), (1660, 8.0), (1700, 16.0)]

RNG = random.Random(11)


# ----------------------------------------------------------------------------- helpers
def key_socket(sock, keys):
    for f, v in keys:
        sock.default_value = v
        sock.keyframe_insert("default_value", frame=f)


def obj(name):
    o = bpy.context.scene.objects.get(name)
    if o is None:
        raise RuntimeError(f"[l1] missing object {name}")
    return o


def link(o):
    bpy.context.scene.collection.objects.link(o)
    return o


def mesh_obj(name, verts, faces, mat=None, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.validate()
    me.update()
    if smooth:
        me.shade_smooth()
    o = bpy.data.objects.new(name, me)
    if mat:
        me.materials.append(mat)
    return link(o)


def rr_loop(w, h, r, seg=6):
    """Rounded rectangle (x, z) points, CCW, centred at 0; same count for any size."""
    r = min(r, w / 2 - 1e-3, h / 2 - 1e-3)
    pts = []
    for cx, cz, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg)
            pts.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    return pts


def loft_loops(name, loops, mat, cap_last=False, smooth=True):
    """loops: list of [(x,y,z)...] with equal counts; bridged in order (open tube); optional cap on last."""
    n = len(loops[0])
    verts = [v for lp in loops for v in lp]
    faces = []
    for i in range(len(loops) - 1):
        a, b = i * n, (i + 1) * n
        for k in range(n):
            k2 = (k + 1) % n
            faces.append((a + k, a + k2, b + k2, b + k))
    if cap_last:
        faces.append(tuple(range((len(loops) - 1) * n, len(loops) * n)))
    return mesh_obj(name, verts, faces, mat, smooth)


def node_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    return m, nt, out


# ----------------------------------------------------------------------------- materials
def mat_module():
    """Dark grey worn paint of the porthole module: grime, edge wear, vertical streaks."""
    m, nt, out = node_mat("l1_module_dark")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 3.0
    n1.inputs["Detail"].default_value = 8.0
    n1.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (14.0, 14.0, 1.2)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    n2 = nt.nodes.new("ShaderNodeTexNoise")
    n2.inputs["Scale"].default_value = 2.0
    n2.inputs["Detail"].default_value = 4.0
    nt.links.new(mp.outputs[0], n2.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.3
    ramp.color_ramp.elements[0].color = (0.016, 0.018, 0.019, 1)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = (0.05, 0.055, 0.055, 1)
    nt.links.new(n1.outputs["Fac"], ramp.inputs[0])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = 'RGBA'
    mix.blend_type = 'MULTIPLY'
    nt.links.new(n2.outputs["Fac"], mix.inputs["Factor"])
    nt.links.new(ramp.outputs[0], mix.inputs["A"])
    mix.inputs["B"].default_value = (0.75, 0.78, 0.78, 1)
    nt.links.new(mix.outputs["Result"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.58
    b.inputs["Specular IOR Level"].default_value = 0.6
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.15
    nt.links.new(n1.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs[0], b.inputs["Normal"])
    nt.links.new(b.outputs[0], out.inputs["Surface"])
    return m


def mat_glass():
    """See-through porthole glass: tinted transparency + fresnel reflection."""
    m, nt, out = node_mat("l1_porthole_glass")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (0.55, 0.62, 0.62, 1)
    gl = nt.nodes.new("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = 0.06
    gl.inputs["Color"].default_value = (0.9, 0.95, 0.95, 1)
    fr = nt.nodes.new("ShaderNodeFresnel")
    fr.inputs["IOR"].default_value = 1.6
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(fr.outputs[0], mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(gl.outputs[0], mx.inputs[2])
    # Broad skylight reflection in the dusty pane; rises as the car crosses the vapour.
    veil = nt.nodes.new("ShaderNodeEmission")
    veil.inputs["Color"].default_value = (0.54, 0.72, 0.65, 1)
    key_socket(veil.inputs["Strength"], [(1595, 0.029), (1613, 0.067), (1631, 0.042), (1660, 0.002)])
    add = nt.nodes.new("ShaderNodeAddShader")
    nt.links.new(mx.outputs[0], add.inputs[0])
    nt.links.new(veil.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out.inputs["Surface"])
    m.surface_render_method = 'DITHERED'
    return m


def add_fine_grid(m, pitch, bump_strength, groove_dark, axes=("X", "Z")):
    """Overlay a fine pillow square grid (film plating) on an existing Principled material: grooves
    darken the base colour by groove_dark and add a bump chained after the material's own bump."""
    nt = m.node_tree
    bsdf = [n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"][0]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])

    def math_(op, a, b=None):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if hasattr(v, "is_output"):
                nt.links.new(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n.outputs[0]

    def cell(c):
        f = math_('FRACT', math_('DIVIDE', c, pitch))
        d = math_('ABSOLUTE', math_('SUBTRACT', f, 0.5))
        e = math_('MINIMUM', math_('MULTIPLY', math_('SUBTRACT', 0.5, d), 10.0), 1.0)
        return math_('POWER', e, 0.6)
    h = math_('MULTIPLY', cell(sep.outputs[axes[0]]), cell(sep.outputs[axes[1]]))
    # colour: multiply by (1 - groove_dark * (1 - h))
    fac = math_('SUBTRACT', 1.0, math_('MULTIPLY', groove_dark, math_('SUBTRACT', 1.0, h)))
    src = bsdf.inputs["Base Color"].links[0].from_socket if bsdf.inputs["Base Color"].links else None
    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = 'RGBA'
    mul.blend_type = 'MULTIPLY'
    mul.inputs[0].default_value = 1.0
    if src is not None:
        nt.links.new(src, mul.inputs[6])
    else:
        mul.inputs[6].default_value = bsdf.inputs["Base Color"].default_value
    nt.links.new(fac, mul.inputs[7])
    nt.links.new(mul.outputs[2], bsdf.inputs["Base Color"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = bump_strength
    bp.inputs["Distance"].default_value = 0.01
    nt.links.new(h, bp.inputs["Height"])
    if bsdf.inputs["Normal"].links:
        nt.links.new(bsdf.inputs["Normal"].links[0].from_socket, bp.inputs["Normal"])
    nt.links.new(bp.outputs[0], bsdf.inputs["Normal"])
    return m


def mat_grid():
    """Window-band plating (film 1595-1631): worn off-white, fine low-contrast pillow grid, grime."""
    m = sr.mat.hull_white("l1_grid_plate", wear=0.55, panel=1.0)
    return add_fine_grid(m, GRID_PITCH, GRID_BUMP, GRID_GROOVE)


def mat_flat(name, rgb, rough=0.5, emit=0.0):
    m, nt, out = node_mat(name)
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = emit
    nt.links.new(b.outputs[0], out.inputs["Surface"])
    return m


# ----------------------------------------------------------------------------- car load
def load_car():
    """Load the car; give the scene copies the asset's clean names (the appended template objects
    would otherwise keep them and the copies get .001)."""
    root = sr.asset.load("car")
    tpl = [c for c in bpy.data.collections if c.get("sr_template") == "__src__car"][0]
    names = set(o.name for o in tpl.all_objects)
    for o in tpl.all_objects:
        o.name = "tpl~" + o.name
    for o in root.children_recursive:
        base = o.name
        if len(base) > 4 and base[-4] == "." and base[-3:].isdigit():
            base = base[:-4]
        if base in names:
            o.name = base
    bpy.context.view_layer.update()
    return root


# ----------------------------------------------------------------------------- porthole modules
def build_module(sx, interior):
    """Dark rounded porthole module on the window band end (sx=+1: +X end, image left)."""
    md = mat_module()
    x0 = sx * MOD_X

    def loop(w, h, r, y, dx=0.0):
        return [(x0 + px, y, MOD_Z + pz) for px, pz in rr_loop(w, h, r)]
    loops = [loop(MOD_W, MOD_H, MOD_R, MOD_YB), loop(MOD_W, MOD_H, MOD_R, MOD_YF - 0.1),
             loop(MOD_W - 0.08, MOD_H - 0.08, MOD_R - 0.04, MOD_YF - 0.01),
             loop(MOD_W - 0.16, MOD_H - 0.16, MOD_R - 0.06, MOD_YF),
             loop(BEZ_W + 0.08, BEZ_H + 0.08, BEZ_R + 0.04, MOD_YF),
             loop(BEZ_W, BEZ_H, BEZ_R, MOD_YF - 0.04),
             loop(BEZ_W - 0.12, BEZ_H - 0.12, BEZ_R - 0.05, MOD_YF - 0.12),
             loop(GL_W + 0.14, GL_H + 0.14, GL_R + 0.06, GL_Y + 0.06),
             loop(GL_W + 0.02, GL_H + 0.02, GL_R, GL_Y + 0.01),
             loop(GL_W, GL_H, GL_R, GL_Y - 0.12)]
    body = loft_loops(f"l1_module_{'px' if sx > 0 else 'nx'}", loops, md)
    gm = mat_glass() if interior else sr.mat.glass_dark("car_glass")
    gl = loft_loops(f"l1_module_glass_{'px' if sx > 0 else 'nx'}", [loop(GL_W + 0.01, GL_H + 0.01, GL_R, GL_Y),
                                                                     loop(0.001, 0.001, 0.0, GL_Y)], gm, smooth=False)
    red = sr.mat.paint("l1_tri_red", (0.30, 0.015, 0.01), wear=0.4)
    tris = []
    for dz, flip in ((0.8, -1), (-0.8, 1)):
        h = 0.085
        v = [(x0 - 0.06, MOD_YF + 0.004, MOD_Z + dz - flip * h / 2), (x0 + 0.06, MOD_YF + 0.004, MOD_Z + dz - flip * h / 2),
             (x0, MOD_YF + 0.004, MOD_Z + dz + flip * h / 2)]
        tris.append(mesh_obj("l1_mod_tri", v, [(0, 1, 2)], red))
    lab = sr.geo.label("725A", 0.055, loc=(x0 - sx * 0.42, MOD_YF + 0.003, MOD_Z - 0.68), rot=(90, 0, 180),
                       mat=sr.mat.paint("l1_stencil_grey", (0.35, 0.36, 0.36)))
    lab.rotation_euler = (math.radians(90), 0, math.radians(180))
    lab.visible_shadow = False   # sits on the flat face below the bezel; no floating shadow
    out = [body, gl] + tris + [lab]
    if interior:
        out += build_cabin(x0)
    return out


def build_cabin(x0):
    """Recessed flight deck behind the +X glass, seen across the two equipment bays."""
    dark = mat_flat("l1_cabin_dark", (0.038, 0.045, 0.043), 0.85, emit=0.055)
    seat = mat_flat("l1_cabin_seat", (0.046, 0.055, 0.053), 0.88)
    alloy = mat_flat("l1_cabin_equipment", (0.14, 0.16, 0.15), 0.72, emit=0.33)
    cloth = mat_flat("l1_suit", (0.155, 0.173, 0.157), 0.88, emit=0.08)
    out = []
    # room shell (inward faces): x 16.75..19.05, y 12.3..GL_Y, z 5.75..7.6
    xa, xb, ya, yb, za, zb = x0 - 1.15, x0 + 1.15, 12.3, GL_Y - 0.13, MOD_Z - 0.92, MOD_Z + 0.93
    v = [(xa, ya, za), (xb, ya, za), (xb, yb, za), (xa, yb, za), (xa, ya, zb), (xb, ya, zb), (xb, yb, zb), (xa, yb, zb)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (3, 0, 4, 7)]   # no front face; normals inward-ish
    room = mesh_obj("l1_cabin_room", v, f, dark)
    out.append(room)
    def cushion(name, loc, radii, tilt, mat):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=1)
        bmesh.ops.scale(bm, verts=bm.verts, vec=radii)
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        me.shade_smooth()
        me.materials.append(mat)
        o = link(bpy.data.objects.new(name, me))
        o.location = loc
        o.rotation_euler.y = math.radians(tilt)
        out.append(o)

    # The near seat's shoulders interrupt the distant seat/headrest silhouettes.
    for sx_, sy_, top in ((18.04, 14.69, -0.37), (17.39, 14.26, -0.31), (18.34, 13.62, -0.1)):
        cushion("l1_seat_back", (sx_, sy_, MOD_Z + top - 0.27), (0.24, 0.12, 0.34), -7, seat)
        cushion("l1_headrest", (sx_, sy_, MOD_Z + top), (0.145, 0.095, 0.13), -7, seat)
    cx, cy, cz = 17.48, 14.77, MOD_Z - 0.12
    cushion("l1_flight_suit", (cx, cy, cz - 0.45), (0.19, 0.115, 0.285), -12, cloth)
    cushion("l1_flight_helmet", (cx-0.055, cy, cz - 0.14), (0.107, 0.10, 0.116), -10, dark)
    visor = mat_flat("l1_visor", (0.087, 0.072, 0.061), 0.32)
    cushion("l1_helmet_visor", (cx-.06, cy+.08, cz-.14), (.084,.033,.048), -10, visor)
    out.append(sr.geo.box("l1_chest_pack", (.17,.045,.084), loc=(cx+.012,cy+.103,cz-.41),
                          rot=(-5,10,7), bevel=.016, mat=alloy))
    for side in (-1, 1):
        cushion("l1_sleeve", (cx + side * 0.161, cy + 0.03, cz - 0.43),
                (0.068, 0.08, 0.171), side * -16, cloth)
        cushion("l1_shoulder_pad", (cx + side*.135-.025, cy, cz-.29), (.088,.09,.074), side*18, seat)
        out.append(sr.geo.tube("l1_seat_harness", (cx + side*.125 - .04, cy+.07, cz-.235),
                               (cx + side*.057 + .014, cy+.117, cz-.515), .016, 10, mat=seat))
    cushion("l1_bent_forearm", (cx+.103, cy+.113, cz-.49), (.061,.067,.133), -53, cloth)
    # Slim paired uprights, recessed equipment faces and a dim rack indicator.
    for off, rad, mat in ((0, 0.047, alloy), (-0.062, 0.018, seat)):
        out.append(sr.geo.cyl("l1_pillar", rad, 0.85, loc=(18.42+off, 15.32, MOD_Z-0.14),
                              verts=20, bevel=0.014, mat=mat))
    recess = mat_flat("l1_instrument_face", (.098,.115,.103), .76, emit=.48)
    for px, py, width, height in ((16.93, 15.17, 0.21, 0.27), (18.04, 14.88, 0.32, 0.23)):
        out.append(sr.geo.box("l1_instrument_housing", (width, .065, height), loc=(px,py,MOD_Z-.32),
                              rot=(-8,0,0), bevel=.022, mat=alloy))
        out.append(sr.geo.box("l1_instrument_recess", (width*.73, .025, height*.73),
                              loc=(px+.008,py+.035,MOD_Z-.32), rot=(-8,0,0), bevel=.012, mat=recess))
    for bx in (16.84,18.27):
        out.append(sr.geo.box("l1_rack_stile", (.038,.11,.90), loc=(bx,13.38,MOD_Z+.08),
                              bevel=.012, mat=seat))
    out.append(sr.geo.box("l1_rack_header", (1.53,.10,.075), loc=(17.56,13.38,MOD_Z+.25),
                          bevel=.018, mat=seat))
    out.append(sr.geo.cyl("l1_rack_indicator", 0.009, 0.012, loc=(18.03, 14.89, MOD_Z+0.005),
                          rot=(90,0,0), verts=12, mat=sr.mat.emit("l1_red_emit", (0.7,.12,.07), 0.65)))
    lt = sr.light.point("l1_cabin_light", (17.95, 15.60, MOD_Z + 0.18), 26.0, rgb=(0.78, 0.85, 0.81), radius=0.40)
    out.append(lt)
    return out


def cut_hull_for_cabin():
    """Make the cabin visible behind the +X porthole: the hull core's band chamfer runs right behind the glass.
    hull_core gets its own material copies that turn transparent inside the cabin box (world-space mask);
    a boolean cut of the non-manifold hull core produced stray faces."""
    hc = obj("hull_core")
    hc.data = hc.data.copy()
    box_ = ((MOD_X - 1.12, MOD_X + 1.12), (12.0, 16.4), (MOD_Z - 0.9, MOD_Z + 0.9))
    for i, m in enumerate(hc.data.materials):
        if m is None:
            continue
        mc = m.copy()
        mc.name = m.name + "_l1cab"
        nt = mc.node_tree
        out = [n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial"][0]
        src = out.inputs["Surface"].links[0].from_socket
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(geo.outputs["Position"], sep.inputs[0])
        inside = None
        for ax, (lo, hi) in zip("XYZ", box_):
            c = nt.nodes.new("ShaderNodeMath")
            c.operation = 'COMPARE'
            c.inputs[1].default_value = (lo + hi) / 2
            c.inputs[2].default_value = (hi - lo) / 2
            nt.links.new(sep.outputs[ax], c.inputs[0])
            if inside is None:
                inside = c.outputs[0]
            else:
                mm = nt.nodes.new("ShaderNodeMath")
                mm.operation = 'MULTIPLY'
                nt.links.new(inside, mm.inputs[0])
                nt.links.new(c.outputs[0], mm.inputs[1])
                inside = mm.outputs[0]
        mix = nt.nodes.new("ShaderNodeMixShader")
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        nt.links.new(inside, mix.inputs[0])
        nt.links.new(src, mix.inputs[1])
        nt.links.new(tr.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])
        mc.surface_render_method = 'DITHERED'
        hc.data.materials[i] = mc


def build_modules():
    """The porthole modules are in the car asset since round 2; here only the +X glass becomes see-through
    with the dim cabin behind it (hull core opened behind the module)."""
    obj("band_end_glass_px_py").data.materials[0] = mat_glass()
    out = build_cabin(MOD_X)
    cut_hull_for_cabin()
    return out


# ----------------------------------------------------------------------------- window band plating
def plating_regions():
    """Same regions as assets/car build_window_band_plating (post-shift)."""
    LIP, BAND = 4.75 + ZC, 7.4 + ZC
    zA, zB = LIP + 0.15, BAND - 0.25
    regs = []
    for s in (1, -1):
        for (x0, x1) in ((1.25, 4.0), (4.15, 8.15), (10.35, 13.4), (13.55, 16.6)):
            a, b = sorted((s * x0, s * x1))
            regs.append((a, b, zA, BAND - 0.95))
            regs.append((a, b, BAND - 0.85, zB))
    return regs


def plating_holes():
    WIN_X, (WW, WH), WZ = (2.92, 4.26, 5.60, 6.94), (0.57, 0.76), 5.95 + ZC + DZ_WIN
    h = []
    for x in WIN_X:
        for s in (1, -1):
            h.append((s * x - WW / 2 - 0.05, s * x + WW / 2 + 0.05, WZ - WH / 2 - 0.05, WZ + WH / 2 + 0.05))
    for s in (1, -1):
        h.append((s * 12.9 - 0.6, s * 12.9 + 0.6, WZ - 0.41, WZ + 0.41))
    return h


def build_plating():
    """Flat plates with the pillow-grid material instead of the asset's raised squares."""
    obj("window_band_plating").hide_render = True
    gm = mat_grid()
    bm = bmesh.new()
    holes = plating_holes()
    y = 16.004
    for (x0, x1, z0, z1) in plating_regions():
        # rect grid of cells, skip cells inside holes (holes are covered by window frames)
        nx = max(1, int(round((x1 - x0) / 0.05)))
        nz = max(1, int(round((z1 - z0) / 0.05)))
        for i in range(nx):
            for k in range(nz):
                a, b = x0 + (x1 - x0) * i / nx, x0 + (x1 - x0) * (i + 1) / nx
                c, d = z0 + (z1 - z0) * k / nz, z0 + (z1 - z0) * (k + 1) / nz
                mxp, mzp = (a + b) / 2, (c + d) / 2
                if any(h[0] < mxp < h[1] and h[2] < mzp < h[3] for h in holes):
                    continue
                vs = [bm.verts.new((a, y, c)), bm.verts.new((a, y, d)), bm.verts.new((b, y, d)), bm.verts.new((b, y, c))]
                bm.faces.new(vs)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    me = bpy.data.meshes.new("l1_plating")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(gm)
    o = link(bpy.data.objects.new("l1_plating", me))
    # plate frames: thin raised borders around each region
    fr = []
    frame_m = sr.mat.hull_white("car_plate_white")
    for (x0, x1, z0, z1) in plating_regions():
        for (a, b, c, d) in ((x0, x1, z1 - 0.02, z1 + 0.02), (x0, x1, z0 - 0.02, z0 + 0.02),
                             (x0 - 0.02, x0 + 0.02, z0, z1), (x1 - 0.02, x1 + 0.02, z0, z1)):
            fr.append(sr.geo.box("l1_plate_frame", (b - a, 0.02, d - c), loc=((a + b) / 2, 16.01, (c + d) / 2), mat=frame_m))
    # rivet columns on vertical seams (f1619: column of small rings at x~15.0)
    rv = []
    riv_m = sr.mat.metal_dark("car_metal_dark")
    for s in (1, -1):
        for xs in (15.02, 10.3, 4.08):
            for k in range(14):
                z = 5.85 + ZC - 0.1 + k * 0.13
                rv.append(sr.geo.cyl("l1_rivet", 0.018, 0.012, loc=(s * xs, 16.012, z), rot=(90, 0, 0), verts=8, mat=riv_m))
    # stencil corner brackets (f1619)
    ink = sr.mat.paint("car_ink", (0.025, 0.025, 0.028))
    for s in (1, -1):
        for (cx, cz, ux, uz) in ((14.87, 7.24, -1, -1), (13.18, 7.24, 1, -1), (14.87, 5.79, -1, 1), (13.18, 5.79, 1, 1)):
            cx2 = s * cx
            ux2 = ux * s
            fr.append(sr.geo.box("l1_brk", (0.09, 0.006, 0.012), loc=(cx2 + ux2 * 0.045, 16.014, cz), mat=ink))
            fr.append(sr.geo.box("l1_brk", (0.012, 0.006, 0.09), loc=(cx2, 16.014, cz + uz * 0.045), mat=ink))
    jf = sr.geo.join(fr, "l1_plate_frames")
    jr = sr.geo.join(rv, "l1_rivets")
    return [o, jf, jr]


def lower_windows():
    for n in ("side_windows_py", "rescue_stencil"):
        o = obj(n)
        o.location.z += DZ_WIN
    for n in ("cargo_plates_py", "plate_markings_py", "number_strips_py", "side_rails_py", "sill_brackets_py"):
        obj(n).location.z += DZ_CARGO
    # the anchor empties marking those parts move with them (so tools/anchors.py checks what is drawn)
    for o in bpy.context.scene.objects:
        n = o.name
        if n.startswith("anchor:car.window_") or n.startswith("anchor:car.end_window_"):
            o.location.z += DZ_WIN
        elif n in ("anchor:car.plate_sev.centre", "anchor:car.plate_ueg.centre", "anchor:car.gate.emblem",
                   "anchor:car.bracket_left", "anchor:car.bracket_right"):
            o.location.z += DZ_CARGO


# ----------------------------------------------------------------------------- underside
def build_underside():
    """Machinery platform hanging under the belly (film 1739-1757): octagonal beam ring, cross beams,
    hub, side box, tanks, and a long flat bottom beam."""
    dk = sr.mat.hull_grey("l1_under_grey", value=0.07, wear=0.5)
    mt = sr.mat.metal_dark("car_metal_dark")
    o = []
    zt = -14.55
    zr = zt - 6.5
    oct_ = [(22, 6), (16, 12.5), (-16, 12.5), (-22, 6), (-22, -6), (-16, -12.5), (16, -12.5), (22, -6)]
    for i in range(8):
        p, q = oct_[i], oct_[(i + 1) % 8]
        o.append(sr.geo.tube("l1_ring_beam", (p[0], p[1], zr), (q[0], q[1], zr), 0.9, 8, mat=dk))
        o.append(sr.geo.tube("l1_ring_beam2", (p[0], p[1], zr - 1.6), (q[0], q[1], zr - 1.6), 0.5, 8, mat=mt))
    for (a, b) in ((oct_[0], oct_[4]), (oct_[1], oct_[5]), (oct_[2], oct_[6]), (oct_[3], oct_[7])):
        o.append(sr.geo.tube("l1_cross", (a[0], a[1], zr), (b[0], b[1], zr), 0.7, 8, mat=dk))
    for (x, y) in ((14, 8), (-14, 8), (14, -8), (-14, -8), (0, 10), (0, -10)):
        o.append(sr.geo.tube("l1_hanger", (x, y, zt), (x, y, zr), 0.6, 8, mat=mt))
    o.append(sr.geo.box("l1_hub", (9, 7, 4.5), loc=(0, 0, zr - 0.5), bevel=0.3, mat=dk))
    o.append(sr.geo.box("l1_hub_low", (5, 4, 3), loc=(0, 0, zr - 3.8), bevel=0.2, mat=mt))
    o.append(sr.geo.box("l1_sidebox", (7.5, 4.5, 3.2), loc=(-13, 7.5, zr + 1.0), bevel=0.25, mat=dk))
    o.append(sr.geo.box("l1_sidebox2", (4.5, 3.0, 2.0), loc=(-9, 9.8, zr + 2.3), bevel=0.2, mat=dk))
    for (x, y) in ((8, 6), (-6, 6), (8, -6), (-8, -6)):
        o.append(sr.geo.cyl("l1_tank", 1.4, 6, loc=(x, y, zr - 0.6), rot=(0, 90, 0), verts=20, mat=mt))
    o.append(sr.geo.box("l1_bottom_beam", (46, 2.2, 1.2), loc=(0, 9.5, zr - 2.4), mat=dk))
    o.append(sr.geo.box("l1_bottom_beam_b", (46, 2.2, 1.2), loc=(0, -9.5, zr - 2.4), mat=dk))
    # machinery blocks hanging under the platform (seen from below)
    rnd = random.Random(7)
    for i in range(40):
        x, y = rnd.uniform(-20, 20), rnd.uniform(-11, 11)
        s = (rnd.uniform(0.6, 2.6), rnd.uniform(0.6, 2.6), rnd.uniform(0.3, 1.4))
        o.append(sr.geo.box("l1_ublk", s, loc=(x, y, zr - 0.9 - s[2] / 2), mat=dk if i % 3 else mt))
    return [sr.geo.join(o, "l1_underside")]


def build_belly():
    """Replace the asset belly: deeper sloped octagonal funnel (film: belly markings triangulated at
    z~-12.3 on a face at y~9.4..13; 1739-1757)."""
    for n in ("belly", "belly_seams", "belly_markings_py", "belly_markings_ny", "underside_machinery"):
        obj(n).hide_render = True
    bm_ = sr.mat.hull_grey("l1_belly", value=0.085, wear=0.5)
    rings = []
    for (a, b, c, z) in ((24.4, 15.0, 7.6, -1.85), (24.0, 14.3, 7.4, -3.5), (21.8, 10.4, 6.2, -12.6),
                         (20.6, 9.2, 5.6, -14.6), (19.5, 8.2, 5.0, -14.9)):
        rings.append([(a, b - c, z), (a - c, b, z), (-(a - c), b, z), (-a, b - c, z), (-a, -(b - c), z), (-(a - c), -b, z),
                      ((a - c), -b, z), (a, -(b - c), z)])
    rings = [[p for p in r] for r in rings]
    belly = loft_loops("l1_belly", rings, bm_, cap_last=True, smooth=False)
    out = [belly]
    mk = sr.mat.paint("l1_belly_mark", (0.15, 0.15, 0.15), wear=0.4)
    tilt = math.degrees(math.atan2(14.3 - 10.4, -3.5 + 12.6))   # face lean
    zl = -11.6
    yl = 14.3 - 3.9 * (-3.5 - zl) / 9.1 + 0.04
    for txt, x in (("UEG", 14.2), ("02", -15.0)):
        L = sr.geo.label(txt, 1.1, loc=(x, yl, zl), mat=mk)
        L.rotation_euler = (math.radians(90 + tilt), 0, math.radians(180))
        L.scale = (1.35, 1, 1)
        out.append(L)
    seam_m = sr.mat.metal_dark("car_metal_dark")
    for x in (-13, -6.5, 0, 6.5, 13):
        out.append(sr.geo.tube("l1_belly_seam", (x, 14.33, -3.5), (x, 10.43, -12.6), 0.05, 4, mat=seam_m))
    return out


# ----------------------------------------------------------------------------- cables
def build_cables():
    m = sr.mat.metal_bright("cable_metal", rough=0.28)
    out = []
    for tag in "ABCD":
        g = obj(f"guide_{tag}").matrix_world.translation
        for k in range(3):
            a = math.radians(90 + 120 * k + (0 if tag in "AB" else 60))
            p = (g.x + CABLE_RING * math.cos(a), g.y + CABLE_RING * math.sin(a))
            out.append(sr.geo.tube(f"cable_{tag}{k}", (p[0], p[1], CABLE_Z[0]), (p[0], p[1], CABLE_Z[1]), CABLE_R, 12, mat=m))
    for i, (x, y) in enumerate(FAR_CABLES):
        for k in range(3):
            a = math.radians(30 + 120 * k)
            r = 3.0 * (abs(y) / 700)
            out.append(sr.geo.tube(f"cable_far{i}{k}", (x + r * math.cos(a), y + r * math.sin(a), -2000),
                                   (x + r * math.cos(a), y + r * math.sin(a), 2000), 1.3 * abs(y) / 700, 8, mat=m))
    return out


# ----------------------------------------------------------------------------- fire
def _uv_graph(m):
    nt = m.node_tree

    def node(kind):
        return nt.nodes.new(kind)

    def math_(op, a, b=None):
        n = node("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if hasattr(v, "is_output"):
                nt.links.new(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n.outputs[0]

    def ramp(src, stops, interp='EASE'):
        n = node("ShaderNodeValToRGB")
        nt.links.new(src, n.inputs[0])
        cr = n.color_ramp
        cr.interpolation = interp
        while len(cr.elements) > 1:
            cr.elements.remove(cr.elements[-1])
        for i, (pos, val) in enumerate(stops):
            e = cr.elements[0] if i == 0 else cr.elements.new(pos)
            e.position = pos
            e.color = (*val, 1) if isinstance(val, tuple) else (val, val, val, 1)
        return n.outputs[0]

    def noise(vec, scale, detail, speed, phase):
        n = node("ShaderNodeTexNoise")
        n.noise_dimensions = '4D'
        nt.links.new(vec, n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        sr.util.add_frame_driver(n.inputs["W"], None, f"{phase:.4f}+frame*{speed:.5f}")
        return n.outputs["Fac"]
    uv = node("ShaderNodeTexCoord").outputs["UV"]
    sep = node("ShaderNodeSeparateXYZ")
    nt.links.new(uv, sep.inputs[0])
    return nt, node, math_, ramp, noise, uv, sep.outputs["X"], sep.outputs["Y"]


def mat_flame(name, seed):
    """Film flame (1739-1757): straight column as wide as the bell, near-white yellow core over the
    first ~quarter, orange glow with a soft second bulge, fading by ~70% of the strip."""
    m, nt, out = node_mat(name)
    nt, node, math_, ramp, noise, uv, x, y = _uv_graph(m)
    flow = node("ShaderNodeVectorMath")
    flow.operation = 'MULTIPLY'
    nt.links.new(uv, flow.inputs[0])
    flow.inputs[1].default_value = (9.0, 1.4, 1.0)
    comb = node("ShaderNodeCombineXYZ")
    sr.util.add_frame_driver(comb.inputs[1], None, "frame*-0.11")
    adv = node("ShaderNodeVectorMath")
    adv.operation = 'ADD'
    nt.links.new(flow.outputs[0], adv.inputs[0])
    nt.links.new(comb.outputs[0], adv.inputs[1])
    nz = noise(adv.outputs[0], 3.0, 4.0, 0.03, seed)
    a = math_('ABSOLUTE', math_('SUBTRACT', math_('MULTIPLY', x, 2.0), 1.0))          # 0 axis .. 1 strip edge
    jit = math_('MULTIPLY', math_('SUBTRACT', nz, 0.5), 0.16)
    # teardrop: half-width 0.38 at the pod bottom, 0.7 at mid length (film 1745: 25 px -> 45 px)
    wid = ramp(y, [(0.0, 0.40), (0.3, 0.55), (0.6, 0.5), (1.0, 0.42)], 'LINEAR')
    u = math_('DIVIDE', math_('ADD', a, jit), wid)
    env = ramp(u, [(0.0, 1.0), (0.55, 0.8), (0.85, 0.25), (1.0, 0.0)])
    core = ramp(u, [(0.0, 1.0), (0.28, 0.85), (0.52, 0.0)])
    yj = math_('ADD', y, math_('MULTIPLY', math_('SUBTRACT', nz, 0.5), 0.10))
    along = ramp(yj, [(0.0, 0.9), (0.08, 1.0), (0.3, 0.85), (0.42, 0.55), (0.5, 0.6), (0.62, 0.2), (0.8, 0.03), (1.0, 0.0)])
    core_l = ramp(yj, [(0.0, 1.0), (0.12, 0.98), (0.30, 0.50), (0.48, 0.0)])
    flick = ramp(nz, [(0.2, 0.45), (0.8, 1.0)])
    # Narrow longitudinal streaks break up the hot throat. Farther downstream
    # a darker axial pocket sits inside the luminous mixing layer.
    filaments = ramp(nz, [(0.32, 0.20), (0.48, 0.48), (0.60, 1.0)])
    axial = math_('ADD', u, math_('MULTIPLY', math_('ABSOLUTE', math_('SUBTRACT', yj, 0.47)), 3.8))
    pocket = ramp(axial, [(0.0, 0.13), (0.25, 0.29), (0.64, 1.0)])
    E = math_('MULTIPLY', pocket, math_('MULTIPLY', math_('MULTIPLY', env, along), flick))
    C = math_('MULTIPLY', filaments, math_('MULTIPLY', core, core_l))
    col = ramp(math_('DIVIDE', C, math_('ADD', E, 0.001)),
               [(0.0, (1.0, 0.30, 0.05)), (0.44, (1.0, 0.42, 0.085)), (1.0, (1.0, 0.58, 0.10))], 'LINEAR')
    em = node("ShaderNodeEmission")
    nt.links.new(col, em.inputs["Color"])
    nt.links.new(math_('MULTIPLY', math_('ADD', math_('MULTIPLY', E, 0.6), math_('MULTIPLY', C, 1.6)), FLAME["strength"]),
                 em.inputs["Strength"])
    tr = node("ShaderNodeBsdfTransparent")
    add = node("ShaderNodeAddShader")
    nt.links.new(em.outputs[0], add.inputs[0])
    nt.links.new(tr.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out.inputs["Surface"])
    m.surface_render_method = 'BLENDED'
    return m


def mat_column(name, seed):
    """Pale grey exhaust/vapour column under each flame (film 1715-1757), warm near the flame."""
    m, nt, out = node_mat(name)
    nt, node, math_, ramp, noise, uv, x, y = _uv_graph(m)
    flow = node("ShaderNodeVectorMath")
    flow.operation = 'MULTIPLY'
    nt.links.new(uv, flow.inputs[0])
    flow.inputs[1].default_value = (4.0, 0.8, 1.0)
    comb = node("ShaderNodeCombineXYZ")
    sr.util.add_frame_driver(comb.inputs[1], None, "frame*-0.02")
    adv = node("ShaderNodeVectorMath")
    adv.operation = 'ADD'
    nt.links.new(flow.outputs[0], adv.inputs[0])
    nt.links.new(comb.outputs[0], adv.inputs[1])
    nz = noise(adv.outputs[0], 2.5, 3.0, 0.01, seed)
    a = math_('ABSOLUTE', math_('SUBTRACT', math_('MULTIPLY', x, 2.0), 1.0))
    width = math_('ADD', 0.55, math_('MULTIPLY', y, 0.4))
    across = ramp(math_('DIVIDE', math_('ADD', a, math_('MULTIPLY', math_('SUBTRACT', nz, 0.5), 0.15)), width),
                  [(0.0, 1.0), (0.55, 0.8), (1.0, 0.0)])
    along = ramp(y, [(0.0, 0.0), (0.12, 0.0), (0.23, 0.93), (0.65, 0.86), (1.0, 0.15)])
    alpha = math_('MULTIPLY', math_('MULTIPLY', across, along), ramp(nz, [(0.2, 0.55), (0.8, 1.0)]))
    col = ramp(y, [(0.0, (0.85, 0.43, 0.23)), (0.18, (0.52, 0.34, 0.31)), (0.29, (0.32, 0.35, 0.34)), (1.0, (0.22, 0.26, 0.25))])
    em = node("ShaderNodeEmission")
    nt.links.new(col, em.inputs["Color"])
    em.inputs["Strength"].default_value = COLUMN_EMIT
    tr = node("ShaderNodeBsdfTransparent")
    mx = node("ShaderNodeMixShader")
    nt.links.new(math_('MINIMUM', math_('MULTIPLY', alpha, COLUMN_ALPHA), 1.0), mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(em.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    m.surface_render_method = 'BLENDED'
    return m


def mat_exhaust_halo():
    """Forward-scattered amber light around the pair of hot jets."""
    m, nt, output = node_mat("l1_exhaust_halo")
    nt, node, math_, ramp, noise, uv, x, y = _uv_graph(m)
    radius = math_('ABSOLUTE', math_('SUBTRACT', math_('MULTIPLY', x, 2.0), 1.0))
    across = ramp(radius, [(0.0, 1.0), (0.20, 0.77), (0.45, 0.37), (0.76, 0.075), (1.0, 0.0)])
    along = ramp(y, [(0, 0), (.10, .35), (.23, 1), (.42, .83), (.65, .39), (.87, .07), (1, 0)])
    radiance = math_('MULTIPLY', 0.105, math_('MULTIPLY', across, along))
    emission = node("ShaderNodeEmission")
    emission.inputs["Color"].default_value = (1.0, 0.35, 0.15, 1)
    nt.links.new(radiance, emission.inputs["Strength"])
    add = node("ShaderNodeAddShader")
    nt.links.new(emission.outputs[0], add.inputs[0])
    nt.links.new(node("ShaderNodeBsdfTransparent").outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], output.inputs["Surface"])
    m.surface_render_method = 'BLENDED'
    return m


def build_flames():
    """Pair each front exhaust and each recessed aft outlet with its illuminated wake."""
    out = []
    for o in list(bpy.context.scene.objects):
        if o.name.startswith("booster_"):
            o.hide_render = True
    rear_paint = sr.mat.hull_grey("l1_rear_nozzle_fairing", value=0.028, wear=0.73)
    # L2's independent builder appends these R3 materials and halo meshes by name.
    # Keep them available in the library without rendering the legacy strips in L1.
    halo_material = mat_exhaust_halo()
    for tag, sx, sy in (("A", 1, 1), ("B", -1, 1), ("C", -1, -1), ("D", 1, -1)):
        if sy < 0:
            rings = []
            for z, y0, y1, x0, x1 in ((-3.0, -28,-9,31,41), (-6.0,-32,-11,31,41),
                                      (-13.8,-32.5,-26.5,32.1,40.5)):
                rings.append([(sx*x,y,z) for x,y in ((x0,y0),(x0,y1),(x1,y1),(x1,y0))])
            out.append(loft_loops(f"l1_aft_fairing_{tag}", rings, rear_paint, cap_last=True, smooth=False))
        for k, bx in enumerate(NOZZLE_X, 1):
            p = (sx * bx, NOZZLE_Y, NOZZLE_Z) if sy > 0 else (sx * (bx - .8), -30, -13.85)
            name = f"{tag}{k}"
            seed = (ord(tag) * 7 + k * 13) % 97
            mat_flame("l1_flame_" + name, seed).use_fake_user = True
            mat_column("l1_column_" + name, seed + 3).use_fake_user = True
            halo = sr.fx._sheet("l1_scattered_light_" + name, (p[0], p[1], p[2]+4.1),
                                Vector((0,0,-1)), FLAME["length"], FLAME["radius"] * 2.15)
            halo.scale = (3.35, 1, 1.2)
            halo.data.materials.append(halo_material)
            halo.visible_shadow = False
            halo.use_fake_user = True
            for collection in list(halo.users_collection):
                collection.objects.unlink(halo)
            out.append(r4_fx.pod_jet(name, p, seed, k))
    return out


def build_glow_lights(cam):
    """Film 1685-1709: an orange glow rises from the bottom corners (flames still below frame) - large
    warm area lights under the pods lighting the vapour, fading out once the flames are in frame."""
    out = []
    for sx in (1, -1):
        L = sr.light.area(f"l1_glow_{'A' if sx > 0 else 'B'}", (sx * 37.0, 18.0, -12.0), (sx * 37.0, 22.0, -60.0), 14.0,
                          GLOW_LIGHT_W, rgb=(1.0, 0.42, 0.12))
        for f, e in ((1675, 0.0), (1690, GLOW_LIGHT_W), (1708, GLOW_LIGHT_W), (1722, 0.0)):
            L.data.energy = e
            L.data.keyframe_insert("energy", frame=f)
        out.append(L)
    # Behind the sill the reference shows scattering against empty space. A broad,
    # translucent patch receives its own emission, while the lights illuminate the car.
    m, nt, output = node_mat("l1_sunlit_engine_haze")
    nt, node, math_, ramp, noise, uv, x, y = _uv_graph(m)
    dx = math_('SUBTRACT', x, 0.50)
    dy = math_('SUBTRACT', y, 0.50)
    radius_sq = math_('ADD', math_('MULTIPLY', dx, dx), math_('MULTIPLY', dy, dy))
    falloff = ramp(radius_sq, [(0.0, 0.96), (0.04, 0.66), (0.14, 0.16), (0.25, 0.0)])
    density = noise(uv, 3.6, 4.0, 0.015, 13)
    em = node("ShaderNodeEmission")
    em.inputs["Color"].default_value = (1.0, 0.39, 0.13, 1)
    strength = node("ShaderNodeValue")
    key_socket(strength.outputs[0], [(1683, 0.0), (1692, 0.17), (1703, 0.24), (1709, 0.14), (1714, 0.0)])
    nt.links.new(math_('MULTIPLY', strength.outputs[0], math_('MULTIPLY', density, falloff)), em.inputs["Strength"])
    add = node("ShaderNodeAddShader")
    nt.links.new(node("ShaderNodeBsdfTransparent").outputs[0], add.inputs[0])
    nt.links.new(em.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], output.inputs["Surface"])
    m.surface_render_method = 'BLENDED'
    haze = sr.proj.quad_at("l1_engine_haze", cam, 1703,
                           [(-490, 900), (1190, 900), (1190, 305), (-490, 305)], 82, mat=m)
    haze.visible_shadow = False
    key_visible(haze, 1684, 1713)
    return out + [haze]


def key_visible(o, f0, f1):
    keys = [(f0, False), (f1 + 1, True)]
    if f0 > F0:
        keys.insert(0, (F0 - 5, True))
    for f, h in keys:
        o.hide_render = h
        o.keyframe_insert("hide_render", frame=f)
    for fc in sr.util.fcurves_of(o):
        for kp in fc.keyframe_points:
            kp.interpolation = 'CONSTANT'


def build_shadow_cards():
    """Picture-first: pod B's (image right) front reads in shade in the film (1715-1757, measured
    36-62 vs pod A 176-191). A shadow-only card between the sun and pod B's front face."""
    sun = obj("look_sun")
    d = (sun.matrix_world.to_quaternion() @ Vector((0, 0, -1))).normalized()
    c = Vector((-33.0, 17.4, 3.0)) - d * 5.0
    card = sr.geo.box("l1_shadow_card_podB", (30.0, 0.05, 30.0), loc=tuple(c))
    card.rotation_mode = 'QUATERNION'
    card.rotation_quaternion = d.to_track_quat('Y', 'Z')
    card.visible_camera = False
    card.visible_glossy = False
    card.visible_diffuse = False
    card.visible_transmission = False
    card.visible_volume_scatter = False
    card.visible_shadow = True
    return card


def build_shadow_card_early():
    """Picture-first: in the hazy phase (1640-1700) the pod A inner face / neck area at image left reads
    in shade (measured 36-63 vs lit 176); a shadow-only card shades it from the early sun."""
    d = Vector(SUN_EARLY_SHINE).normalized()
    c = Vector((23.0, 11.0, 3.0)) - d * 3.0
    card = sr.geo.box("l1_shadow_card_early", (9.0, 0.05, 20.0), loc=tuple(c))
    card.rotation_mode = 'QUATERNION'
    card.rotation_quaternion = d.to_track_quat('Y', 'Z')
    for a in ("visible_camera", "visible_glossy", "visible_diffuse", "visible_transmission", "visible_volume_scatter"):
        setattr(card, a, False)
    key_visible(card, F0, SUN_SWITCH[1])
    return card


def retint_hull():
    """Weathered materials on the scene copies of the car (sr.mat now carries the weathering; the car.blend
    still holds the old clean ones until the asset is rebuilt). Same kinds/parameters as assets/car mats(),
    a bit more wear; the white hull also gets the film's fine square-grid plating."""
    new = {
        "car_white": add_fine_grid(sr.mat.hull_white("l1_car_white", wear=HULL_WEAR, panel=1.2), 0.12, 0.15, 0.28),
        "car_plate_white": sr.mat.hull_white("l1_car_plate_white", wear=HULL_WEAR * 0.7, panel=4.0),
        "car_grey": sr.mat.hull_grey("l1_car_grey", value=0.16, wear=0.5),
        "car_belly": sr.mat.hull_grey("l1_car_belly", value=0.065, wear=0.55),
        "car_pad": sr.mat.hull_grey("l1_car_pad", value=0.06, wear=0.6),
        "car_metal_dark": sr.mat.metal_dark("l1_car_metal_dark", rough=0.5),
    }
    pod_white = sr.mat.hull_white("l1_pod_white", wear=0.5, panel=3.0)   # pods: few seams, grimy (film 1733)
    old = {bpy.data.materials.get(k): v for k, v in new.items() if bpy.data.materials.get(k)}
    for o in bpy.context.scene.objects:
        if o.type == 'MESH':
            for slot in o.material_slots:
                m0 = slot.material
                if m0 in old:
                    slot.link = 'OBJECT'
                    slot.material = pod_white if (o.name.startswith("pod_") and m0.name == "car_white") else old[m0]
    return new


def build_chamfer_detail():
    """Macro 1595-1610: the band chamfer left of the porthole module shows vertical seams with rivet
    columns, lit by bounce from pod A (film left_plate ~51 at 1595)."""
    out = []
    riv = sr.mat.metal_dark("car_metal_dark")
    for xs in (19.35, 19.95, 20.9):
        ys = 16.0 - (xs - 17.0) + 0.012
        out.append(sr.geo.box("l1_ch_seam", (0.03, 0.03, 2.6), loc=(xs, ys, 6.95), rot=(0, 0, -45), mat=riv))
        for k in range(18):
            z = 5.85 + k * 0.14
            out.append(sr.geo.cyl("l1_ch_rivet", 0.02, 0.014, loc=(xs + 0.07, ys - 0.07, z), rot=(90, 0, 135), verts=8, mat=riv))
    for z in (6.2, 6.6, 7.0, 7.4, 7.8):
        out.append(sr.geo.box("l1_ch_rib", (2.6, 0.02, 0.025), loc=(20.4, 16.0 - 3.4 + 0.015, z), rot=(0, 0, -45), mat=riv))
    j = sr.geo.join(out, "l1_chamfer_detail")
    L = sr.light.area("l1_bounce_podA", (24.5, 19.0, 7.5), (18.0, 15.5, 6.8), 6.0, CHAMFER_BOUNCE_W, rgb=(0.85, 0.92, 0.9))
    L.data.use_shadow = False
    for f, e in ((F0, CHAMFER_BOUNCE_W), (1612, CHAMFER_BOUNCE_W), (1628, 0.0)):
        L.data.energy = e
        L.data.keyframe_insert("energy", frame=f)
    return [j, L]


def build_vapour():
    out = []
    rnd = random.Random(9)
    for name, c, sz, d, drift, (fa, fb), n, rgb in VAPOUR:
        for k in range(n):
            cc = (c[0] + rnd.uniform(-0.6, 0.6), c[1] + rnd.uniform(-0.6, 0.6), c[2] - k * sz[2] * 0.45)
            sk = (sz[0] * (1 + 0.08 * k), sz[1] * (1 + 0.08 * k), sz[2])
            v = sr.fx.smoke_volume(f"l1_{name}_{k}", cc, sk, d, rgb=rgb, noise_scale=1.1, drift=drift,
                                   ms=0.35, seed=rnd.uniform(0, 50))
            v.visible_shadow = False    # the film's vapour never visibly shades the hull
            key_visible(v, fa, fb)
            out.append(v)
    return out


def build_dust(cam):
    """Fine dust drifting past near the lens in the macro part (out of focus specks)."""
    m = mat_flat("l1_dust", (0.7, 0.72, 0.7), 0.6, emit=0.4)
    rnd = random.Random(5)
    parts = []
    for i in range(70):
        parts.append(sr.geo.cyl("l1_dust", rnd.uniform(0.002, 0.006), 0.001,
                                loc=(rnd.uniform(-1.2, 1.2), rnd.uniform(-0.55, 0.55), -rnd.uniform(0.6, 3.0)),
                                rot=(0, 0, 0), verts=6, mat=m))
    d = sr.geo.join(parts, "l1_dust")
    d.parent = cam
    d.location = (0, 0, 0)
    for f, x in ((1595, 0.0), (1660, -1.1)):
        d.location = (x, 0.25 * x, 0)
        d.keyframe_insert("location", frame=f)
    key_visible(d, F0, 1660)
    return d


# ----------------------------------------------------------------------------- lens
def build_shutter(sc):
    for f, v in SHUTTER_KEYS:
        sc.render.motion_blur_shutter = v
        sc.render.keyframe_insert("motion_blur_shutter", frame=f)


def build_focus(cam):
    e = bpy.data.objects.new("l1_focus", None)
    link(e)
    for f, p in FOCUS_KEYS:
        e.location = p
        e.keyframe_insert("location", frame=f)
    d = cam.data
    d.dof.use_dof = True
    d.dof.focus_object = e
    for f, v in FSTOP_KEYS:
        d.dof.aperture_fstop = v
        d.dof.keyframe_insert("aperture_fstop", frame=f)
    return e


# ----------------------------------------------------------------------------- look
def build_look(sc):
    sc.eevee.volumetric_start = 0.5
    sc.eevee.volumetric_end = 450.0      # late frames: camera ~200 m from the car
    nt = sr.look.space(sc, sun_rot_deg=SUN_ROT, key=SUN_KEY, fill=FILL, rim=RIM, glow=GLOW,
                       vignette=VIGNETTE, grain=GRAIN)
    rl, ex = nt.nodes["render"], nt.nodes["exposure"]
    mix = nt.nodes.new("CompositorNodeMixRGB")
    mix.name = mix.label = "haze_veil"
    mix.location = (120, 200)
    nt.links.new(rl.outputs["Image"], mix.inputs[1])
    mix.inputs[2].default_value = (*HAZE_RGB, 1.0)
    nt.links.new(mix.outputs[0], ex.inputs["Image"])
    key_socket(mix.inputs[0], HAZE_KEYS)
    key_socket(nt.nodes["saturation"].inputs["Saturation"], [(1680, 0.75), (1704, 0.95)])
    key_socket(nt.nodes["glow"].inputs["Threshold"], [(1680, 1.0), (1704, 0.62)])
    s_ = obj("look_sun").data
    for f, v in ((F0, SUN_KEY * 0.72), (1625, SUN_KEY * 0.75), (1655, 7.15),
                 (SUN_SWITCH[0], 7.15), (1703, 5.2), (1718, SUN_KEY_LATE)):
        s_.energy = v
        s_.keyframe_insert("energy", frame=f)
    rim = obj("look_rim").data           # early (hazy) phase: no rim - the film's shade sides are 36-63
    for f, v in ((F0, SUN_KEY * RIM * 0.4), (SUN_SWITCH[0], SUN_KEY * RIM * 0.4), (SUN_SWITCH[1], SUN_KEY_LATE * RIM)):
        rim.energy = v
        rim.keyframe_insert("energy", frame=f)
    b = obj("look_bounce").data
    for f, v in FILL_KEYS:
        b.energy = SUN_KEY * v
        b.keyframe_insert("energy", frame=f)
    # sun direction per phase: early hazy part lit from -X (film 1619: chamfer and the slope's +X corner
    # face in shade, module's -X side lit); space part from +X (1715-1757: pod A lit, pod B in shade)
    late = obj("look_sun").rotation_quaternion.copy()
    early = sr.util.look_quat((0, 0, 0), Vector(SUN_EARLY_SHINE))
    for o, qe, ql in ((obj("look_sun"), early, late),
                      (obj("look_bounce"), sr.util.look_quat((0, 0, 0), -Vector(SUN_EARLY_SHINE) + Vector((0, 0, 0.3))),
                       obj("look_bounce").rotation_quaternion.copy())):
        if qe.dot(ql) < 0:
            qe.negate()
        for f, q in ((F0, qe), (SUN_SWITCH[0], qe), (SUN_SWITCH[1], ql)):
            o.rotation_quaternion = q
            o.keyframe_insert("rotation_quaternion", frame=f)
    return nt


def build_camera():
    cam = sr.cam.make("cam", lens=60.02)
    sr.cam.set_keys(cam, json.load(open(SHOT + r"\cam_dense.json")))
    return cam


def light_recessed_pods():
    # The rear faces sit below the key and the B pod catches a grazing rim.
    # Link the hard key separately so the spill still lights the pod floors.
    recessed = [obj(f"pod_{tag}") for tag in "BCD"]
    excluded = bpy.data.collections.new("l1_pods_outside_key")
    for pod in recessed:
        excluded.objects.link(pod)
    for receiver in excluded.collection_objects:
        receiver.light_linking.link_state = 'EXCLUDE'
    obj("look_sun").light_linking.receiver_collection = excluded
    # The broad, inward-facing rear pod walls behind the jets are in exhaust shadow.
    lining = mat_flat("l1_heat_shield_lining", (0.019, 0.015, 0.012), rough=0.9)
    for rear in recessed[1:]:
        rear.data = rear.data.copy()
        rear.data.materials.append(lining)
        normal_matrix = rear.matrix_world.to_3x3().inverted().transposed()
        for face in rear.data.polygons:
            if (normal_matrix @ face.normal).normalized().y > 0.94:
                face.material_index = len(rear.data.materials) - 1
    rim = sr.light.sun("l1_pod_edge_key", (65, 0, -93), 4.9, (0.92, 0.97, 1.0), angle_deg=1.4)
    receivers = bpy.data.collections.new("l1_pod_edge_receivers")
    receivers.objects.link(recessed[0])
    rim.light_linking.receiver_collection = receivers


def main():
    sc = sr.scene.reset("l1_pullout", F0, F1)
    bpy.context.view_layer.update()
    load_car()
    r4_fx.restore_matched_pods()
    cam = build_camera()
    build_modules()          # car asset now carries: windows/cargo z fixes, grid plating, porthole modules,
    build_cables()           # belly + platform, film pod faces, weathered materials (folded back in round 2)
    build_look(sc)          # lights before fx (fx derive fill from lights)
    light_recessed_pods()
    build_glow_lights(cam)
    build_chamfer_detail()
    build_flames()
    build_vapour()
    r3_vapour.build(cam, key_visible)
    r4_fx.slipstream(key_visible)
    r4_fx.passing_arm(cam, key_visible)
    r4_fx.stitch_cables(cam, key_visible)
    build_dust(cam)
    build_focus(cam)
    build_shutter(sc)
    sr.proj.anchor("l1.porthole_glass", (MOD_X, GL_Y, MOD_Z))    # macro-frame layout check (LINES.json 1595-1631)
    sc.frame_set(F0)
    sr.scene.save(SHOT + r"\scene.blend")


main()

