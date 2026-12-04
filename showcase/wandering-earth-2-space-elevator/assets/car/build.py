"""SEV-02 space-elevator car. Builds collection `car` and saves build/assets/car.blend.

Axes: long axis X, width Y, roof +Z; hull bbox centre (belly bottom..shoulder top) at origin.
A camera on the +Y side sees +X on the LEFT of its image (film frame 1700 layout: "UEG" upper-left).
The -Y side is the +Y side rotated 180 deg about Z (lighter detail).
Pods: A (+X,+Y)  B (-X,+Y)  C (-X,-Y)  D (+X,-Y).  Boosters booster_<pod><1|2>, nozzle empties
nozzle_<pod><1|2> (parented to their booster, local +Z = exhaust direction = world -Z).
Guide-sleeve axes: empties guide_<pod>.  See PARTS.md for every number and its source frame.

run: bash tools/bl.sh assets/car/build.py
"""
import math
import sys

sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import sr  # noqa: E402

# ----------------------------------------------------------------------------- tunables (m)
A, B, C = 25.0, 16.0, 8.0          # hull half-length at band, band face Y, plan corner chamfer
SLOPE = 0.6                        # upper band inward lean (m per m of rise), long sides and ends
Z_BELLY, Z_SILL0, Z_SILL1 = -15.5, -2.75, -1.45
Z_CARGO1, Z_LIP1, Z_BAND1 = 3.8, 4.35, 7.4      # Z_LIP1 4.75 -> 4.35: film window band reaches 0.4 m lower (l1 1643-1667)
Z_DECK, Z_PAD, Z_SHOULDER = 10.1, 13.0, 13.6
CARGO_Y = 15.0                     # recessed cargo band face
SILL_OUT = 0.6                     # sill protrudes beyond band face
PAD_X, PAD_Y = 11.4, 12.8          # roof pad half sizes
SH_IN = 11.6                       # shoulder top inner edge |X|
PORT_Z = 5.95                       # door/centre round ports
WIN_Z = 5.73                       # window centres (film 1643/1667 anchors: 0.22 below the door ports)
DZ_WIN = -0.22                     # rescue stencil follows the windows
DZ_CARGO = -0.25                   # side plates / markings / rails / brackets (film 1649/1667/1691)
WIN_X = (2.92, 4.26, 5.60, 6.94)   # small windows |X| (SfM: 2.92 / 6.94)
WIN_W, WIN_H = 0.57, 0.76
END_WIN_X, END_WIN = 12.9, (1.1, 0.72)
DOOR_X, DOOR_W, DOOR_H = 9.2, 1.6, 2.6
# pods (SfM: "02" at X=+-36.8, recess reaches the hull end, face ~1.2 m proud of the band)
POD_X0, POD_X1 = 22.6, 43.2
POD_Y0, POD_Y1 = 5.5, 17.2
POD_Z0, POD_Z1, POD_BASE = -6.4, 10.6, -8.3
SLEEVE = (27.2, 10.8, 2.49, 9.0)   # x, y, barrel radius, mouth height above pod top
BOOST_X, BOOST_Y, BOOST_R = (34.6, 39.3), 11.4, 1.0     # film flames (l1 1733-1757) leave the pod bottom here
BOOST_TOP, BOOST_BOT, BELL_BOT = -1.0, -5.6, -6.65       # boosters sit inside the pod; bells end at the pod floor
FONT = r"C:\Windows\Fonts\bahnschrift.ttf"
FONT_B = r"C:\Windows\Fonts\arialbd.ttf"
OUT_DETAIL = True                  # +Y side high detail
GRID_PITCH = 0.12                  # embossed cells on removable covers, metres
GRID_RELIEF = 0.010
# Linear reflectances. The recessed cargo plates collect more soot than the shoulder paint.
HULL_PAINT = (0.46, 0.47, 0.43)
CARGO_PAINT = (0.32, 0.34, 0.31)

ZC = -(Z_BELLY + Z_SHOULDER) / 2    # final shift so the hull bbox centre is at Z=0 (all numbers above are pre-shift)
ROT_Y = (90, 0, 180)               # face-local (XY, normal +Z) -> on a +Y face, reads along -X
TILT = math.degrees(math.atan(SLOPE))

# ----------------------------------------------------------------------------- setup
sc = sr.scene.reset("car_build")
COLL = bpy.data.collections.new("car")
sc.collection.children.link(COLL)
bpy.context.view_layer.active_layer_collection = bpy.context.view_layer.layer_collection.children["car"]

M = {}


def mats():
    # sr.mat carries layered weathering since round 2 of l1_pullout (streaks, cavity grime, panel tones)
    M["white"] = panel_paint("car_white", HULL_PAINT, wear=0.72, panel=2.35)
    M["pod"] = pod_cast_paint("car_pod_white", (.47, .49, .455))
    M["pod_column"] = pod_cast_paint("car_pod_column", (.245, .261, .246))
    M["casting"] = sr.mat.paint("car_guide_casting", (.065, .072, .068), rough=.48, wear=.49)
    M["guide_lip"] = sr.mat.paint("car_guide_lip", (.135, .143, .132), rough=.43, wear=.62)
    M["band"] = panel_paint("car_band_smooth", (0.46, 0.47, 0.43), wear=0.62, panel=3.3)
    M["grid"] = panel_paint("car_grid_plate", (0.68, 0.69, 0.64), wear=0.44, panel=3.3, embossed=True)
    M["plate"] = panel_paint("car_plate_white", CARGO_PAINT, wear=0.83, panel=3.2)
    M["grey"] = sr.mat.hull_grey("car_grey", value=0.16, wear=0.5)
    M["belly"] = sr.mat.hull_grey("car_belly", value=0.045, wear=0.6)
    M["module"] = module_mat()
    M["chrome"] = sr.mat.metal_bright("car_chrome", rough=0.22)
    M["mech"] = sr.mat.metal_dark("car_pod_mech", rough=0.45)
    M["pod_base"] = sr.mat.hull_grey("car_pod_base", value=0.06, wear=0.6)
    M["pod_rim"] = sr.mat.hull_white("car_pod_rim", wear=0.7, panel=2.0)
    M["port_can"] = sr.mat.hull_white("car_port_can", wear=0.4, panel=3.0)
    M["rec_fill"] = sr.mat.hull_grey("car_rec_fill", value=0.035, wear=0.6)
    M["chamfer"] = sr.mat.hull_grey("car_pod_chamfer", value=0.3, wear=0.6)
    M["u_dark"] = sr.mat.hull_grey("car_under_grey", value=0.075, wear=0.6)
    M["u_light"] = sr.mat.hull_grey("car_under_light", value=0.16, wear=0.6)
    M["mark_red"] = sr.mat.paint("car_mark_red", (0.42, 0.03, 0.02), wear=0.3)
    M["tri_red"] = sr.mat.paint("car_tri_red", (0.30, 0.015, 0.01), wear=0.4)
    M["worn"] = sr.mat.hull_grey("car_bezel_worn", value=0.09, wear=0.8)
    M["stencil"] = sr.mat.paint("car_stencil_ink", (0.05, 0.05, 0.05), wear=0.5)
    M["label_grey"] = sr.mat.paint("car_label_grey", (0.35, 0.36, 0.36))
    M["pad"] = sr.mat.hull_grey("car_pad", value=0.06, wear=0.6)
    M["dark"] = sr.mat.metal_dark("car_metal_dark", rough=0.5)
    M["metal"] = sr.mat.metal_bright("car_metal", rough=0.35)
    M["glass"] = sr.mat.glass_dark("car_glass")
    M["ink"] = sr.mat.paint("car_ink", (0.025, 0.025, 0.028), rough=0.6, wear=0.15)
    M["mark"] = sr.mat.paint("car_mark_white", (0.72, 0.72, 0.69), rough=0.6, wear=0.35)
    M["tan"] = sr.mat.paint("car_tan", (0.50, 0.38, 0.22), rough=0.5, wear=0.3)
    M["yellow"] = sr.mat.paint("car_yellow", (0.80, 0.55, 0.08), rough=0.5, wear=0.3)
    M["bmark"] = sr.mat.paint("car_belly_mark", (0.12, 0.12, 0.12), rough=0.6, wear=0.4)
    M["lamp"] = sr.mat.emit("car_lamp", (1.0, 0.95, 0.85), 2.0)
    M["red"] = sr.mat.paint("car_red", (0.6, 0.05, 0.03), rough=0.5, wear=0.2)


# ----------------------------------------------------------------------------- mesh helpers
def mk(name, verts, faces, mat, smooth=False, recalc=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.update()
    if recalc:
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
    if smooth:
        me.shade_smooth()
        me.set_sharp_from_angle(angle=math.radians(35))
    ob = bpy.data.objects.new(name, me)
    COLL.objects.link(ob)
    if mat is not None:
        me.materials.append(M[mat] if isinstance(mat, str) else mat)
    return ob


def loft(name, rings, mat, caps=(True, True), smooth=False):
    n = len(rings[0])
    verts = [v for r in rings for v in r]
    faces = []
    for i in range(len(rings) - 1):
        for j in range(n):
            a, b = i * n + j, i * n + (j + 1) % n
            faces.append((a, b, b + n, a + n))
    if caps[0]:
        faces.append(tuple(range(n))[::-1])
    if caps[1]:
        k = (len(rings) - 1) * n
        faces.append(tuple(range(k, k + n)))
    return mk(name, verts, faces, mat, smooth)


def octr(a, b, c, z):
    """Octagon ring (CCW from +Z): half-length a, half-width b, 45-deg chamfer c."""
    return [(a, -b + c, z), (a, b - c, z), (a - c, b, z), (-a + c, b, z),
            (-a, b - c, z), (-a, -b + c, z), (-a + c, -b, z), (a - c, -b, z)]


def box(name, x0, x1, y0, y1, z0, z1, mat, bevel=0.0):
    return sr.geo.box(name, (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)),
                      loc=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), bevel=bevel, mat=M[mat])


def cyl(name, r, z0, z1, x, y, mat, verts=32, bevel=0.0):
    return sr.geo.cyl(name, r, abs(z1 - z0), loc=(x, y, (z0 + z1) / 2), verts=verts, bevel=bevel, mat=M[mat])


def tube(name, p0, p1, r, mat, verts=12):
    return sr.geo.tube(name, p0, p1, r, verts=verts, mat=M[mat])


def rrect(w, h, r, seg=4):
    r = min(r, w / 2 - 1e-4, h / 2 - 1e-4)
    pts = []
    cs = [(w / 2 - r, -h / 2 + r, -90), (w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180)]
    for cx, cy, a0 in cs:
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def plate_rr(name, w, h, r, t, mat, z0=0.0):
    """Rounded-rect slab lying in local XY, from z0 to z0+t."""
    p = rrect(w, h, r)
    return loft(name, [[(x, y, z0) for x, y in p], [(x, y, z0 + t) for x, y in p]], mat)


