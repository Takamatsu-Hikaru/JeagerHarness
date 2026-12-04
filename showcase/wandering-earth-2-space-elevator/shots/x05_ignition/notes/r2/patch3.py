p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()
orig = s

def rep(a, b):
    global s
    if a not in s:
        print('MISS:', a.splitlines()[0][:90])
        return
    s = s.replace(a, b, 1)

# ---------- bells: rim rings instead of visible cones ----------
rep('''    # outer flared shell: wide at the mouth (local +Z = axis)
    shell = _cone_at(f"noz_shell_{nm}", R * 0.60, R, BELL_LEN, M0, axis, M["bell"], 48)
    objs.append(shell)
    # dark mouth plate recessed inside
    disc = _disc_at(f"noz_mouth_{nm}", R * 0.86, M0 - axis * 0.10, axis, M["bell_mouth"])
    objs.append(disc)
    # incandescent throat
    disc2 = _disc_at(f"noz_glow_{nm}", R * 0.62, M0 - axis * 0.17, axis, glow_mat)
    objs.append(disc2)
    disc3 = _disc_at(f"noz_core_{nm}", R * 0.34, M0 - axis * 0.20, axis, M["hot2"])
    objs.append(disc3)''',
'''    # shallow dish: dark outer casing ring around the mouth, no long visible cone
    outer = _disc_at(f"noz_mouth_{nm}", R * 1.00, M0 - axis * 0.04, axis, M["bell"])
    objs.append(outer)
    ring = _ring_at(f"noz_lip_{nm}", R * 1.02, R * 0.085, M0 - axis * 0.02, axis, M["grey"])
    objs.append(ring)
    disc = _disc_at(f"noz_dark_{nm}", R * 0.86, M0 - axis * 0.07, axis, M["bell_mouth"])
    objs.append(disc)
    # incandescent throat, right at the mouth so its centre sits on the target pixel
    disc2 = _disc_at(f"noz_glow_{nm}", R * 0.58, M0 - axis * 0.03, axis, glow_mat)
    objs.append(disc2)
    disc3 = _disc_at(f"noz_core_{nm}", R * 0.30, M0 - axis * 0.035, axis, M["hot2"])
    objs.append(disc3)''')

# add _ring_at helper after _disc_at
rep('''def _tube_obj(name, p0, p1, radius, mat, verts=10):''',
'''def _ring_at(name, radius, minor, centre, axis, mat, segs=48):
    bm = bmesh.new()
    bmesh.ops.create_torus(bm, major_segments=segs, minor_segments=8,
                           major_radius=radius, minor_radius=minor,
                           abso_major_rad=radius, abso_minor_rad=minor)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    ob.location = centre
    ob.rotation_euler = axis.to_track_quat('Z', 'Y').to_euler()
    bpy.context.collection.objects.link(ob)
    return ob


def _tube_obj(name, p0, p1, radius, mat, verts=10):''')

# petals sit at the mouth plane, no recess
rep('        pos = M0 + radial * (R * 0.96) - axis * 0.02',
    '        pos = M0 + radial * (R * 1.02) - axis * 0.015')

# ---------- flames narrower ----------
rep('("far", Mw, FLAME_DIR_FAR, 0.62, FLAME_LEN + 1.5, 8.5),',
    '("far", Mw, FLAME_DIR_FAR, 0.40, FLAME_LEN + 1.5, 8.5),')
rep('("near", Mn, FLAME_DIR_NEAR, 0.55, FLAME_LEN, 7.5),',
    '("near", Mn, FLAME_DIR_NEAR, 0.36, FLAME_LEN, 7.5),')
rep('("far_b", Mw + Vector((0.55, 0.25, 0.25)), FLAME_DIR_FAR, 0.34, FLAME_LEN - 2.0, 4.0),',
    '("far_b", Mw + Vector((0.55, 0.25, 0.25)), FLAME_DIR_FAR, 0.24, FLAME_LEN - 2.0, 4.0),')
rep('("near_b", Mn + Vector((-0.5, 0.2, -0.1)), FLAME_DIR_NEAR, 0.32, FLAME_LEN - 2.5, 3.5)):',
    '("near_b", Mn + Vector((-0.5, 0.2, -0.1)), FLAME_DIR_NEAR, 0.22, FLAME_LEN - 2.5, 3.5)):')
