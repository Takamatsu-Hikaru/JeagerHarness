"""Procedural Principled materials for EEVEE Next. No UVs needed (object-space coordinates).
Materials are cached by NAME: calling a function again with the same name returns the existing
datablock unchanged (even if other parameters differ) - use a new name for a new variant."""
import os

import bpy

from .util import die

_GROUP = "SR_Panels"


# ----------------------------------------------------------------------------- node helpers
def _new(nt, kind, loc=(0, 0), **inputs):
    n = nt.nodes.new(kind)
    n.location = loc
    for k, v in inputs.items():
        _set(n, k, v)
    return n


def _set(node, key, val):
    sock = node.inputs[key] if isinstance(key, int) else node.inputs.get(key.replace("_", " "))
    if sock is None:
        sock = node.inputs.get(key)
    if sock is None:
        die(f"internal: node {node.bl_idname} has no input {key!r}")
    if hasattr(val, "is_output"):              # a socket -> link
        node.id_data.links.new(val, sock)
    else:
        if sock.type == 'RGBA' and len(val) == 3:
            val = (*val, 1.0)
        sock.default_value = val


def _math(nt, op, a, b=None, loc=(0, 0), clamp=False):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    n.location = loc
    n.use_clamp = clamp
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if hasattr(v, "is_output"):
            nt.links.new(v, n.inputs[i])
        else:
            n.inputs[i].default_value = float(v)
    return n.outputs[0]


def _vmath(nt, op, a, b=None, loc=(0, 0)):
    n = nt.nodes.new("ShaderNodeVectorMath")
    n.operation = op
    n.location = loc
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if hasattr(v, "is_output"):
            nt.links.new(v, n.inputs[i])
        else:
            n.inputs[i].default_value = v
    return n.outputs["Value"] if op in ("DOT_PRODUCT", "LENGTH", "DISTANCE") else n.outputs["Vector"]


def _mixc(nt, fac, a, b, blend='MIX', loc=(0, 0)):
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type = 'RGBA'
    n.blend_type = blend
    n.location = loc
    n.clamp_result = False
    for sock, v in ((n.inputs[0], fac), (n.inputs[6], a), (n.inputs[7], b)):
        if hasattr(v, "is_output"):
            nt.links.new(v, sock)
        else:
            sock.default_value = (*v, 1.0) if isinstance(v, (tuple, list)) and len(v) == 3 else v
    return n.outputs[2]


def _ramp(nt, inp, p0, p1, loc=(0, 0)):
    """Smooth 0..1 remap of inp between p0 and p1 (map range, smoothstep)."""
    n = nt.nodes.new("ShaderNodeMapRange")
    n.interpolation_type = 'SMOOTHSTEP'
    n.location = loc
    nt.links.new(inp, n.inputs["Value"])
    n.inputs["From Min"].default_value = p0
    n.inputs["From Max"].default_value = p1
    return n.outputs["Result"]


def _start(name, kind):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m, None
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m["sr_kind"] = kind
    nt = m.node_tree
    nt.nodes.clear()
    return m, nt


def _output(nt, shader, loc=(900, 0)):
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = loc
    out.target = 'ALL'
    nt.links.new(shader, out.inputs["Surface"])
    return out