def frame_rr(name, w, h, r, border, t, mat):
    """Rounded-rect frame (ring) in local XY, thickness t along +Z."""
    o = rrect(w + 2 * border, h + 2 * border, r + border)
    i = rrect(w, h, r)
    n = len(o)
    verts = [(x, y, 0) for x, y in o] + [(x, y, t) for x, y in o] + [(x, y, 0) for x, y in i] + [(x, y, t) for x, y in i]
    f = []
    for j in range(n):
        k = (j + 1) % n
        f += [(j, k, n + k, n + j), (2 * n + k, 2 * n + j, 3 * n + j, 3 * n + k),
              (n + j, n + k, 3 * n + k, 3 * n + j), (k, j, 2 * n + j, 2 * n + k)]
    return mk(name, verts, f, mat, recalc=True)


def disc(name, r, t, mat, verts=24):
    return sr.geo.cyl(name, r, t, loc=(0, 0, t / 2), verts=verts, mat=M[mat])


def on_face(ob, x, y, z, tilt=0.0):
    """Place a face-local object (in XY, normal +Z) on a +Y-facing surface at (x,y,z)."""
    ob.rotation_euler = tuple(math.radians(a) for a in (90 - tilt, 0, 180))
    ob.location = (x, y, z)
    return ob


def label(text, h, mat, x, y, z, tilt=0.0, font=FONT, extrude=0.01, sx=1.0):
    if font == FONT and not text.replace(" ", "").isdigit():
        font = FONT_B                  # Bahnschrift's E mis-reads once stretched; letters use Arial Bold
    ob = sr.geo.label(text, h, mat=M[mat], font=font, extrude=extrude)
    if sx != 1.0:                      # film lettering is wider than Bahnschrift: stretch along reading axis
        for v in ob.data.vertices:
            v.co.x *= sx
    return on_face(ob, x, y, z, tilt)


def slope_y(z):
    return B - SLOPE * (z - Z_BAND1)


def join(objs, name):
    objs = [o for o in objs if o is not None]
    bpy.context.view_layer.update()   # matrix_world of freshly placed objects is stale until updated
    return sr.geo.join(objs, name) if objs else None


def rotz180(objs):
    R = Matrix.Rotation(math.pi, 4, 'Z')
    bpy.context.view_layer.update()
    for o in objs:
        if o is not None:
            o.matrix_world = R @ o.matrix_world
    return objs


def cut(ob, cutter):
    """Boolean difference (exact), cutter faces keep the cutter material; cutter deleted."""
    md = ob.modifiers.new("cut", 'BOOLEAN')
    md.operation, md.solver, md.object = 'DIFFERENCE', 'EXACT', cutter
    md.material_mode = 'TRANSFER'
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.clear()
    old = ob.data
    ob.data = me
    bpy.data.meshes.remove(old)
    bpy.data.objects.remove(cutter)
    return ob


def raised_grid(name, regions, holes, z_face_y, size=0.105, pitch=0.122, h=0.012):
    """Embossed square-grid plating on a +Y face: little raised squares in regions [(x0,x1,z0,z1)],
    skipping holes [(x0,x1,z0,z1)]."""
    verts, faces = [], []
    s = size / 2
    for (x0, x1, z0, z1) in regions:
        nx, nz = int((x1 - x0) / pitch), int((z1 - z0) / pitch)
        ox = x0 + ((x1 - x0) - nx * pitch) / 2 + pitch / 2
        oz = z0 + ((z1 - z0) - nz * pitch) / 2 + pitch / 2
        for i in range(nx):
            for k in range(nz):
                cx, cz = ox + i * pitch, oz + k * pitch
                if any(hx0 - s <= cx <= hx1 + s and hz0 - s <= cz <= hz1 + s for hx0, hx1, hz0, hz1 in holes):
                    continue
                b = len(verts)
                y0, y1 = z_face_y, z_face_y + h
                for (dx, dz) in ((-s, -s), (s, -s), (s, s), (-s, s)):
                    verts.append((cx + dx, y0, cz + dz))
                for (dx, dz) in ((-s * 0.8, -s * 0.8), (s * 0.8, -s * 0.8), (s * 0.8, s * 0.8), (-s * 0.8, s * 0.8)):
                    verts.append((cx + dx, y1, cz + dz))
                faces.append((b + 4, b + 7, b + 6, b + 5))
                for j in range(4):
                    k2 = (j + 1) % 4
                    faces.append((b + j, b + 4 + j, b + 4 + k2, b + k2))
    return mk(name, verts, faces, "white", recalc=False)


# ----------------------------------------------------------------------------- film-polish helpers (l1_pullout r2)
def pod_cast_paint(name, rgb):
    """Mottled enamel with vertical runoff across the face of each continuous casting."""
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nt = material.node_tree
    shader = nt.nodes.get("Principled BSDF")
    shader.inputs["Metallic"].default_value = .18
    shader.inputs["Roughness"].default_value = .56
    uv = nt.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    stretch = nt.nodes.new("ShaderNodeVectorMath")
    stretch.operation = 'MULTIPLY'
    stretch.inputs[1].default_value = (1.6, 1.6, .20)
    nt.links.new(uv, stretch.inputs[0])
    streak = nt.nodes.new("ShaderNodeTexNoise")
    nt.links.new(stretch.outputs["Vector"], streak.inputs["Vector"])
    streak.inputs["Scale"].default_value = 1
    streak.inputs["Detail"].default_value = 3.2
    stain = nt.nodes.new("ShaderNodeValToRGB")
    for elem, pos, level in zip(stain.color_ramp.elements, (.24,.75), (.63,1.06)):
        elem.position = pos
        elem.color = (*[v*level for v in rgb],1)
    nt.links.new(streak.outputs["Fac"],stain.inputs[0])
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.inputs["Distance"].default_value = .68
    ao.samples = 6
    dirt = nt.nodes.new("ShaderNodeMixRGB")
    dirt.inputs[1].default_value = (*[v*.43 for v in rgb],1)
    nt.links.new(ao.outputs["AO"],dirt.inputs[0])
    nt.links.new(stain.outputs[0],dirt.inputs[2])
    nt.links.new(dirt.outputs[0],shader.inputs["Base Color"])
    return material


def panel_paint(name, paint, wear, panel, embossed=False):
    """Weathered smooth sheet, with pressed relief reserved for individual removable covers."""
    m = sr.mat._painted(name, "car_panel", paint, wear, panel, line_dark=0.72, rough=0.56,
                        grime=(0.077, 0.083, 0.069), coat=0.035, bump=0.17)
    nt = m.node_tree
    bsdf = [n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"][0]
    # Sparse paint chips survive close inspection. Dense 55/m chips read as stippling in the pull-out.
    for n in nt.nodes:
        if n.type == 'TEX_NOISE' and n.inputs["Scale"].default_value == 55.0:
            for link in n.outputs["Fac"].links:
                if link.to_node.type == 'MAP_RANGE':
                    link.to_node.inputs["From Min"].default_value = 0.74
                    link.to_node.inputs["From Max"].default_value = 0.86
    tc = nt.nodes.new("ShaderNodeTexCoord")
    # Fine horizontal abrasion breaks up sunlit paint on the slope and recessed cargo shutters.
    scale = nt.nodes.new("ShaderNodeVectorMath")
    scale.operation = 'MULTIPLY'
    scale.inputs[1].default_value = (0.42, 0.65, 24.0)
    nt.links.new(tc.outputs["Object"], scale.inputs[0])
    abrasion = nt.nodes.new("ShaderNodeTexNoise")
    abrasion.inputs["Scale"].default_value = 1.0
    abrasion.inputs["Detail"].default_value = 2.5
    nt.links.new(scale.outputs["Vector"], abrasion.inputs["Vector"])
    stain = nt.nodes.new("ShaderNodeValToRGB")
    stain.color_ramp.elements[0].position = 0.32
    stain.color_ramp.elements[0].color = (0.68, 0.69, 0.66, 1.0)
    stain.color_ramp.elements[1].position = 0.65
    nt.links.new(abrasion.outputs["Fac"], stain.inputs[0])
    tint = nt.nodes.new("ShaderNodeMixRGB")
    tint.blend_type = 'MULTIPLY'
    tint.inputs[0].default_value = 1.0
    nt.links.new(bsdf.inputs["Base Color"].links[0].from_socket, tint.inputs[1])
    nt.links.new(stain.outputs[0], tint.inputs[2])
    nt.links.new(tint.outputs[0], bsdf.inputs["Base Color"])
    if not embossed:
        return m
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])

    def m_(op, a, b=None):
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
        d = m_('ABSOLUTE', m_('SUBTRACT', m_('FRACT', m_('DIVIDE', c, GRID_PITCH)), 0.5))
        return m_('SUBTRACT', 1.0, m_('POWER', m_('MULTIPLY', d, 2.0), 3.0))
    h = m_('MULTIPLY', cell(sep.outputs["X"]), cell(sep.outputs["Z"]))
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.9
    bp.inputs["Distance"].default_value = GRID_RELIEF
    nt.links.new(h, bp.inputs["Height"])
    if bsdf.inputs["Normal"].links:
        nt.links.new(bsdf.inputs["Normal"].links[0].from_socket, bp.inputs["Normal"])
    nt.links.new(bp.outputs[0], bsdf.inputs["Normal"])
    return m


def module_mat():
    """Dark grey worn paint of the porthole modules (film 1595-1631)."""
    m = bpy.data.materials.new("car_module_dark")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 3.0
    n1.inputs["Detail"].default_value = 8.0
    n1.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.3
    ramp.color_ramp.elements[0].color = (0.016, 0.018, 0.019, 1)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = (0.05, 0.055, 0.055, 1)
    nt.links.new(n1.outputs["Fac"], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.58
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.15
    nt.links.new(n1.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs[0], b.inputs["Normal"])
    nt.links.new(b.outputs[0], out.inputs["Surface"])
    return m


def rr_pts(w, h, r, seg=6):
    """Rounded rectangle (x, z) points, CCW, same count for any size."""
    r = min(r, w / 2 - 1e-3, h / 2 - 1e-3)
    pts = []
    for cx, cz, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg)
            pts.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    return pts


def pill_pts(w, h, r, seg=8):
    pts = []
    for cz, a0 in ((h / 2 - r, 0), (-h / 2 + r, 180)):
        for k in range(seg + 1):
            a = math.radians(a0 + 180 * k / seg)
            pts.append((r * math.cos(a) * (w / (2 * r)), cz + r * math.sin(a)))
    return pts


def loops_mesh(name, loops, mat, cap_last=False, smooth=True):
    """Bridge equal-count loops in order (open tube), optional cap on the last loop."""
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
    return mk(name, verts, faces, mat, smooth=smooth, recalc=False)