rep('FLAME_LEN + 1.0, 0.80, (1.0, 0.38, 0.16), 5.5, 63)',
    'FLAME_LEN + 1.0, 0.50, (1.0, 0.38, 0.16), 5.5, 63)')

# ---------- glow cards ----------
rep("""# ---------------------------------------------------------------------------------------------
# flames, fire lights, ambient""",
"""# ---------------------------------------------------------------------------------------------
# soft additive fire halos (local helper: fills the space between the plume strips)

def glow_card(name, corners, depth, rgb, strength, y_soft=0.5, seed=0.0):
    ob = sr.proj.quad_at(name, CAM, F0, corners, depth)
    m = bpy.data.materials.new(name + "_mat")
    m.use_nodes = True
    m.use_backface_culling = False
    try:
        m.surface_render_method = 'BLENDED'
    except Exception:
        pass
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (700, 0)
    em = nt.nodes.new("ShaderNodeEmission"); em.location = (450, 0)
    em.inputs["Color"].default_value = (*rgb, 1.0)
    em.inputs["Strength"].default_value = strength
    tc = nt.nodes.new("ShaderNodeTexCoord"); tc.location = (-700, 0)
    # elliptical radial falloff
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); sep.location = (-520, 60)
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    dx = nt.nodes.new("ShaderNodeMath"); dx.operation = 'SUBTRACT'; dx.location = (-360, 120)
    dx.inputs[1].default_value = 0.5
    nt.links.new(sep.outputs["X"], dx.inputs[0])
    dy = nt.nodes.new("ShaderNodeMath"); dy.operation = 'SUBTRACT'; dy.location = (-360, -40)
    dy.inputs[1].default_value = 0.5
    nt.links.new(sep.outputs["Y"], dy.inputs[0])
    sx = nt.nodes.new("ShaderNodeMath"); sx.operation = 'MULTIPLY'; sx.location = (-200, 120)
    sx.inputs[1].default_value = 1.0
    nt.links.new(dx.outputs[0], sx.inputs[0])
    sy = nt.nodes.new("ShaderNodeMath"); sy.operation = 'MULTIPLY'; sy.location = (-200, -40)
    sy.inputs[1].default_value = y_soft
    nt.links.new(dy.outputs[0], sy.inputs[0])
    e1 = nt.nodes.new("ShaderNodeMath"); e1.operation = 'MULTIPLY'; e1.location = (-40, 120)
    nt.links.new(sx.outputs[0], e1.inputs[0]); nt.links.new(sx.outputs[0], e1.inputs[1])
    e2 = nt.nodes.new("ShaderNodeMath"); e2.operation = 'MULTIPLY'; e2.location = (-40, -40)
    nt.links.new(sy.outputs[0], e2.inputs[0]); nt.links.new(sy.outputs[0], e2.inputs[1])
    dsum = nt.nodes.new("ShaderNodeMath"); dsum.operation = 'ADD'; dsum.location = (120, 40)
    nt.links.new(e1.outputs[0], dsum.inputs[0]); nt.links.new(e2.outputs[0], dsum.inputs[1])
    # soft noise breakup so the halo is not a clean ellipse
    noi = nt.nodes.new("ShaderNodeTexNoise"); noi.location = (120, -260)
    noi.noise_dimensions = '4D'
    noi.inputs["Scale"].default_value = 2.2
    noi.inputs["Detail"].default_value = 4.0
    noi.inputs["Roughness"].default_value = 0.6
    noi.inputs["W"].default_value = float(seed)
    nt.links.new(tc.outputs["Generated"], noi.inputs["Vector"])
    nadd = nt.nodes.new("ShaderNodeMath"); nadd.operation = 'MULTIPLY_ADD'; nadd.location = (300, 200)
    nt.links.new(dsum.outputs[0], nadd.inputs[0])
    nadd.inputs[1].default_value = 1.6
    nadd.inputs[2].default_value = 0.35
    nsub = nt.nodes.new("ShaderNodeMath"); nsub.operation = 'SUBTRACT'; nsub.location = (300, 40)
    nt.links.new(nadd.outputs[0], nsub.inputs[0])
    nt.links.new(noi.outputs["Fac"], nsub.inputs[1])
    ramp = nt.nodes.new("ShaderNodeValToRGB"); ramp.location = (460, 40)
    ramp.color_ramp.interpolation = 'EASE'
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
    ramp.color_ramp.elements[1].position = 1.25
    ramp.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(nsub.outputs[0], ramp.inputs["Fac"])
    mul = nt.nodes.new("ShaderNodeMath"); mul.operation = 'MULTIPLY'; mul.location = (600, 0)
    mul.inputs[1].default_value = 0.85
    nt.links.new(ramp.outputs["Color"], mul.inputs[0])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent"); tr.location = (450, -180)
    mix = nt.nodes.new("ShaderNodeMixShader"); mix.location = (660, -120)
    nt.links.new(mul.outputs[0], mix.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    ob.data.materials.append(m)
    ob.visible_shadow = False
    return ob


def build_fire_halos():
    cards = []
    W = 1280.0; H = 564.0
    # broad warm halo behind the flames (fills the fire with soft orange light)
    cards.append(glow_card("halo_back", [(0.24 * W, 0.02 * H), (0.68 * W, 0.02 * H),
                                         (0.70 * W, 0.95 * H), (0.22 * W, 0.95 * H)],
                           13.0, (1.0, 0.40, 0.13), 0.55, y_soft=0.55, seed=1.0))
    # halos hugging each column
    cards.append(glow_card("halo_far", [(0.40 * W, 0.10 * H), (0.60 * W, 0.10 * H),
                                        (0.62 * W, 0.90 * H), (0.38 * W, 0.90 * H)],
                           11.4, (1.0, 0.52, 0.22), 1.0, y_soft=0.7, seed=2.0))
    cards.append(glow_card("halo_near", [(0.28 * W, 0.25 * H), (0.46 * W, 0.25 * H),
                                         (0.48 * W, 0.98 * H), (0.26 * W, 0.98 * H)],
                           9.8, (1.0, 0.55, 0.25), 0.9, y_soft=0.7, seed=3.0))
    # foreground haze veil
    cards.append(glow_card("halo_front", [(0.20 * W, 0.30 * H), (0.68 * W, 0.30 * H),
                                          (0.72 * W, 1.05 * H), (0.16 * W, 1.05 * H)],
                           5.2, (1.0, 0.62, 0.36), 0.30, y_soft=0.9, seed=4.0))
    return cards


# ---------------------------------------------------------------------------------------------
# flames, fire lights, ambient""")