# ----------------------------------------------------------------------------- panel group
def _panel_group():
    """Node group: tri-planar rectangular panel lines in object space.
    In: Vector (object coords, m), Normal (object normal), Panel (m), Line (m)
    Out: Mask (1 = panel, 0 = line), Near (1 near a line, soft, for grime)."""
    g = bpy.data.node_groups.get(_GROUP)
    if g is not None:
        return g
    g = bpy.data.node_groups.new(_GROUP, "ShaderNodeTree")
    iface = g.interface
    iface.new_socket("Vector", in_out='INPUT', socket_type='NodeSocketVector')
    iface.new_socket("Normal", in_out='INPUT', socket_type='NodeSocketVector')
    s = iface.new_socket("Panel", in_out='INPUT', socket_type='NodeSocketFloat'); s.default_value = 1.2
    s = iface.new_socket("Line", in_out='INPUT', socket_type='NodeSocketFloat'); s.default_value = 0.012
    iface.new_socket("Mask", in_out='OUTPUT', socket_type='NodeSocketFloat')
    iface.new_socket("Near", in_out='OUTPUT', socket_type='NodeSocketFloat')
    gi = g.nodes.new("NodeGroupInput"); gi.location = (-1200, 0)
    go = g.nodes.new("NodeGroupOutput"); go.location = (900, 0)
    inv = _math(g, 'DIVIDE', 1.0, gi.outputs["Panel"], loc=(-1000, -300))
    scaled = _vmath(g, 'SCALE', gi.outputs["Vector"], None, loc=(-900, 0))
    g.links.new(inv, scaled.node.inputs["Scale"])
    lw = _math(g, 'MULTIPLY', gi.outputs["Line"], inv, loc=(-900, -300))
    lw_near = _math(g, 'MULTIPLY', lw, 6.0, loc=(-800, -300))
    sep = g.nodes.new("ShaderNodeSeparateXYZ"); sep.location = (-800, 0)
    g.links.new(scaled, sep.inputs[0])
    # weights from |normal|^4
    a = _vmath(g, 'ABSOLUTE', gi.outputs["Normal"], loc=(-800, 300))
    a2 = _vmath(g, 'MULTIPLY', a, a, loc=(-650, 300))
    a4 = _vmath(g, 'MULTIPLY', a2, a2, loc=(-500, 300))
    tot = _vmath(g, 'DOT_PRODUCT', a4, (1.0, 1.0, 1.0), loc=(-350, 380))
    rtot = _math(g, 'DIVIDE', 1.0, _math(g, 'MAXIMUM', tot, 1e-6, loc=(-250, 380)), loc=(-150, 380))
    wv = _vmath(g, 'SCALE', a4, None, loc=(-50, 300))
    g.links.new(rtot, wv.node.inputs["Scale"])
    wsep = g.nodes.new("ShaderNodeSeparateXYZ"); wsep.location = (100, 300)
    g.links.new(wv, wsep.inputs[0])
    planes = (("Y", "Z", "X"), ("X", "Z", "Y"), ("X", "Y", "Z"))
    mask_sum = None
    near_sum = None
    for i, (u, v, w) in enumerate(planes):
        y = -200 * i
        comb = g.nodes.new("ShaderNodeCombineXYZ"); comb.location = (-600, y)
        g.links.new(sep.outputs[u], comb.inputs[0])
        g.links.new(sep.outputs[v], comb.inputs[1])
        res = []
        for j, width in enumerate((lw, lw_near)):
            br = g.nodes.new("ShaderNodeTexBrick"); br.location = (-400 + 150 * j, y)
            br.offset = 0.5
            br.offset_frequency = 2
            g.links.new(comb.outputs[0], br.inputs["Vector"])
            br.inputs["Color1"].default_value = (1, 1, 1, 1)
            br.inputs["Color2"].default_value = (1, 1, 1, 1)
            br.inputs["Mortar"].default_value = (0, 0, 0, 1)
            br.inputs["Scale"].default_value = 1.0
            br.inputs["Brick Width"].default_value = 1.6
            br.inputs["Row Height"].default_value = 1.0
            br.inputs["Bias"].default_value = 0.0
            br.inputs["Mortar Smooth"].default_value = 0.15 if j == 0 else 1.0
            g.links.new(width, br.inputs["Mortar Size"])
            res.append(br.outputs["Fac"])     # Fac = 1 on mortar (line)
        mk = _math(g, 'MULTIPLY', _math(g, 'SUBTRACT', 1.0, res[0], loc=(0, y)), wsep.outputs[w], loc=(150, y))
        nr = _math(g, 'MULTIPLY', res[1], wsep.outputs[w], loc=(150, y - 80))
        mask_sum = mk if mask_sum is None else _math(g, 'ADD', mask_sum, mk, loc=(300 + 60 * i, y))
        near_sum = nr if near_sum is None else _math(g, 'ADD', near_sum, nr, loc=(300 + 60 * i, y - 80))
    g.links.new(mask_sum, go.inputs["Mask"])
    g.links.new(near_sum, go.inputs["Near"])
    return g