# ============================================================================= hull
def build_hull_core():
    """Cargo-band core, lip, window band block, top ledge (octagonal prisms)."""
    core = loft("hull_cargo_core", [octr(A - 0.6, CARGO_Y, C - 0.4, Z_SILL1 - 0.05),
                                    octr(A - 0.6, CARGO_Y, C - 0.4, Z_CARGO1)], "white")
    lip = loft("hull_lip", [octr(A - 0.4, B - 0.6, C - 0.3, Z_CARGO1), octr(A - 0.4, B - 0.6, C - 0.3, Z_LIP1)], "grey")
    band = loft("hull_band", [octr(A, B, C, Z_LIP1), octr(A, B, C, Z_BAND1)], "white")
    under = loft("hull_band_ledge_low", [octr(A + 0.12, B + 0.12, C + 0.05, Z_LIP1 - 0.25),
                                          octr(A + 0.12, B + 0.12, C + 0.05, Z_LIP1)], "white")
    ledge = loft("hull_band_ledge", [octr(A + 0.25, B + 0.25, C + 0.1, Z_BAND1 - 0.18),
                                     octr(A + 0.25, B + 0.25, C + 0.1, Z_BAND1 + 0.07)], "white")
    cuts = []
    for sx in (1, -1):
        for sy in (1, -1):
            x = sx * DOOR_X
            y0, y1 = sorted((sy * (B - 0.4), sy * (B + 1.0)))
            cuts.append(box("cut_door", x - DOOR_W / 2 - 0.18, x + DOOR_W / 2 + 0.18, y0, y1, Z_LIP1 - 0.01, Z_BAND1 + 0.01, "dark"))
    cut(band, join(cuts, "cut_doors"))          # cut the clean band prism only (exact boolean)
    hc = join([core, band, under, ledge], "hull_core")
    return [hc, lip]


def build_hull_upper():
    """Sloped upper band (leans in SLOPE on all sides) up to the roof deck."""
    d = SLOPE * (Z_DECK - Z_BAND1)
    return [loft("hull_upper", [octr(A, B, C, Z_BAND1), octr(A - d, B - d, C - 0.6 * d / 1.0 * 0.5, Z_DECK)], "white")]


def build_hull_shoulders():
    """Two raised end blocks continuing the slope to the shoulder top, inner faces sloped."""
    out = []
    d0 = SLOPE * (Z_DECK - Z_BAND1)
    d1 = SLOPE * (Z_SHOULDER - Z_BAND1)
    for sx in (1, -1):
        def ring(z, xin, d):
            a, b = A - d, B - d
            c = C - 0.6 * d * 0.5
            pts = [(xin, -b), (a - c, -b), (a, -b + c), (a, b - c), (a - c, b), (xin, b)]
            return [(sx * x, y, z) for x, y in pts]
        r0, r1 = ring(Z_DECK, SH_IN - 2.0, d0), ring(Z_SHOULDER, SH_IN, d1)
        if sx < 0:
            r0, r1 = r0[::-1], r1[::-1]
        out.append(loft(f"hull_shoulder_{'px' if sx > 0 else 'nx'}", [r0, r1], "white"))
    return out


def build_roof_pad():
    return [box("roof_pad", -PAD_X, PAD_X, -PAD_Y, PAD_Y, Z_DECK - 0.1, Z_PAD, "pad", bevel=0.2)]


def emblem(name, w, mat_dark="ink", mat_light="mark"):
    """Winged emblem in local XY, width w (wings) centred, normal +Z (tiny relief)."""
    s = w / 6.0
    parts = []
    rr = 0.95 * s
    d = disc(name + "_disc", rr, 0.02, mat_dark, 32)
    parts.append(d)
    ring = sr.geo.ring(name + "_ring", rr * 1.12, 0.05 * s, loc=(0, 0, 0.01), mat=M[mat_dark], segs=48)
    parts.append(ring)
    # tower/arch symbol in the light colour
    for (x0, x1) in ((-0.42, -0.06), (0.06, 0.42)):
        v = [(x0 * s, -0.7 * s, 0.025), (x1 * s, -0.7 * s, 0.025), (0.07 * s * (1 if x1 > 0 else -1) * 0.3, 0.75 * s, 0.025)]
        parts.append(mk(name + "_tw", v + [(a, b, 0.035) for a, b, _ in v], [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)], mat_light))
    parts.append(box(name + "_bar", -0.08 * s, 0.08 * s, -0.75 * s, 0.6 * s, 0.03, 0.045, mat_dark))
    parts.append(box(name + "_base", -0.6 * s, 0.6 * s, -0.78 * s, -0.62 * s, 0.025, 0.04, mat_light))
    # wings: 3 tapered bars each side
    for sgn in (1, -1):
        for k, (ln, y) in enumerate(((2.05, 0.32), (1.75, 0.02), (1.40, -0.28))):
            x0 = 1.12 * s
            x1 = x0 + ln * s
            h = 0.2 * s
            v = [(x0, y * s - h / 2), (x1 - 0.25 * s, y * s - h / 2), (x1, y * s + h / 2), (x0, y * s + h / 2)]
            v = [(sgn * a, b) for a, b in v]
            ob = loft(name + f"_w{k}", [[(a, b, 0.0) for a, b in v], [(a, b, 0.03) for a, b in v]], mat_dark)
            parts.append(ob)
    return join(parts, name)


def build_roof_pad_markings():
    o = []
    z = Z_PAD + 0.005
    big = sr.geo.label("02", 6.5, loc=(0.5, -1.5, z), mat=M["mark"], font=FONT, extrude=0.01)
    ueg = sr.geo.label("UEG", 2.2, loc=(1.8, 7.0, z), mat=M["mark"], font=FONT_B, extrude=0.01)
    o += [big, ueg]
    for x in (8.1, -5.1):
        o.append(box("pad_line", x - 0.09, x + 0.09, -6.3, 4.3, Z_PAD - 0.01, Z_PAD + 0.012, "mark"))
    em = emblem("pad_emblem", 3.2, "mark", "pad")
    em.location = (2.4, -9.6, z)
    em.rotation_euler = (0, 0, math.radians(90))
    o.append(em)
    return [join(o, "roof_pad_markings")]


def build_roof_hatches():
    o = []
    for x in (8.1, -5.1):
        for y in (-7.4, 5.4):
            o.append(box("hatch", x - 0.35, x + 0.35, y - 0.35, y + 0.35, Z_PAD - 0.05, Z_PAD + 0.03, "dark"))
    for y in (-11.5, 11.5):
        o.append(box("pad_slot", -4, 4, y - 0.15, y + 0.15, Z_PAD - 0.05, Z_PAD + 0.02, "dark"))
    return [join(o, "roof_hatches")]


def build_roof_skylight():
    """Glazed strip on the -X end slope (design sheet: 3 dark glazed bays; f870 trough)."""
    o = []
    za, zb = Z_BAND1 + 1.0, Z_SHOULDER - 0.6
    xa = -(A - SLOPE * (za - Z_BAND1)) - 0.02
    xb = -(A - SLOPE * (zb - Z_BAND1)) - 0.02
    n = math.sqrt(1 + SLOPE ** 2)
    nx, nz = -1 / n, SLOPE / n          # outward normal of the -X end slope
    for k, yc in enumerate((-6.4, 0.0, 6.4)):
        w = 5.6
        # dark glass panel slightly sunk, frame proud
        v0 = [(xa, yc - w / 2, za), (xa, yc + w / 2, za), (xb, yc + w / 2, zb), (xb, yc - w / 2, zb)]
        o.append(mk(f"sky_glass{k}", [(x + nx * 0.02, y, z + nz * 0.02) for x, y, z in v0], [(0, 1, 2, 3)], "glass", recalc=False))
        for (y0, y1) in ((yc - w / 2 - 0.25, yc - w / 2), (yc + w / 2, yc + w / 2 + 0.25)):
            v = [(xa, y0, za), (xa, y1, za), (xb, y1, zb), (xb, y0, zb)]
            o.append(loft(f"sky_fr{k}", [v, [(x + nx * 0.25, y, z + nz * 0.25) for x, y, z in v]], "white"))
        for zz in (za + 0.6, (za + zb) / 2, zb - 0.6):   # ribs
            xx = -(A - SLOPE * (zz - Z_BAND1))
            o.append(tube("sky_rib", (xx + nx * 0.1, yc - w / 2, zz + nz * 0.1), (xx + nx * 0.1, yc + w / 2, zz + nz * 0.1), 0.06, "metal", 6))
    for z, w in ((za - 0.12, 0.25), (zb + 0.12, 0.25)):
        xx = -(A - SLOPE * (z - Z_BAND1))
        o.append(box("sky_sill", xx - 0.25, xx + 0.05, -9.9, 9.9, z - w / 2, z + w / 2, "white"))
    # hazard edge below the glazing
    xx = -(A - SLOPE * (za - 0.45 - Z_BAND1))
    o.append(box("sky_hazard", xx - 0.03, xx + 0.02, -9.5, 9.5, za - 0.6, za - 0.3, "yellow"))
    for i in range(24):
        y = -9.2 + i * 0.8
        o.append(box("sky_hz", xx - 0.045, xx - 0.025, y, y + 0.35, za - 0.6, za - 0.3, "ink"))
    o.append(tube("sky_rod", (xa + nx * 0.6, -9.6, za + 0.3), (xa + nx * 0.6, 9.6, za + 0.3), 0.12, "metal", 8))
    return [join(o, "roof_skylight")]


def build_shoulder_vents():
    o = []
    for sx in (1, -1):
        for sy in (1, -1):
            x, y = sx * 16.4, sy * 9.6
            o.append(box("vent", x - 1.3, x + 1.3, y - 0.5, y + 0.5, Z_SHOULDER - 0.05, Z_SHOULDER + 0.35, "grey"))
            for k in (-0.8, 0, 0.8):
                o.append(cyl("vent_hole", 0.28, Z_SHOULDER + 0.3, Z_SHOULDER + 0.37, x + k, y, "dark", 12))
        # dark slot on the end slope near the top (f1700 / f1680)
        z = Z_SHOULDER - 1.0
        xx = sx * (A - SLOPE * (z - Z_BAND1))
        o.append(box("end_slot", xx - 0.3, xx + 0.3, 9.5, 11.0, z - 0.35, z + 0.35, "dark"))
        o.append(box("end_slot", xx - 0.3, xx + 0.3, -11.0, -9.5, z - 0.35, z + 0.35, "dark"))
    return [join(o, "shoulder_vents")]


# ----------------------------------------------------------------------------- long side
def win_holes():
    h = []
    for x in WIN_X:
        for s in (1, -1):
            h.append((s * x - WIN_W / 2 - 0.12, s * x + WIN_W / 2 + 0.12, WIN_Z - WIN_H / 2 - 0.12, WIN_Z + WIN_H / 2 + 0.12))
    for s in (1, -1):
        w, hh = END_WIN
        h.append((s * END_WIN_X - w / 2 - 0.15, s * END_WIN_X + w / 2 + 0.15, WIN_Z - hh / 2 - 0.15, WIN_Z + hh / 2 + 0.15))
        # stencil area
        h.append((s * 13.0 - 0.1 if s > 0 else -14.9, s * 14.9 if s > 0 else -13.0 + 0.1, 5.0, 6.5))
    return h