rep("""    build_smoke()
    build_flames(CAM, M)
    build_lights(CAM)""",
"""    build_smoke()
    build_fire_halos()
    build_flames(CAM, M)
    build_lights(CAM)""")

# ---------- extra warm lights for the left structure ----------
rep("""    # cool sky fill from the upper right""",
"""    # warm light on the left machine / wall so it reads orange-lit like the reference
    L = sr.light.point("fire_left", world((0.28, 0.46, 8.0)), 2400.0,
                       (1.0, 0.55, 0.30), radius=3.0)
    L.data.use_shadow = False
    lights.append(L)
    L = sr.light.point("fire_left_up", world((0.16, 0.22, 9.5)), 900.0,
                       (1.0, 0.62, 0.40), radius=2.5)
    L.data.use_shadow = False
    lights.append(L)
    # cool sky fill from the upper right""")

# sky fill stronger and warmer-pale
rep('L = sr.light.area("sky_fill", world((0.95, 0.05, 22.0)),\n                      world((0.45, 0.35, 12.0)), size=14.0, power=900.0,\n                      rgb=(0.62, 0.74, 0.74))',
    'L = sr.light.area("sky_fill", world((0.95, 0.05, 22.0)),\n                      world((0.75, 0.35, 12.0)), size=16.0, power=2200.0,\n                      rgb=(0.68, 0.72, 0.72))')

# pale right smoke lifts itself
rep('ns=0.95, seed=11)', 'ns=0.95, ms=0.55, seed=11)')
rep('ns=1.05, seed=12)', 'ns=1.05, ms=0.55, seed=12)')
rep('ns=1.2, seed=13)', 'ns=1.2, ms=0.35, seed=13)')

open(p, 'w', encoding='utf-8').write(s)
print('patched3, changed:', s != orig)