def _coords(nt):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-1400, 0)
    return tc


def _noise(nt, vec, scale, detail=4.0, rough=0.55, loc=(0, 0), dims='3D'):
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.location = loc
    n.noise_dimensions = dims
    nt.links.new(vec, n.inputs["Vector"])
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    return n


def _weather(nt, tc, panel, wear, loc=(-1100, -1200)):
    """Layered weathering masks (object space, metres; Z = up).
    Returns dict: dirt (0..~1, grime amount), tone (per-panel brightness multiplier ~0.8..1.06),
    warm (0..1 per-panel yellowing), rough (roughness offset), speck (dark specks)."""
    obj = tc.outputs["Object"]
    x, y = loc
    p = max(float(panel), 0.05)
    # per-panel tone: random value per panel-sized cell (cells aligned with the panel grid)
    cell = _vmath(nt, 'FLOOR', _vmath(nt, 'MULTIPLY', obj, (1.0 / (1.6 * p), 1.0 / (1.6 * p), 1.0 / p), loc=(x, y)), loc=(x + 150, y))
    wn = nt.nodes.new("ShaderNodeTexWhiteNoise")
    wn.noise_dimensions = '3D'
    wn.location = (x + 300, y)
    nt.links.new(cell, wn.inputs["Vector"])
    v = wn.outputs["Value"]
    tone = _math(nt, 'ADD', 0.74, _math(nt, 'MULTIPLY', v, 0.32), loc=(x + 450, y))
    warm = _ramp(nt, v, 0.72, 0.97, (x + 450, y - 80))
    # streaks running down (-Z) from each horizontal seam, fading over the panel height
    sv = _vmath(nt, 'MULTIPLY', obj, (7.0, 7.0, 0.22), loc=(x, y - 200))
    sn = _noise(nt, sv, 1.0, 4.0, 0.55, (x + 150, y - 200))
    streak = _ramp(nt, sn.outputs["Fac"], 0.50, 0.72, (x + 300, y - 200))
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (x, y - 350)
    nt.links.new(obj, sep.inputs[0])
    fz = _math(nt, 'FRACT', _math(nt, 'DIVIDE', sep.outputs["Z"], p, loc=(x + 150, y - 350)), loc=(x + 300, y - 350))
    fade = _math(nt, 'POWER', fz, 2.2, loc=(x + 450, y - 350))
    run = _math(nt, 'MULTIPLY', streak, _math(nt, 'ADD', 0.25, _math(nt, 'MULTIPLY', fade, 0.75), loc=(x + 600, y - 300)), loc=(x + 750, y - 250))
    # long rain-like streaks over everything (thin, low contrast)
    lv = _vmath(nt, 'MULTIPLY', obj, (16.0, 16.0, 0.12), loc=(x, y - 500))
    ln = _noise(nt, lv, 1.0, 3.0, 0.5, (x + 150, y - 500))
    longs = _ramp(nt, ln.outputs["Fac"], 0.55, 0.8, (x + 300, y - 500))
    # large blotches
    bn = _noise(nt, obj, 0.3, 6.0, 0.6, (x, y - 650))
    blot = _ramp(nt, bn.outputs["Fac"], 0.45, 0.78, (x + 150, y - 650))
    # cavities (ambient occlusion -> grime in recesses / under overhangs)
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.location = (x, y - 800)
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.8
    cav = _ramp(nt, _math(nt, 'SUBTRACT', 1.0, ao.outputs["AO"], loc=(x + 150, y - 800)), 0.08, 0.6, (x + 300, y - 800))
    # fine specks / scuffs
    fn = _noise(nt, obj, 55.0, 2.0, 0.5, (x, y - 950))
    speck = _ramp(nt, fn.outputs["Fac"], 0.60, 0.70, (x + 150, y - 950))
    dirt = _math(nt, 'ADD', _math(nt, 'MULTIPLY', run, 0.75), _math(nt, 'MULTIPLY', longs, 0.35), loc=(x + 900, y - 300))
    dirt = _math(nt, 'ADD', dirt, _math(nt, 'MULTIPLY', blot, 0.45), loc=(x + 1000, y - 400))
    dirt = _math(nt, 'ADD', dirt, _math(nt, 'MULTIPLY', cav, 0.9), loc=(x + 1100, y - 500))
    dirt = _math(nt, 'MULTIPLY', dirt, float(wear), loc=(x + 1200, y - 500))
    rough = _math(nt, 'ADD', _math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', v, 0.5), 0.16),
                  _math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', fn.outputs["Fac"], 0.5), 0.14), loc=(x + 900, y - 950))
    return dict(dirt=dirt, tone=tone, warm=warm, rough=rough, speck=speck)


def _painted(name, kind, base, wear, panel, line_dark, rough, metallic=0.0, panels=True,
             grime=(0.30, 0.29, 0.27), coat=0.0, bump=0.25):
    """Painted surface with layered weathering: per-panel tone and yellowing, streaks running down from
    seams, long rain streaks, blotches, cavity grime (AO), dark specks, roughness breakup."""
    m, nt = _start(name, kind)
    if nt is None:
        return m
    tc = _coords(nt)
    obj = tc.outputs["Object"]
    bsdf = _new(nt, "ShaderNodeBsdfPrincipled", (500, 0))
    W = _weather(nt, tc, panel if panels else 1.0, 1.0)
    dirt = W["dirt"]
    near = None
    mask = None
    if panels:
        pg = nt.nodes.new("ShaderNodeGroup")
        pg.node_tree = _panel_group()
        pg.location = (-1100, 200)
        nt.links.new(obj, pg.inputs["Vector"])
        nt.links.new(tc.outputs["Normal"], pg.inputs["Normal"])
        pg.inputs["Panel"].default_value = float(panel)
        pg.inputs["Line"].default_value = max(0.004, float(panel) * 0.008)
        mask, near = pg.outputs["Mask"], pg.outputs["Near"]
        dirt = _math(nt, 'ADD', dirt, _math(nt, 'MULTIPLY', near, 0.5, loc=(-750, -200)), loc=(-450, -400))
    # wear scales all grime; the default look is deliberately dirty (film hulls are worn, mid-grey)
    dirt = _math(nt, 'MULTIPLY', dirt, 0.35 + 1.3 * float(wear), loc=(-300, -400), clamp=True)
    # paint: base x per-panel tone, some panels yellowed
    tint = _mixc(nt, _math(nt, 'MULTIPLY', W["warm"], 0.35), tuple(base),
                 tuple((base[0] * 1.0, base[1] * 0.97, base[2] * 0.88)), loc=(-300, 200))
    toned = _mixc(nt, 1.0, tint, (1, 1, 1), blend='MULTIPLY', loc=(-150, 200))
    nt.links.new(W["tone"], toned.node.inputs[7])
    col = _mixc(nt, _math(nt, 'MULTIPLY', dirt, 0.8, loc=(-150, -400)), toned, tuple(grime), loc=(0, 200))
    col = _mixc(nt, _math(nt, 'MULTIPLY', W["speck"], 0.35 * (0.4 + float(wear))), col,
                tuple(c * 0.6 for c in grime), loc=(80, 250))
    if panels:
        line_fac = _math(nt, 'SUBTRACT', 1.0, mask, loc=(-150, 300))
        # line_dark = brightness of panel lines relative to the paint (0.55 -> lines at 55 %)
        col = _mixc(nt, _math(nt, 'MULTIPLY', line_fac, 1.0 - float(line_dark), loc=(0, 380)),
                    col, (0.0, 0.0, 0.0), loc=(150, 300))
    nt.links.new(col, bsdf.inputs["Base Color"])
    r = _math(nt, 'ADD', float(rough), _math(nt, 'MULTIPLY', dirt, 0.25, loc=(0, -500)), loc=(150, -450))
    r = _math(nt, 'ADD', r, W["rough"], loc=(300, -450), clamp=True)
    nt.links.new(r, bsdf.inputs["Roughness"])
    bsdf.inputs["Metallic"].default_value = float(metallic)
    bsdf.inputs["Coat Weight"].default_value = float(coat)
    bsdf.inputs["Coat Roughness"].default_value = 0.2
    if panels and bump > 0:
        bp = _new(nt, "ShaderNodeBump", (300, -150), Strength=float(bump), Distance=0.004)
        nt.links.new(mask, bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    _output(nt, bsdf.outputs[0])
    return m


# ----------------------------------------------------------------------------- public
def hull_white(name="hull_white", wear=0.35, panel=1.2):
    """Painted off-white hull: rectangular panel lines (panel = panel height in m), grime/streaks scaled by wear."""
    return _painted(name, "hull_white", (0.60, 0.615, 0.59), wear, panel, line_dark=0.45, rough=0.45, coat=0.1,
                    grime=(0.26, 0.25, 0.22))


def hull_grey(name="hull_grey", value=0.18, wear=0.4):
    """Dark grey structural paint with panel lines and grime."""
    v = float(value)
    return _painted(name, "hull_grey", (v * 0.97, v, v * 1.03), wear, 1.0, line_dark=0.6, rough=0.5,
                    grime=(v * 0.45, v * 0.43, v * 0.40))


def paint(name, rgb, rough=0.5, wear=0.2):
    """Coloured paint (markings, hazard stripes): no panel lines, light grime."""
    if len(rgb) != 3:
        die(f"paint '{name}': rgb must have 3 numbers")
    g = tuple(c * 0.45 for c in rgb)
    return _painted(name, "paint", tuple(rgb), wear, 1.0, 1.0, rough, panels=False, grime=g)


def _metal(name, kind, base, rough, stretch, bump):
    m, nt = _start(name, kind)
    if nt is None:
        return m
    tc = _coords(nt)
    bsdf = _new(nt, "ShaderNodeBsdfPrincipled", (500, 0))
    bsdf.inputs["Base Color"].default_value = (*base, 1.0)
    bsdf.inputs["Metallic"].default_value = 1.0
    v = _vmath(nt, 'MULTIPLY', tc.outputs["Object"], stretch, loc=(-1100, -300))
    n1 = _noise(nt, v, 6.0, 6.0, 0.6, (-900, -300))
    n2 = _noise(nt, tc.outputs["Object"], 0.8, 4.0, 0.5, (-900, -600))
    var = _math(nt, 'ADD', _math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', n1.outputs["Fac"], 0.5), 0.25),
                _math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', n2.outputs["Fac"], 0.5), 0.3))
    nt.links.new(_math(nt, 'ADD', float(rough), var, clamp=True), bsdf.inputs["Roughness"])
    dark = _ramp(nt, n2.outputs["Fac"], 0.45, 0.8, (-600, -700))
    col = _mixc(nt, _math(nt, 'MULTIPLY', dark, 0.35), tuple(base), tuple(c * 0.5 for c in base), loc=(200, 200))
    W = _weather(nt, tc, 1.0, 1.0, loc=(-1100, -1500))      # grime streaks / cavity dirt on machinery too
    grimed = _mixc(nt, _math(nt, 'MULTIPLY', W["dirt"], 0.45, clamp=True), col, (0.035, 0.032, 0.028), loc=(300, 200))
    nt.links.new(grimed, bsdf.inputs["Base Color"])
    if bump > 0:
        bp = _new(nt, "ShaderNodeBump", (300, -200), Strength=bump, Distance=0.002)
        nt.links.new(n1.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    _output(nt, bsdf.outputs[0])
    return m


def metal_dark(name="metal_dark", rough=0.45):
    """Dark bare metal / machinery."""
    return _metal(name, "metal_dark", (0.06, 0.06, 0.065), rough, (1.0, 1.0, 1.0), 0.08)


def metal_bright(name="metal_bright", rough=0.3):
    """Brushed aluminium / truss (brushing streaks along local Z)."""
    return _metal(name, "metal_bright", (0.78, 0.78, 0.8), rough, (1.0, 1.0, 0.03), 0.03)


def emit(name, rgb, strength):
    """Pure emissive surface (lights, screens, LEDs). Does not react to light."""
    m, nt = _start(name, "emit")
    if nt is None:
        return m
    if len(rgb) != 3:
        die(f"emit '{name}': rgb must have 3 numbers")
    e = _new(nt, "ShaderNodeEmission", (300, 0), Color=tuple(rgb), Strength=float(strength))
    _output(nt, e.outputs[0], (600, 0))
    return m


def glass_dark(name="glass_dark"):
    """Dark window glass: opaque near-black base with a glossy coat (reflects, no see-through)."""
    m, nt = _start(name, "glass_dark")
    if nt is None:
        return m
    b = _new(nt, "ShaderNodeBsdfPrincipled", (300, 0))
    b.inputs["Base Color"].default_value = (0.006, 0.008, 0.011, 1)
    b.inputs["Roughness"].default_value = 0.08
    b.inputs["Specular IOR Level"].default_value = 0.7
    b.inputs["Coat Weight"].default_value = 1.0
    b.inputs["Coat Roughness"].default_value = 0.03
    _output(nt, b.outputs[0], (700, 0))
    return m


def foil_gold(name="foil_gold"):
    """Gold/orange crinkled thermal foil (also usable for gold solar panels)."""
    m, nt = _start(name, "foil_gold")
    if nt is None:
        return m
    tc = _coords(nt)
    b = _new(nt, "ShaderNodeBsdfPrincipled", (500, 0))
    b.inputs["Metallic"].default_value = 1.0
    vo = _new(nt, "ShaderNodeTexVoronoi", (-900, -200), Scale=7.0)
    vo.feature = 'F1'
    nt.links.new(tc.outputs["Object"], vo.inputs["Vector"])
    n = _noise(nt, tc.outputs["Object"], 2.0, 4.0, 0.6, (-900, 200))
    col = _mixc(nt, n.outputs["Fac"], (1.0, 0.50, 0.12), (0.95, 0.72, 0.30), loc=(0, 200))
    nt.links.new(col, b.inputs["Base Color"])
    r = _math(nt, 'ADD', 0.18, _math(nt, 'MULTIPLY', vo.outputs["Distance"], 0.35), clamp=True)
    nt.links.new(r, b.inputs["Roughness"])
    bp = _new(nt, "ShaderNodeBump", (300, -250), Strength=0.6, Distance=0.01)
    nt.links.new(vo.outputs["Distance"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    _output(nt, b.outputs[0])
    return m


def image(name, path, emit=0.0, alpha=False, coords="generated"):
    """Image-textured surface. coords='generated' (default): the image fills the object's local
    XY bounding box (best on a thin box/plane lying in local XY, then rotate the object);
    coords='uv': use the mesh UV map. emit>0 adds emission = image colour * emit (screens).
    alpha=True uses the image alpha for cut-out."""
    m, nt = _start(name, "image")
    if nt is None:
        return m
    p = os.path.abspath(bpy.path.abspath(str(path)))
    if not os.path.isfile(p):
        bpy.data.materials.remove(m)
        die(f"image '{name}': file not found: {p}")
    img = bpy.data.images.load(p, check_existing=True)
    tc = _coords(nt)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.location = (-300, 0)
    tex.image = img
    tex.extension = 'CLIP' if alpha else 'EXTEND'
    if coords == "uv":
        nt.links.new(tc.outputs["UV"], tex.inputs["Vector"])
    elif coords == "generated":
        nt.links.new(tc.outputs["Generated"], tex.inputs["Vector"])
    else:
        die(f"image '{name}': coords must be 'generated' or 'uv'")
    b = _new(nt, "ShaderNodeBsdfPrincipled", (200, 0))
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.5
    if emit and emit > 0:
        nt.links.new(tex.outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = float(emit)
    if alpha:
        nt.links.new(tex.outputs["Alpha"], b.inputs["Alpha"])
        m.surface_render_method = 'DITHERED'
    _output(nt, b.outputs[0], (600, 0))
    return m