def build_window_band_plating(side):
    """Embossed square-grid plating on the window band (+Y high detail only)."""
    if side < 0 or not OUT_DETAIL:
        return []
    regs = []
    zA, zB = Z_LIP1 + 0.15, Z_BAND1 - 0.25
    for s in (1, -1):
        for (x0, x1) in ((1.25, 4.0), (4.15, 8.15), (10.35, 13.4), (13.55, 16.6)):
            a, b = sorted((s * x0, s * x1))
            regs.append((a, b, zA, Z_BAND1 - 0.95))
            regs.append((a, b, Z_BAND1 - 0.85, zB))
    # flat plates with the film's fine pillow grid (material), frames, rivet columns, stencil corner marks
    holes = [h for h in win_holes() if h[3] - h[2] < 1.4]   # the stencil area keeps its grid (film 1619)
    bm = bmesh.new()
    y = B + 0.004
    for (x0, x1, z0, z1) in regs:
        nx, nz = max(1, int(round((x1 - x0) / 0.05))), max(1, int(round((z1 - z0) / 0.05)))
        for i in range(nx):
            for k in range(nz):
                a, b_ = x0 + (x1 - x0) * i / nx, x0 + (x1 - x0) * (i + 1) / nx
                c, d = z0 + (z1 - z0) * k / nz, z0 + (z1 - z0) * (k + 1) / nz
                mx_, mz_ = (a + b_) / 2, (c + d) / 2
                if any(h[0] + 0.07 < mx_ < h[1] - 0.07 and h[2] + 0.07 < mz_ < h[3] - 0.07 for h in holes):
                    continue
                vs = [bm.verts.new((a, y, c)), bm.verts.new((a, y, d)), bm.verts.new((b_, y, d)), bm.verts.new((b_, y, c))]
                face = bm.faces.new(vs)
                # 1613/1631: the cover beside the +X porthole includes the CUT HERE stencil.
                face.material_index = int(x0 >= 10.35)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    me = bpy.data.meshes.new("window_band_plating")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M["band"])
    me.materials.append(M["grid"])
    plates = bpy.data.objects.new("window_band_plating", me)
    COLL.objects.link(plates)
    o = []
    for (x0, x1, z0, z1) in regs:
        for (a, b_, c, d) in ((x0, x1, z1 - 0.02, z1 + 0.02), (x0, x1, z0 - 0.02, z0 + 0.02),
                              (x0 - 0.02, x0 + 0.02, z0, z1), (x1 - 0.02, x1 + 0.02, z0, z1)):
            o.append(box("plate_frame", a, b_, B + 0.0, B + 0.02, c, d, "plate"))
    # The division beside CUT HERE in 1613 is a narrow metal strip with a fastener row.
    # The embossed cover lies either side of this smooth strip.
    o.append(box("cut_here_joint", 14.98, 15.06, B + 0.005, B + 0.013,
                 zA, zB, "band", bevel=0.003))
    for s_ in (1, -1):
        for xs in (15.02, 10.3, 4.08):
            for k in range(14):
                z = 5.85 - 0.1 + k * 0.13
                o.append(sr.geo.cyl("rivet", 0.018, 0.012, loc=(s_ * xs, B + 0.014, z), rot=(90, 0, 0), verts=8, mat=M["dark"]))
        for (cx, cz, ux, uz) in ((14.87, 6.29, -1, -1), (13.18, 6.29, 1, -1), (14.87, 4.84, -1, 1), (13.18, 4.84, 1, 1)):
            xa, xb = sorted((s_ * cx, s_ * (cx + ux * 0.09)))
            o.append(box("brk", xa, xb, B + 0.008, B + 0.014, cz - 0.006, cz + 0.006, "ink"))
            za, zb = sorted((cz, cz + uz * 0.09))
            o.append(box("brk", s_ * cx - 0.006, s_ * cx + 0.006, B + 0.008, B + 0.014, za, zb, "ink"))
    return [plates, join(o, "window_band_plating_frames")]


def build_side_windows(side):
    o = []
    y = B
    for s in (1, -1):
        for x in WIN_X:
            fr = on_face(frame_rr("win_frame", WIN_W, WIN_H, 0.14, 0.035, 0.05, "grey"), s * x, y, WIN_Z)
            gl = on_face(plate_rr("win_glass", WIN_W, WIN_H, 0.14, 0.02, "glass"), s * x, y + 0.004, WIN_Z)
            o += [fr, gl]
        w, h = END_WIN
        o.append(on_face(frame_rr("ewin_frame", w, h, 0.15, 0.04, 0.05, "grey"), s * END_WIN_X, y, WIN_Z))
        o.append(on_face(plate_rr("ewin_glass", w, h, 0.15, 0.02, "glass"), s * END_WIN_X, y + 0.004, WIN_Z))
    return [join(o, f"side_windows_{'py' if side > 0 else 'ny'}")]


def port(name, r, x, y, z):
    fr = on_face(sr.geo.ring(name + "_r", r + 0.05, 0.05, segs=24, mat=M["plate"]), x, y + 0.03, z)
    gl = on_face(disc(name + "_g", r, 0.02, "glass"), x, y + 0.01, z)
    return [fr, gl]


def build_side_doors(side):
    o = []
    for s in (1, -1):
        x = s * DOOR_X
        z0, z1 = Z_LIP1 + 0.1, Z_LIP1 + 0.1 + DOOR_H
        o.append(box("door_panel", x - DOOR_W / 2, x + DOOR_W / 2, B - 0.35, B - 0.15, z0, z1, "grey"))
        for (a, b) in ((-DOOR_W / 2 - 0.18, -DOOR_W / 2), (DOOR_W / 2, DOOR_W / 2 + 0.18)):
            o.append(box("door_jamb", x + a, x + b, B - 0.35, B + 0.06, Z_LIP1 - 0.25, Z_BAND1 + 0.07, "white"))
        o.append(box("door_head", x - DOOR_W / 2, x + DOOR_W / 2, B - 0.35, B + 0.02, z1, Z_BAND1, "grey"))
        o += port("door_port", 0.27, x, B - 0.15, PORT_Z)
        o.append(box("door_label", x - 0.4, x + 0.4, B - 0.15, B - 0.13, 5.2, 5.4, "plate"))
    # cut the door openings out of the band block is not needed: panels sit inside jambs; mask band face
    return [join(o, f"side_doors_{'py' if side > 0 else 'ny'}")]


def build_centre_port_panel(side):
    o = [box("cpanel", -0.95, 0.95, B, B + 0.08, Z_LIP1 + 0.15, Z_BAND1 - 0.2, "plate", bevel=0.03)]
    o += port("cport", 0.28, 0, B + 0.08, 6.15)
    if side > 0:
        o.append(label("SYSTEM ACCESS", 0.07, "ink", 0, B + 0.09, 5.4))
        o.append(label("KEEP CLEAR 2.0M", 0.05, "ink", 0, B + 0.09, 5.25))
    return [join(o, f"centre_port_panel_{'py' if side > 0 else 'ny'}")]


def build_band_end_lamps(side):
    """Dark porthole modules at both ends of the window band (film 1595-1631, triangulated from 5 frames:
    centre |x| 17.9, z 5.72, face y 16.45, 2.42 x 2.45 m, deep rounded bezel, glass 1.70 x 0.84 m), small red
    triangles, '725A', bezel fasteners and worn lip. Glass is a separate object per module
    (band_end_glass_px/nx_*) so a shot can make it see-through."""
    MX, MZ, YF, YB = 17.9, 5.72, 16.45, 14.4
    MW, MH, MR = 2.42, 2.45, 0.38
    BW, BH, BR = 2.0, 1.12, 0.32
    GW, GH, GR, GY = 1.70, 0.84, 0.18, 16.16
    o, glass = [], []
    for s_ in (1, -1):
        x0 = s_ * MX

        def lp(w, h, r, y):
            return [(x0 + px, y, MZ + pz) for px, pz in rr_pts(w, h, r)]
        loops = [lp(MW, MH, MR, YB), lp(MW, MH, MR, YF - 0.1), lp(MW - 0.08, MH - 0.08, MR - 0.04, YF - 0.01),
                 lp(MW - 0.16, MH - 0.16, MR - 0.06, YF), lp(BW + 0.08, BH + 0.08, BR + 0.04, YF), lp(BW, BH, BR, YF - 0.04),
                 lp(BW - 0.12, BH - 0.12, BR - 0.05, YF - 0.12), lp(GW + 0.14, GH + 0.14, GR + 0.06, GY + 0.06),
                 lp(GW + 0.02, GH + 0.02, GR, GY + 0.01), lp(GW, GH, GR, GY - 0.12)]
        o.append(loops_mesh("wmod_body", loops, "module"))
        glass.append(loops_mesh(f"band_end_glass_{'px' if s_ > 0 else 'nx'}_{'py' if side > 0 else 'ny'}",
                                [lp(GW + 0.01, GH + 0.01, GR, GY), lp(0.001, 0.001, 0.0, GY)], "glass", smooth=False))
        for dz, flip in ((0.8, -1), (-0.8, 1)):
            h = 0.085
            v = [(x0 - 0.06, YF + 0.004, MZ + dz - flip * h / 2), (x0 + 0.06, YF + 0.004, MZ + dz - flip * h / 2),
                 (x0, YF + 0.004, MZ + dz + flip * h / 2)]
            o.append(mk("wmod_tri", v, [(0, 1, 2)], "tri_red", recalc=False))
        if side > 0:
            lab = sr.geo.label("725A", 0.055, loc=(x0 - s_ * 0.42, YF + 0.003, MZ - 0.68), mat=M["label_grey"])
            lab.rotation_euler = (math.radians(90), 0, math.radians(180))
            o.append(lab)
            bw, bh = BW + 0.16, BH + 0.16
            for k in range(9):
                for z in (MZ + bh / 2 + 0.06, MZ - bh / 2 - 0.06):
                    o.append(sr.geo.cyl("bolt", 0.022, 0.02, loc=(x0 - bw / 2 + bw * k / 8, YF + 0.01, z), rot=(90, 0, 0), verts=8, mat=M["dark"]))
            for k in range(1, 4):
                for x in (x0 - bw / 2 - 0.06, x0 + bw / 2 + 0.06):
                    o.append(sr.geo.cyl("bolt", 0.022, 0.02, loc=(x, YF + 0.01, MZ - bh / 2 + bh * k / 4), rot=(90, 0, 0), verts=8, mat=M["dark"]))
            lo = lp(BW + 0.03, BH + 0.03, BR + 0.01, YF + 0.004)
            li = lp(BW - 0.02, BH - 0.02, BR - 0.01, YF + 0.004)
            lb = lp(BW - 0.04, BH - 0.04, BR - 0.01, YF - 0.03)
            n = len(lo)
            faces = []
            for k in range(n):
                k2 = (k + 1) % n
                faces += [(k, k2, n + k2, n + k), (n + k, n + k2, 2 * n + k2, 2 * n + k)]
            o.append(mk("bezel_lip", lo + li + lb, faces, "worn", recalc=False))
    sfx = 'py' if side > 0 else 'ny'
    return [join(o, f"band_end_lamps_{sfx}")] + glass


def build_hull_end_stencils(side):
    """+Y side, +X end, left of the porthole (film 1619/1631): 'NO STEP' on the band chamfer, 'C-121' and a
    hatch outline lower down (chamfer plane x + y = 33)."""
    if side < 0:
        return []
    o = []
    for txt, (x, y, z), h in (("NO", (21.69, 11.41, 4.60), 0.13), ("STEP", (21.69, 11.41, 4.40), 0.13),
                              ("C-121", (19.63, 13.47, 3.15), 0.16)):
        o.append(sr.geo.label(txt, h, loc=(x, y, z), rot=(90, 0, 135), mat=M["stencil"], extrude=0.002))
    u = Vector((-1, 1, 0)).normalized()
    c = Vector((19.6, 33.0 - 19.6, 2.6)) + Vector((1, 1, 0)).normalized() * 0.012
    for (du, dz, lw, lh) in ((0, 0.8, 2.3, 0.03), (0, -0.8, 2.3, 0.03), (-1.15, 0, 0.03, 1.6), (1.15, 0, 0.03, 1.6)):
        p_ = c + u * du + Vector((0, 0, dz))
        o.append(sr.geo.box("hatch", (lw, 0.01, lh), loc=tuple(p_), rot=(0, 0, 135), mat=M["stencil"]))
    return [join(o, "hull_end_stencils")]


def build_rescue_stencil(side):
    if side < 0:
        return []
    o = []
    for s in (1, -1):
        x = s * 13.95
        for k, t in enumerate(("CUT HERE", "FOR", "EMERGENCY", "RESCUE")):
            o.append(label(t, 0.11, "ink", x, B + 0.03, 6.25 + DZ_WIN - k * 0.2, extrude=0.004))
        # yellow arrow pointing at the window (towards smaller |X|, up)
        ax = x - s * 0.35
        arr = mk("arrow", [(0, -0.06, 0), (0.45, -0.06, 0), (0.45, -0.13, 0), (0.62, 0, 0), (0.45, 0.13, 0), (0.45, 0.06, 0), (0, 0.06, 0)],
                 [(0, 1, 5, 6), (2, 3, 4, 5, 1)], "yellow", recalc=False)
        on_face(arr, ax, B + 0.035, 5.35 + DZ_WIN)
        arr.rotation_euler = (math.radians(90), math.radians(-25 if s > 0 else 25), math.radians(180 if s > 0 else 0))
        o.append(arr)
    return [join(o, "rescue_stencil")]


def build_band_seams(side):
    o = []
    for x in (1.05, 8.2, 10.25, 13.45, 16.7):
        for s in (1, -1):
            o.append(box("seam", s * x - 0.03, s * x + 0.03, B - 0.01, B + 0.012, Z_LIP1, Z_BAND1 - 0.18, "dark"))
    o.append(box("seam_h", -17, 17, B - 0.01, B + 0.01, 6.38, 6.43, "dark"))
    return [join(o, f"band_seams_{'py' if side > 0 else 'ny'}")]


def build_latch_fittings(side):
    o = []
    for s in (1, -1):
        x = s * DOOR_X
        z = Z_BAND1 + 0.5
        y = slope_y(z)
        o.append(box("latch_base", x - 0.35, x + 0.35, y - 0.3, y + 0.15, z - 0.35, z + 0.3, "ink"))
        o.append(box("latch_tab", x - 0.1, x + 0.1, y - 0.1, y + 0.05, z, z + 0.9, "ink"))
        o.append(tube("latch_arm", (x, y + 0.1, z + 0.1), (x + s * 0.9, y + 0.5, z - 0.2), 0.07, "ink", 6))
    return [join(o, f"latch_fittings_{'py' if side > 0 else 'ny'}")]


def build_upper_band_markings(side):
    o = []
    z = 9.0
    y = slope_y(z) + 0.02
    o.append(label("UEG", 1.0, "ink", 14.8, y, z, tilt=TILT, sx=1.45))
    o.append(label("02", 1.2, "ink", -15.0, y, z + 0.05, tilt=TILT, sx=1.4))
    o.append(label("SEV", 0.42, "ink", -12.4, slope_y(z + 0.25) + 0.02, z + 0.25, tilt=TILT, sx=1.3))
    return [join(o, f"upper_band_markings_{'py' if side > 0 else 'ny'}")]


def build_cargo_plates(side):
    o = []
    y0 = CARGO_Y
    for s in (1, -1):
        x0, x1 = sorted((s * 10.9, s * 16.3))
        o.append(box("side_plate", x0, x1, y0, y0 + 0.18, 0.1, 3.0, "plate", bevel=0.04))
        o.append(box("side_plate_rim", x0 - 0.12, x1 + 0.12, y0, y0 + 0.1, -0.05, 3.15, "grey"))
    o.append(box("gate_plate", -7.2, 7.2, y0, y0 + 0.25, Z_SILL1 + 0.05, Z_CARGO1 - 0.05, "plate"))
    for z in (0.35, 2.2, 3.0):
        o.append(box("gate_groove", -7.1, 7.1, y0 + 0.24, y0 + 0.262, z, z + 0.04, "grey"))
    o.append(box("gate_topline", -7.1, 7.1, y0 + 0.24, y0 + 0.26, 3.05, 3.2, "tan"))
    return [join(o, f"cargo_plates_{'py' if side > 0 else 'ny'}")]


def build_plate_markings(side):
    o = []
    yp = CARGO_Y + 0.19
    # SEV-02 boxed label at +X, UEG at -X
    o.append(label("SEV-02", 0.8, "ink", 13.6, yp, 2.0, font=FONT_B))
    o.append(label("JRB UEG-G/E09A", 0.22, "ink", 13.6, yp, 1.05))
    for (a, b, c, d) in ((11.15, 16.05, 2.62, 2.68), (11.15, 16.05, 1.32, 1.38), (11.15, 11.21, 1.32, 2.68), (15.99, 16.05, 1.32, 2.68)):
        o.append(box("sev_box", a, b, yp - 0.01, yp + 0.004, c, d, "ink"))
    o.append(label("UEG", 0.6, "ink", -13.6, yp, 1.7, sx=1.3))
    ygt = CARGO_Y + 0.26
    em = emblem("gate_emblem", 6.0)
    on_face(em, 0.0, ygt, 1.25)
    o.append(em)
    o.append(label("02", 0.55, "ink", -4.9, ygt, 2.4, font=FONT_B))
    # hazard stripe
    o.append(box("hazard", -5.2, 5.2, ygt - 0.005, ygt + 0.004, -1.07, -0.65, "yellow"))
    for i in range(26):
        x = -5.05 + i * 0.4
        v = [(x, -1.05), (x + 0.16, -1.05), (x + 0.3, -0.67), (x + 0.14, -0.67)]
        ob = loft("hz", [[(a, ygt + 0.004, b) for a, b in v], [(a, ygt + 0.012, b) for a, b in v]], "ink")
        o.append(ob)
    return [join(o, f"plate_markings_{'py' if side > 0 else 'ny'}")]


def build_number_strips(side):
    o = []
    for s in (1, -1):
        x0, x1 = sorted((s * 7.25, s * 8.3))
        o.append(box("numstrip", x0, x1, CARGO_Y, CARGO_Y + 0.22, Z_SILL1 + 0.05, Z_CARGO1 - 0.05, "plate"))
        for t, z in (("2", 2.55), ("3", 1.95), ("5", 1.35), ("7", -0.3)):
            o.append(label(t, 0.3, "ink", s * 7.78, CARGO_Y + 0.23, z))
    return [join(o, f"number_strips_{'py' if side > 0 else 'ny'}")]


def build_gate_channels(side):
    o = []
    for s in (1, -1):
        x0, x1 = sorted((s * 8.3, s * 10.85))
        o.append(box("channel", x0, x1, CARGO_Y - 0.5, CARGO_Y + 0.02, Z_SILL1, Z_LIP1, "dark"))
        o.append(box("channel_guide", (x0 + x1) / 2 - 0.15, (x0 + x1) / 2 + 0.15, CARGO_Y - 0.1, CARGO_Y + 0.1, Z_SILL1, Z_LIP1, "metal"))
    return [join(o, f"gate_channels_{'py' if side > 0 else 'ny'}")]


def build_side_rails(side):
    o = []
    for s in (1, -1):
        for z in (3.25, -0.45):
            o.append(tube("rail", (s * 8.3, CARGO_Y + 0.35, z), (s * 17.6, CARGO_Y + 0.35, z), 0.12, "dark", 8))
            for x in (8.6, 12.5, 17.3):
                o.append(box("rail_post", s * x - 0.08, s * x + 0.08, CARGO_Y, CARGO_Y + 0.4, z - 0.12, z + 0.12, "dark"))
    return [join(o, f"side_rails_{'py' if side > 0 else 'ny'}")]


def build_sill():
    o = A + SILL_OUT
    b = B + SILL_OUT
    c = C + 0.8
    rings = [octr(o - 0.25, b - 0.25, c - 0.1, Z_SILL0), octr(o, b, c, Z_SILL0 + 0.3),
             octr(o, b, c, Z_SILL1 - 0.15), octr(o - 0.2, b - 0.2, c - 0.08, Z_SILL1)]
    sill = loft("sill", rings, "white")
    # Flush removable plates along the visible skirt, flanking the two tan brackets.
    covers = []
    for x0, x1 in ((-12.35, -9.4), (8.1, 12.4)):
        covers.append(box("sill_cover", x0, x1, b, b + 0.009,
                          Z_SILL0 + 0.34, Z_SILL1 - 0.2, "grid"))
    return [join([sill] + covers, "sill")]


def build_sill_brackets(side):
    o = []
    for s in (1, -1):
        x = s * 6.3
        yb = B + SILL_OUT
        o.append(box("bracket", x - 0.68, x + 0.68, yb - 0.4, yb + 0.35, -1.95, -0.15, "tan", bevel=0.05))
        for k in (-0.4, 0, 0.4):
            o.append(box("bracket_rib", x + k - 0.07, x + k + 0.07, yb + 0.34, yb + 0.38, -0.7, -0.25, "ink"))
        o.append(box("bracket_foot", x - 0.9, x + 0.9, yb - 1.2, yb - 0.2, Z_SILL0 - 0.7, Z_SILL0, "dark"))
    return [join(o, f"sill_brackets_{'py' if side > 0 else 'ny'}")]


def build_sill_fittings(side):
    o = []
    for s in (1, -1):
        x = s * 15.0
        o.append(box("fitting", x - 0.25, x + 0.25, B + 0.1, B + 0.45, Z_SILL1, Z_SILL1 + 0.5, "ink"))
        o.append(box("fitting_t", x - 0.35, x + 0.35, B + 0.1, B + 0.5, Z_SILL1 + 0.4, Z_SILL1 + 0.55, "ink"))
    return [join(o, f"sill_fittings_{'py' if side > 0 else 'ny'}")]


def build_belly():
    """Shorter, darker belly (film l1 1733-1757: markings triangulated low on a steep slope), ending at
    BELLY_END above the machinery platform. Z_BELLY (bbox) is unchanged so the asset origin stays put."""
    BELLY_END = -14.35
    rings = []
    for (a_, b_, c_, z) in ((A - 0.6, CARGO_Y, C - 0.4, Z_SILL0 + 0.05), (24.0, 14.3, 7.4, -4.45), (22.0, 10.8, 6.3, BELLY_END + 1.6),
                            (21.0, 9.6, 5.8, BELLY_END + 0.3), (20.0, 8.8, 5.2, BELLY_END)):
        rings.append(octr(a_, b_, c_, z))
    bel = loft("belly", rings, "belly")
    seams = []
    for x in (-13, -6.5, 0, 6.5, 13):
        for sy in (1, -1):
            seams.append(tube("belly_seam", (x, sy * 14.33, -4.45), (x, sy * 10.83, BELLY_END + 1.6), 0.05, "dark", 4))
    return [bel, join(seams, "belly_seams")]


def build_belly_markings(side):
    BELLY_END = -14.35
    z_top, z_bot = -4.45, BELLY_END + 1.6
    tilt = math.degrees(math.atan2(14.3 - 10.8, z_top - z_bot))
    zl = (z_top + z_bot) / 2 - 0.6
    yl = 14.3 - 3.5 * (z_top - zl) / (z_top - z_bot) + 0.04
    o = []
    for txt, x in (("UEG", 14.2), ("02", -15.0)):
        L = sr.geo.label(txt, 1.1, loc=(x, yl, zl), mat=M["bmark"])
        L.rotation_euler = (math.radians(90 + tilt), 0, math.radians(180))
        L.scale = (1.35, 1, 1)
        o.append(L)
    return [join(o, f"belly_markings_{'py' if side > 0 else 'ny'}")]


def build_underside_machinery():
    """Dense machinery platform under the belly (film l1 1739-1757): octagonal frame, radial beams, hub,
    boxes, tanks, pipe runs, front/back beams and a lower deck."""
    import random
    zt = -14.35
    zr = zt - 2.2
    dk, lt, mt = M["u_dark"], M["u_light"], M["dark"]
    o = []
    oct_ = [(23, 6.5), (16.5, 13), (-16.5, 13), (-23, 6.5), (-23, -6.5), (-16.5, -13), (16.5, -13), (23, -6.5)]
    for i in range(8):
        p_, q_ = Vector((*oct_[i], 0)), Vector((*oct_[(i + 1) % 8], 0))
        mid, d = (p_ + q_) / 2, (q_ - p_)
        ang = math.degrees(math.atan2(d.y, d.x))
        o.append(sr.geo.box("u_oct", (d.length + 1.0, 1.4, 1.6), loc=(mid.x, mid.y, zr), rot=(0, 0, ang), mat=lt))
        o.append(sr.geo.box("u_oct_low", (d.length, 0.6, 0.6), loc=(mid.x, mid.y, zr - 1.4), rot=(0, 0, ang), mat=mt))
        p_ = Vector((*oct_[i], 0))
        o.append(sr.geo.box("u_radial", (p_.length, 1.0, 1.2), loc=(p_.x / 2, p_.y / 2, zr + 0.2),
                            rot=(0, 0, math.degrees(math.atan2(p_.y, p_.x))), mat=dk))
    o.append(sr.geo.box("u_hub", (10, 7.5, 3.5), loc=(0, 0, zr - 1.2), bevel=0.25, mat=dk))
    o.append(sr.geo.box("u_hub_low", (6, 4.5, 2.5), loc=(0, 0, zr - 3.6), bevel=0.2, mat=mt))
    o.append(sr.geo.box("u_sidebox", (7.5, 4.5, 3.0), loc=(-13, 8.5, zr - 0.2), bevel=0.25, mat=lt))
    o.append(sr.geo.box("u_sidebox2", (4.5, 3.0, 2.0), loc=(-9.5, 10.5, zr + 1.5), bevel=0.2, mat=dk))
    o.append(sr.geo.box("u_front_beam", (48, 1.8, 1.4), loc=(0, 12.0, zr - 0.9), mat=lt))
    o.append(sr.geo.box("u_back_beam", (48, 1.8, 1.4), loc=(0, -12.0, zr - 0.9), mat=dk))
    for (x, y) in ((8, 6), (-6, 6), (8, -6), (-8, -6), (14, 0), (-14, 0)):
        o.append(sr.geo.cyl("u_tank", 1.2, 5, loc=(x, y, zr - 1.0), rot=(0, 90, 0), verts=18, mat=mt))
    rnd = random.Random(7)
    for i in range(140):
        x, y = rnd.uniform(-21, 21), rnd.uniform(-12, 12)
        sz = (rnd.uniform(0.5, 2.8), rnd.uniform(0.5, 2.8), rnd.uniform(0.3, 1.5) * (3.0 if i % 5 == 0 else 1.0))
        o.append(sr.geo.box("u_blk", sz, loc=(x, y, zr - 0.8 - sz[2] / 2), mat=(dk, lt, mt)[i % 3]))
    for i in range(16):
        y = rnd.uniform(-11, 11)
        z = zr - rnd.uniform(0.3, 2.2)
        x0 = rnd.uniform(-20, 0)
        o.append(sr.geo.tube("u_pipe", (x0, y, z), (x0 + rnd.uniform(8, 20), y, z), rnd.uniform(0.15, 0.35), 8, mat=mt))
    o.append(sr.geo.box("u_low_deck", (30, 16, 1.0), loc=(0, 0, zr - 5.5), mat=dk))
    for (x, y) in ((12, 7), (-12, 7), (12, -7), (-12, -7), (0, 7), (0, -7)):
        o.append(sr.geo.box("u_low_post", (1.0, 1.0, 4.5), loc=(x, y, zr - 3.4), mat=mt))
    for i in range(40):
        x, y = rnd.uniform(-14, 14), rnd.uniform(-7.5, 7.5)
        sz = (rnd.uniform(0.6, 3.0), rnd.uniform(0.6, 3.0), rnd.uniform(0.4, 1.8))
        o.append(sr.geo.box("u_low_blk", sz, loc=(x, y, zr - 6.0 - sz[2] / 2), mat=(dk, lt, mt)[i % 3]))
    for (x, y) in ((14, 8), (-14, 8), (14, -8), (-14, -8)):
        o.append(sr.geo.tube("u_hanger", (x, y, zt + 0.5), (x, y, zr), 0.5, 8, mat=mt))
    o.sort(key=lambda ob: 0 if ob.name.startswith("u_hub") else 1)   # unrotated first: sane bounding box
    return [join(o, "underside_machinery")]


def build_hull_end_faces():
    o = []
    for sx in (1, -1):
        x = sx * A
        o.append(box("end_hatch", x - 0.15, x + 0.15, -4.5, 4.5, Z_LIP1, Z_BAND1 - 0.3, "grey"))
        o.append(box("end_guide", x - 0.4, x + 0.4, -1.2, 1.2, Z_SILL0, Z_BAND1, "dark"))
        xb = sx * (A - 0.6)
        o.append(box("end_cargo_panel", xb - 0.12, xb + 0.12, -8.0, 8.0, Z_SILL1 + 0.3, Z_CARGO1 - 0.3, "plate"))
    return [join(o, "hull_end_faces")]


def build_necks():
    o = []
    for sx in (1, -1):
        for sy in (1, -1):
            x0, x1 = sorted((sx * 17.5, sx * (POD_X0 + 0.5)))
            y0, y1 = sorted((sy * (POD_Y0 + 0.6), sy * 12.0))
            o.append(box("neck", x0, x1, y0, y1, -5.0, 8.0, "grey"))
    return [join(o, "necks")]


# ============================================================================= pods
def build_pod(sx, tag):
    """One pod at X side sx on the +Y side (C/D are made by rotating A/B 180 deg about Z)."""
    o = []
    X = lambda x: sx * x  # noqa: E731
    x0, x1 = POD_X0, POD_X1
    prof = [(x0, POD_Z0), (x1, POD_Z0), (x1, POD_Z1 - 1.3), (x1 - 1.3, POD_Z1), (x0, POD_Z1)]
    r0 = [(X(x), POD_Y0, z) for x, z in prof]
    r1 = [(X(x), POD_Y1, z) for x, z in prof]
    body = loft(f"pod_body_{tag}", [r0, r1], "pod")
    # big C-shaped recess on the outer face (inner part of the face), slot below "02"
    rc = box("cut_recess", X(x0 - 1.0), X(33.0), POD_Y1 - 3.0, POD_Y1 + 1.0, -3.9, 7.0, "dark", bevel=0.7)
    cut(body, rc)
    sl = box("cut_slot", X(36.9 - 0.75), X(36.9 + 0.75), POD_Y1 - 0.7, POD_Y1 + 1.0, -3.6, 1.4, "dark", bevel=0.7)
    cut(body, sl)
    ec = box("cut_end", X(x1 - 1.2), X(x1 + 1.0), 8.2, 15.2, -5.4, 5.6, "dark", bevel=0.6)
    cut(body, ec)
    bevel = body.modifiers.new("Rolled pod casting edges", 'BEVEL')
    bevel.width, bevel.segments = .17, 3
    bevel.harden_normals = True
    bevel.affect = 'EDGES'
    # Apply before sr.geo.join so the bevel belongs only to this casting.
    evaluated = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    rolled = bpy.data.meshes.new_from_object(evaluated)
    body.modifiers.clear()
    original, body.data = body.data, rolled
    bpy.data.meshes.remove(original)
    o.append(body)
    # recess machinery: hinge post, two arms, braces, latch block with pistons
    ym = POD_Y1 - 1.6
    # f1700/f1730: black clamp blocks along the recess's outer edge (no cross-bracing on SEV-02)
    for z in (5.4, -2.6):
        o.append(box("pod_clamp", X(30.2), X(32.9), ym - 0.5, ym + 0.6, z - 0.5, z + 0.5, "ink", bevel=0.08))
    o.append(box("pod_latch", X(30.6), X(32.4), ym - 0.2, ym + 0.9, 2.4, 5.6, "ink", bevel=0.08))
    for dx in (0.4, 1.2):
        o.append(cyl("pod_piston", 0.18, -1.0, 2.5, X(30.6 + dx), ym + 0.5, "metal", 12))
    o.append(box("pod_recess_back", X(x0 + 0.1), X(32.9), POD_Y1 - 2.95, POD_Y1 - 2.8, -3.7, 6.8, "grey"))
    o.append(cyl("pod_slot_can", 0.55, -3.2, 0.3, X(36.9), POD_Y1 - 0.35, "metal", 16))
    # end-face recess content: light inner panel (thruster housing per design sheet)
    o.append(box("pod_end_inner", X(x1 - 1.15), X(x1 - 1.0), 8.4, 15.0, -5.2, 5.4, "plate"))
    # film (l1 1733): the pod ends at a dark base band (no base box / hood hanging below); booster bay floor
    y = POD_Y1
    o.append(box(f"pod_base_{tag}", X(22.6), X(43.2), POD_Y0, POD_Y1, POD_Z0 - 0.3, POD_Z0, "mech"))
    o.append(box("pod_chamfer", X(40.7), X(43.25), y + 0.01, y + 0.09, POD_Z0 + 2.2, POD_Z1 - 1.3, "chamfer"))
    o.append(box("pod_band", X(23.2), X(40.6), y - 0.05, y + 0.25, -6.55, -4.15, "pod_base"))
    o.append(box("pod_rim", X(23.1), X(40.7), y - 0.1, y + 0.35, -6.67, -6.33, "pod_rim"))
    for k, xm in enumerate((25.5, 28.0, 38.5)):
        o.append(box("pod_mark", X(xm - 0.45), X(xm + 0.45), y + 0.26, y + 0.28, -5.01 - 0.3 * k, -4.89 - 0.3 * k,
                     "mark_red" if k != 1 else "yellow"))
    px = X(36.8)
    po = [(px + a_, y + 0.06, -1.15 + b_) for a_, b_ in pill_pts(2.3, 6.6, 1.15)]
    pi_ = [(px + a_, y + 0.06, -1.15 + b_) for a_, b_ in pill_pts(1.7, 6.0, 0.85)]
    pb = [(px + a_, y - 0.5, -1.15 + b_) for a_, b_ in pill_pts(1.7, 6.0, 0.85)]
    nn = len(po)
    pf = []
    for k in range(nn):
        k2 = (k + 1) % nn
        pf += [(k, k2, nn + k2, nn + k), (nn + k, nn + k2, 2 * nn + k2, 2 * nn + k)]
    o.append(mk("pod_port_frame", po + pi_ + pb, pf, "pod_rim", recalc=False))
    o.append(cyl("pod_port_can", 0.62, -3.85, -1.25, px, y - 0.55, "port_can", 24))
    o.append(box("pod_port_back", px - 0.9, px + 0.9, y - 1.0, y - 0.9, -4.15, 1.85, "mech"))
    for k, (xm, r_) in enumerate(((31.6, 0.38), (30.6, 0.3), (29.3, 0.45))):
        zc = 0.65 + 0.4 * k
        o.append(cyl("pod_piston", r_, zc - 3.25, zc + 3.25, X(xm), y - 1.3, "chrome", 16))
        o.append(cyl("pod_piston_rod", r_ * 0.45, zc - 5.3, zc - 2.3, X(xm), y - 1.3, "chrome", 12))
    for z in (4.85, 0.55, -3.55):
        o.append(box("pod_actuator", X(29.1), X(32.3), y - 1.9, y - 0.5, z - 0.5, z + 0.5, "mech", bevel=0.1))
    o.append(box("pod_rec_shade", X(25.95), X(32.45), y - 2.95, y - 2.75, -4.3, 6.2, "mech"))
    o.append(box("pod_rec_fill", X(22.6), X(26.2), y - 0.8, y - .55, -4.35, 6.25, "rec_fill"))
    # small top hatches
    o.append(box("pod_top_hatch", X(35.0), X(36.6), 7.0, 8.4, POD_Z1 - .02, POD_Z1 + .12, "dark"))
    return join(o, f"pod_{tag}")


def turned_pod_part(name, x, y, profile, mat, segments=48):
    """Turn a radial section about the cable axis. Closing the section leaves an actual bore."""
    rings = [[(x + r * math.cos(i * math.tau / segments),
               y + r * math.sin(i * math.tau / segments), z)
              for i in range(segments)] for r, z in profile]
    faces = []
    for j in range(len(rings)):
        k = (j + 1) % len(rings)
        for i in range(segments):
            n = (i + 1) % segments
            faces.append((j*segments+i, j*segments+n, k*segments+n, k*segments+i))
    return mk(name, [p for ring in rings for p in ring], faces, mat, smooth=True)


def build_pod_sleeve(sx, tag):
    x, y, r, height = SLEEVE
    site, top = sx*x, POD_Z1 + height
    barrel = turned_pod_part("barrel", site, y, [
        (1.70, POD_Z1+.16), (2.86, POD_Z1+.16), (2.89, POD_Z1+.76),
        (2.72, POD_Z1+1.03), (2.71, POD_Z1+3.35), (r, POD_Z1+3.80),
        (r, top-.95), (r-.13, top-.82), (r-.13, top-.16), (1.70, top-.16)
    ], "casting")
    ring = turned_pod_part("clamp collar", site, y, [
        (1.72, top-.8), (2.62, top-1.0), (2.67, top-.77), (2.67, top-.22),
        (2.53, top), (1.83, top), (1.72, top-.17)
    ], "guide_lip")
    packing = turned_pod_part("packing", site, y, [
        (1.54, top-1.35), (1.73, top-1.35), (1.73, top-.28), (1.54, top-.4)
    ], "mech")
    return join([barrel, ring, packing], "pod_sleeve_" + tag)


def build_pod_clamp(sx, tag):
    z = POD_Z1
    def cheek(name, section, y, thickness, mat):
        return loft(name, [[(sx*x, yy, z+h) for x,h in section]
                           for yy in (y, y+thickness)], mat)
    # Two forged hooks tilt toward the receiver. Their reentrant inner edges leave the
    # notch and daylight beneath the joint visible in silhouette at f270 and f2244.
    hook = [(27.9,.35),(34.4,.35),(35.35,1.20),(35.65,3.25),(35.35,4.12),
            (34.77,4.40),(34.35,4.22),(34.38,3.44),(34.08,2.91),(33.47,2.79),
            (31.97,3.47),(30.75,4.38),(29.55,5.98),(28.82,6.06),(28.38,5.63),
            (28.85,4.18),(29.77,2.55),(28.60,1.95)]
    o = [cheek("hook", hook, y, .64, "casting") for y in (8.15, 12.75)]
    saddle = cheek("guide saddle", [(24.1,0),(30.8,0),(31.25,1.17),(30.75,2.40),
                                   (29.92,3.23),(28.25,3.56),(25.1,3.36),(23.86,2.1)],
                   8.38, 4.58, "casting")
    cut(saddle, cyl("saddle cable channel",1.82,z-.1,z+3.75,sx*SLEEVE[0],SLEEVE[1],"mech",48))
    o.extend([saddle,
        box("latch sole", sx*32.0, sx*35.8, 7.76, 14.0, z, z+.59, "guide_lip", bevel=.2),
        tube("clamp pin", (sx*34.31,7.99,z+1.62), (sx*34.31,13.56,z+1.62), .65, "mech",24)
    ])
    for y in (7.8,13.51):
        o.append(tube("pin head", (sx*34.31,y,z+1.62), (sx*34.31,y+.21,z+1.62), .45, "guide_lip", 8))
    for x in (32.58,35.2):
        for y in (8.12,13.65):
            o.append(cyl("hold down", .19,z+.54,z+.72,sx*x,y,"mech",6))
    return join(o, "pod_clamp_" + tag)


def build_pod_strut(sx, tag):
    z = POD_Z1
    p = Vector((sx*28.39,13.02,z+5.66))
    q = Vector((sx*34.72,13.42,z+2.25))
    def eye(name, pt, radius, mat):
        return tube(name, pt-Vector((0,.47,0)), pt+Vector((0,.47,0)), radius, mat, 20)
    # Broad bronze side faces turn separately from the exposed rod and trunnions.
    section = [(28.12,5.50),(28.38,5.93),(29.03,5.81),(33.74,3.25),
               (33.48,2.76),(32.85,2.92),(29.02,5.12)]
    o = [loft("forged link", [[(sx*x,y+.038*(x-28.39),z+h) for x,h in section]
                               for y in (12.74,13.29)],"tan"),
         tube("rod",p.lerp(q,.64),q,.28,"worn",16),
         eye("link eye",p,.47,"tan"), eye("clevis",q,.60,"casting"),
         box("link upright",sx*34.43,sx*35.05,13.42,14.12,z+.22,z+2.40,"tan",.095),
         box("link foot",sx*34.06,sx*35.36,13.12,14.34,z+.05,z+.49,"casting",.11)]
    for pt in (p,q):
        o.append(tube("axle",pt+Vector((0,.43,0)),pt+Vector((0,.62,0)),.27,"metal",12))
    return join(o, "pod_strut_" + tag)


def build_pod_fan(sx, tag):
    x, y, z = sx*39.4, 13., POD_Z1
    # Square at the outer corners, round around the rotor. A thick turned throat
    # drops into the recessed impeller; blade tips remain visible from overhead.
    seg = 64
    rings = []
    for r, h, square in [(2.95,0,True),(3,.70,True),(2.89,.86,True),
                         (2.48,.86,False),(2.40,.67,False),(2.40,.12,False)]:
        ring = []
        for i in range(seg):
            a = i*math.tau/seg
            dx, dy = math.cos(a), math.sin(a)
            radius = r / (abs(dx)**12+abs(dy)**12)**(1/12) if square else r
            ring.append((x+radius*dx,y+radius*dy,z+h))
        rings.append(ring)
    o = [loft("fan tray",rings,"casting",caps=(False,False),smooth=True),
         cyl("intake shadow",2.42,z+.04,z+.1,x,y,"mech",40)]
    for i in range(22):
        a = math.tau*i/22
        section = [(.81,0,.32),(2.34,.18,.31),(2.34,.27,.58),(.84,.17,.66)]
        v = [(x+r*math.cos(a+u), y+r*math.sin(a+u), z+h) for r,u,h in section]
        o.append(mk("impeller vane",v,[(0,1,2,3)],"guide_lip",recalc=False))
    hub_profile = [(.04,z+.15),(.89,z+.15),(.91,z+.48),(.74,z+.75),(.4,z+.93),(.04,z+.97)]
    o.append(turned_pod_part("rotor dome",x,y,hub_profile,"guide_lip",32))
    # Two bowed rails, independent so the central rotor is visible from above.
    for side in (-1,1):
        path = [(-2.65,2.38,.72),(-2.65,2.38,1.52),(-2.48,2.48,1.92),
                (-2.14,2.50,2.12),(2.14,2.50,2.12),(2.48,2.48,1.92),
                (2.65,2.38,1.52),(2.65,2.38,.72)]
        pts = [(x+sx*dx,y+side*dy,z+h) for dx,dy,h in path]
        for p,q in zip(pts,pts[1:]):
            o.append(tube("guard rail",p,q,.115,"tan",10))
    return join(o, "pod_fan_" + tag)


def build_pod_face(sx, tag):
    y = POD_Y1
    def rect(x0,x1,y0,y1,z0,z1,mat,bevel=0):
        return box("face fitting",sx*x0,sx*x1,y+y0,y+y1,z0,z1,mat,bevel)
    o = [rect(22.85,25.95,-.57,-.16,-3.98,6.38,"pod_column",.16),
         rect(25.95,26.30,-.57,-.24,-3.64,6.20,"grey",.09)]
    # Raised bosses and shadowed returns break the long vertical edge of the inner column.
    for z in (-2.98,4.99):
        o.append(rect(23.38,25.75,-.2,.10,z,z+.73,"casting",.12))
        o.append(rect(24.75,25.51,.08,.21,z+.24,z+.49,"worn",.06))
    for z in (-3.45,5.85):
        o.append(rect(26.38,32.31,-2.02,-1.42,z,z+.30,"guide_lip",.075))
    o.append(rect(32.14,32.59,-1.89,-1.54,-3.40,5.94,"guide_lip",.09))
    # The small panel and handle lie below the 02 stencil and above the through slot.
    cx,cz = sx*36.87,4.43
    o.append(on_face(frame_rr("hatch gasket",2.03,1.30,.13,.09,.11,"grey"),cx,y,cz))
    o.append(on_face(plate_rr("hatch lid",2.01,1.28,.12,.085,"pod"),cx,y+.01,cz))
    for dx in (-.47,.47):
        o.append(tube("handle foot",(cx+dx,y+.08,cz+.13),(cx+dx,y+.34,cz+.13),.082,"mech",10))
    o.append(tube("handle",(cx-.47,y+.34,cz+.13),(cx+.47,y+.34,cz+.13),.087,"guide_lip",10))
    # Folded outer skin. The film shows a dark return following the outer edge;
    # the field of the panel remains broad and reads as a single casting.
    o.append(rect(41.91,42.34,.11,.27,-5.62,9.27,"pod",.075))
    o.append(rect(41.67,41.88,.10,.14,-5.60,9.3,"guide_lip",.017))
    for x in (27.2,33.65,40.2):
        o.append(rect(x-.19,x+.19,.01,.16,9.76,10.31,"guide_lip",.04))
    return join(o, "pod_face_" + tag)


def build_pod_markings(sx, tag):
    y = POD_Y1 + 0.005
    o = [label("02", 2.18, "ink", sx * 36.8, y, 7.3, sx=1.13, font=FONT)]
    o.append(box("pod_dash", sx * 37.7 - .66, sx * 37.7 + .66, y - .01, y + .035, 9.44, 9.76, "ink"))
    return join(o, f"pod_markings_{tag}")


def build_pods():
    out = []
    for sx, tag, rtag in ((1, "A", "C"), (-1, "B", "D")):
        p = build_pod(sx, tag)
        m = build_pod_markings(sx, tag)
        fittings = [fn(sx, tag) for fn in (build_pod_sleeve, build_pod_clamp, build_pod_strut,
                                            build_pod_fan, build_pod_face)]
        source = [p, m, *fittings]
        out += source
        # -Y twin: copy and rotate 180 about Z
        copies = []
        for ob in source:
            cp = ob.copy()
            cp.data = ob.data.copy()
            cp.name = ob.name[:-1] + rtag
            COLL.objects.link(cp)
            rotz180([cp])
            copies.append(cp)
            out.append(cp)
        # Shots may animate a pod separately. Attach its fittings with their
        # original car-space transforms, including on the rotated twins.
        for group in (source, copies):
            for fitting in group[2:]:
                fitting.parent = group[0]
                fitting.matrix_parent_inverse = group[0].matrix_world.inverted()
    return out


def build_guide_empties():
    out = []
    for tag, sx, sy in (("A", 1, 1), ("B", -1, 1), ("C", -1, -1), ("D", 1, -1)):
        e = bpy.data.objects.new(f"guide_{tag}", None)
        e.empty_display_type = 'SINGLE_ARROW'
        e.empty_display_size = 4.0
        e.location = (sx * SLEEVE[0], sy * SLEEVE[1], POD_Z1 + SLEEVE[3])
        COLL.objects.link(e)
        out.append(e)
    return out


# ============================================================================= boosters
def build_boosters():
    out = []
    for tag, sx, sy in (("A", 1, 1), ("B", -1, 1), ("C", -1, -1), ("D", 1, -1)):
        for k, bx in enumerate(BOOST_X, 1):
            x, y = sx * bx, sy * BOOST_Y
            parts = [cyl("b_tube", BOOST_R, BOOST_BOT, BOOST_TOP, 0, 0, "plate", 32)]
            for z in (BOOST_TOP + 1.5, BOOST_BOT + 0.6):
                parts.append(cyl("b_band", BOOST_R + 0.06, z - 0.2, z + 0.2, 0, 0, "dark", 32))
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=False, segments=32, radius1=1.25, radius2=0.8, depth=BOOST_BOT - BELL_BOT,
                                  matrix=Matrix.Translation((0, 0, (BOOST_BOT + BELL_BOT) / 2)))
            bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.06)
            me = bpy.data.meshes.new("b_bell")
            bm.to_mesh(me)
            bm.free()
            bell = bpy.data.objects.new("b_bell", me)
            COLL.objects.link(bell)
            me.materials.append(M["dark"])
            parts.append(bell)
            parts.append(cyl("b_throat", 0.7, BOOST_BOT - 0.3, BOOST_BOT, 0, 0, "ink", 24))
            b = join(parts, f"booster_{tag}{k}")
            b.location = (x, y, 0)
            e = bpy.data.objects.new(f"nozzle_{tag}{k}", None)
            e.empty_display_type = 'SINGLE_ARROW'
            e.empty_display_size = 2.0
            COLL.objects.link(e)
            e.parent = b
            e.location = (0, 0, BELL_BOT)
            e.rotation_euler = (math.pi, 0, 0)   # local +Z -> world -Z (exhaust direction)
            out += [b, e]
    return out


# ============================================================================= assemble
def long_side(side):
    fns = [build_window_band_plating, build_side_windows, build_side_doors, build_centre_port_panel,
           build_band_end_lamps, build_rescue_stencil, build_band_seams, build_latch_fittings,
           build_upper_band_markings, build_cargo_plates, build_plate_markings, build_number_strips,
           build_gate_channels, build_side_rails, build_sill_brackets, build_sill_fittings, build_belly_markings]
    fns.append(build_hull_end_stencils)
    objs = []
    for fn in fns:
        objs += [o for o in fn(side) if o is not None]
    for o in objs:                                 # film: cargo-band parts sit 0.25 m lower
        if o.name.split("_py")[0].split("_ny")[0] in ("cargo_plates", "plate_markings", "number_strips", "side_rails", "sill_brackets"):
            o.location.z += DZ_CARGO
    if side < 0:
        for o in objs:
            if not o.name.endswith("_ny"):
                o.name = o.name.replace("_py", "") + "_ny"
        rotz180(objs)
    return objs


def anchor_points():
    """3D positions of the LINES.json anchors (assets/car/LINES.json), derived from the build parameters."""
    d1 = SLOPE * (Z_SHOULDER - Z_BAND1)
    sh_a, sh_b, sh_c = A - d1, B - d1, C - 0.3 * d1
    so, sc_ = A + SILL_OUT, C + 0.8
    P = {
        "hull.top_left": (sh_a, sh_b - sh_c, Z_SHOULDER), "hull.top_right": (-sh_a, sh_b - sh_c, Z_SHOULDER),
        "band.top_left": (A + 0.25 - (C + 0.1), B + 0.25, Z_BAND1 + 0.07),
        "band.top_right": (-(A + 0.25 - (C + 0.1)), B + 0.25, Z_BAND1 + 0.07),
        "door_left.port": (DOOR_X, B - 0.12, PORT_Z), "door_right.port": (-DOOR_X, B - 0.12, PORT_Z),
        "band.centre_port": (0.0, B + 0.09, 6.15),
        "window_1.centre": (WIN_X[3], B + 0.02, WIN_Z), "window_4.centre": (WIN_X[0], B + 0.02, WIN_Z),
        "window_5.centre": (-WIN_X[0], B + 0.02, WIN_Z), "window_8.centre": (-WIN_X[3], B + 0.02, WIN_Z),
        "end_window_left.centre": (END_WIN_X, B + 0.02, WIN_Z), "end_window_right.centre": (-END_WIN_X, B + 0.02, WIN_Z),
        "upper.UEG": (14.8, slope_y(9.0), 9.0), "upper.n02": (-15.0, slope_y(9.05), 9.05),
        "plate_sev.centre": (13.6, CARGO_Y + 0.19, 1.55 + DZ_CARGO), "plate_ueg.centre": (-13.6, CARGO_Y + 0.19, 1.55 + DZ_CARGO),
        "gate.emblem": (0.0, CARGO_Y + 0.27, 1.25 + DZ_CARGO),
        "bracket_left": (6.3, B + SILL_OUT + 0.35, -1.05 + DZ_CARGO), "bracket_right": (-6.3, B + SILL_OUT + 0.35, -1.05 + DZ_CARGO),
        "skirt.lip_left": (so - sc_, B + SILL_OUT, Z_SILL1 - 0.15), "skirt.lip_right": (-(so - sc_), B + SILL_OUT, Z_SILL1 - 0.15),
        "band.module_right": (-18.15, 15.0, WIN_Z),
        "pod_A.recess_top_outer": (33.0, POD_Y1, 7.0),
        "pod_A.n02": (36.8, POD_Y1, 7.3), "pod_B.n02": (-36.8, POD_Y1, 7.3),
        "pod_A.slot_top": (36.9, POD_Y1, 1.4), "pod_B.slot_top": (-36.9, POD_Y1, 1.4),
        "pod_A.face_outer_top": (POD_X1, POD_Y1, POD_Z1 - 1.3), "pod_B.face_outer_top": (-POD_X1, POD_Y1, POD_Z1 - 1.3),
        "pod_A.face_outer_bottom": (POD_X1, POD_Y1, POD_Z0),
        "pad.corner_pxpy": (PAD_X, PAD_Y, Z_PAD), "pad.corner_pxny": (PAD_X, -PAD_Y, Z_PAD),
        "pad.corner_nxny": (-PAD_X, -PAD_Y, Z_PAD), "pad.corner_nxpy": (-PAD_X, PAD_Y, Z_PAD),
        "pad.n02": (0.5, -1.5, Z_PAD), "pad.UEG": (1.8, 7.0, Z_PAD),
    }
    P["side_py.UEG"], P["side_py.n02"] = P["upper.UEG"], P["upper.n02"]
    return P


def build_anchors():
    """Empties anchor:car.<name> for every LINES.json anchor (used by anchor checks in shots)."""
    out = []
    for n, p in anchor_points().items():
        e = bpy.data.objects.new(f"anchor:car.{n}", None)
        e.empty_display_type = 'SPHERE'
        e.empty_display_size = 0.3
        e.location = p
        COLL.objects.link(e)
        out.append(e)
    return out


def main():
    mats()
    objs = []
    for fn in (build_hull_core, build_hull_upper, build_hull_shoulders, build_roof_pad, build_roof_pad_markings,
               build_roof_hatches, build_roof_skylight, build_shoulder_vents, build_sill, build_belly,
               build_underside_machinery, build_hull_end_faces, build_necks):
        objs += fn()
    objs += long_side(+1)
    objs += long_side(-1)
    objs += build_pods()
    objs += build_guide_empties()
    objs += build_boosters()
    objs += build_anchors()
    # everything into collection `car`
    for o in list(bpy.data.objects):
        if o.name not in COLL.objects:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            COLL.objects.link(o)
    tris = 0
    dg = bpy.context.evaluated_depsgraph_get()
    for o in COLL.objects:
        if o.type == 'MESH':
            me = o.evaluated_get(dg).data
            me.calc_loop_triangles()
            tris += len(me.loop_triangles)
    print(f"[car] objects={len(COLL.objects)} triangles={tris}")
    # hull bbox (belly bottom .. shoulder top) centred on the origin: shift everything by ZC
    for o in COLL.objects:
        if o.parent is None:
            o.location.z += ZC
    # sr.asset.load copies matrix_world; it must be current in the saved file
    bpy.context.view_layer.update()
    for o in COLL.objects:                       # belt and braces: write matrix_world explicitly
        if o.parent is None:
            o.matrix_world = o.matrix_basis.copy()
    for o in COLL.objects:
        if o.parent is not None:
            o.matrix_world = o.parent.matrix_world @ o.matrix_parent_inverse @ o.matrix_basis
    nk = bpy.data.objects["necks"]
    print("[car] check necks loc", tuple(nk.location), "mw", tuple(nk.matrix_world.translation))
    sr.asset.save(COLL, "car")


main()
