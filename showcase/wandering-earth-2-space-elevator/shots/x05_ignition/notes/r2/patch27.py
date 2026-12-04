p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()


def rep(a, b, n=1):
    global s
    if a not in s:
        print('MISS:', a[:110])
        return
    s = s.replace(a, b, n)


# ------------------------------------------------------------------ cloud cards (picture-first)
rep('''# ---------------------------------------------------------------------------------------------
# smoke / haze volumes

def build_smoke():''',
'''# ---------------------------------------------------------------------------------------------
# soft cloud cards: painted billows that read at this distance, plus a few real volumes

def cloud_card(name, rect_px, depth, rgb, alpha, scale=2.0, seed=0.0, soft=(0.6, 0.55),
               warp=0.6, warm_bottom=None):
    """Semi-transparent noise billow card (emission mixed with transparency)."""
    ob = sr.proj.quad_at(name, CAM, F0, rect_px, depth)
    m = bpy.data.materials.new(name + "_mat")
    m.use_nodes = True
    m.use_backface_culling = False
    try:
        m.surface_render_method = 'BLENDED'
    except Exception:
        pass
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (1100, 0)
    uv = nt.nodes.new("ShaderNodeTexCoord").outputs["UV"]
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); sep.location = (-900, 200)
    nt.links.new(uv, sep.inputs["Vector"])
    # elliptical envelope
    dx = nt.nodes.new("ShaderNodeMath"); dx.operation = 'SUBTRACT'; dx.location = (-720, 260)
    dx.inputs[1].default_value = 0.5
    nt.links.new(sep.outputs["X"], dx.inputs[0])
    dy = nt.nodes.new("ShaderNodeMath"); dy.operation = 'SUBTRACT'; dy.location = (-720, 100)
    dy.inputs[1].default_value = 0.5
    nt.links.new(sep.outputs["Y"], dy.inputs[0])
    sx = nt.nodes.new("ShaderNodeMath"); sx.operation = 'DIVIDE'; sx.location = (-560, 260)
    sx.inputs[1].default_value = soft[0]
    nt.links.new(dx.outputs[0], sx.inputs[0])
    sy = nt.nodes.new("ShaderNodeMath"); sy.operation = 'DIVIDE'; sy.location = (-560, 100)
    sy.inputs[1].default_value = soft[1]
    nt.links.new(dy.outputs[0], sy.inputs[0])
    ex = nt.nodes.new("ShaderNodeMath"); ex.operation = 'MULTIPLY'; ex.location = (-400, 260)
    nt.links.new(sx.outputs[0], ex.inputs[0]); nt.links.new(sx.outputs[0], ex.inputs[1])
    ey = nt.nodes.new("ShaderNodeMath"); ey.operation = 'MULTIPLY'; ey.location = (-400, 100)
    nt.links.new(sy.outputs[0], ey.inputs[0]); nt.links.new(sy.outputs[0], ey.inputs[1])
    d2 = nt.nodes.new("ShaderNodeMath"); d2.operation = 'ADD'; d2.location = (-240, 180)
    nt.links.new(ex.outputs[0], d2.inputs[0]); nt.links.new(ey.outputs[0], d2.inputs[1])
    env = nt.nodes.new("ShaderNodeValToRGB"); env.location = (-60, 200)
    env.color_ramp.interpolation = 'EASE'
    env.color_ramp.elements[0].position = 0.10
    env.color_ramp.elements[0].color = (1, 1, 1, 1)
    env.color_ramp.elements[1].position = 1.0
    env.color_ramp.elements[1].color = (0, 0, 0, 1)
    nt.links.new(d2.outputs[0], env.inputs["Fac"])
    # two noise octaves for billow clumps
    mapn = nt.nodes.new("ShaderNodeMapping"); mapn.location = (-900, -200)
    mapn.inputs["Scale"].default_value = (1.15, 1.0, 1.0)
    nt.links.new(uv, mapn.inputs["Vector"])
    n1 = nt.nodes.new("ShaderNodeTexNoise"); n1.location = (-700, -180)
    n1.noise_dimensions = '4D'
    n1.inputs["Scale"].default_value = scale
    n1.inputs["Detail"].default_value = 5.0
    n1.inputs["Roughness"].default_value = 0.62
    n1.inputs["Distortion"].default_value = warp
    n1.inputs["W"].driver_add("default_value").driver.expression = f"{seed:.3f}+frame*0.004"
    nt.links.new(mapn.outputs["Vector"], n1.inputs["Vector"])
    n2 = nt.nodes.new("ShaderNodeTexNoise"); n2.location = (-700, -460)
    n2.noise_dimensions = '4D'
    n2.inputs["Scale"].default_value = scale * 2.6
    n2.inputs["Detail"].default_value = 4.0
    n2.inputs["W"].driver_add("default_value").driver.expression = f"{seed + 3:.3f}+frame*0.007"
    nt.links.new(mapn.outputs["Vector"], n2.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMath"); mr.operation = 'MULTIPLY_ADD'; mr.location = (-460, -220)
    nt.links.new(n1.outputs["Fac"], mr.inputs[0])
    mr.inputs[1].default_value = 0.68
    nt.links.new(n2.outputs["Fac"], mr.inputs[2])
    nrm = nt.nodes.new("ShaderNodeMath"); nrm.operation = 'MULTIPLY'; nrm.location = (-460, -380)
    nt.links.new(n2.outputs["Fac"], nrm.inputs[0]); nrm.inputs[1].default_value = 0.32
    nadd = nt.nodes.new("ShaderNodeMath"); nadd.operation = 'ADD'; nadd.location = (-300, -300)
    nt.links.new(mr.outputs[0], nadd.inputs[0]); nt.links.new(nrm.outputs[0], nadd.inputs[1])
    nr = nt.nodes.new("ShaderNodeValToRGB"); nr.location = (-120, -300)
    nr.color_ramp.interpolation = 'EASE'
    nr.color_ramp.elements[0].position = 0.34
    nr.color_ramp.elements[0].color = (0, 0, 0, 1)
    nr.color_ramp.elements[1].position = 0.66
    nr.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(nadd.outputs[0], nr.inputs["Fac"])
    a1 = nt.nodes.new("ShaderNodeMath"); a1.operation = 'MULTIPLY'; a1.location = (160, 60)
    nt.links.new(env.outputs["Color"], a1.inputs[0])
    nt.links.new(nr.outputs["Color"], a1.inputs[1])
    a2 = nt.nodes.new("ShaderNodeMath"); a2.operation = 'MULTIPLY'; a2.location = (320, 60)
    nt.links.new(a1.outputs[0], a2.inputs[0]); a2.inputs[1].default_value = alpha
    # colour: optional warm tint toward the bottom of the card
    col = nt.nodes.new("ShaderNodeRGB"); col.location = (320, -120)
    col.outputs[0].default_value = (*rgb, 1)
    if warm_bottom:
        mixc = nt.nodes.new("ShaderNodeMixRGB"); mixc.location = (560, -120)
        mixc.blend_type = 'MIX'
        mixc.inputs["Color1"].default_value = (*rgb, 1)
        mixc.inputs["Color2"].default_value = (*warm_bottom, 1)
        vfac = nt.nodes.new("ShaderNodeMath"); vfac.operation = 'POWER'; vfac.location = (380, -260)
        nt.links.new(sep.outputs["Y"], vfac.inputs[0]); vfac.inputs[1].default_value = 1.5
        nt.links.new(vfac.outputs[0], mixc.inputs["Fac"])
        col = mixc
    em = nt.nodes.new("ShaderNodeEmission"); em.location = (760, -120)
    nt.links.new(col.outputs[0], em.inputs["Color"])
    em.inputs["Strength"].default_value = 1.0
    mixer = nt.nodes.new("ShaderNodeMixShader"); mixer.location = (900, 0)
    nt.links.new(a2.outputs[0], mixer.inputs[0])
    nt.links.new(nt.nodes.new("ShaderNodeBsdfTransparent").outputs[0], mixer.inputs[1])
    nt.links.new(em.outputs["Emission"], mixer.inputs[2])
    nt.links.new(mixer.outputs[0], out.inputs["Surface"])
    ob.data.materials.append(m)
    ob.visible_shadow = False
    return ob


def build_cloud_cards():
    cards = []

    def c(name, rect, depth, rgb, alpha, scale=2.0, seed=0.0, soft=(0.6, 0.55), warp=0.6,
          warm=None):
        cards.append(cloud_card(name, rect, depth, rgb, alpha, scale, seed, soft, warp, warm))
    Wp, Hp = W, H
    # upper-right sky clouds (thin, keep the teal patch readable)
    c("cl_sky_r", (0.66 * Wp, -0.05 * Hp, 1.04 * Wp, 0.34 * Hp), 42.0,
      (0.50, 0.54, 0.52), 0.45, 2.6, 1.0, (0.62, 0.62))
    c("cl_sky_r2", (0.78 * Wp, 0.05 * Hp, 1.02 * Wp, 0.30 * Hp), 44.0,
      (0.62, 0.66, 0.63), 0.35, 3.4, 2.0, (0.40, 0.30))
    # big pale billows mid-right
    c("cl_right_mid", (0.68 * Wp, 0.16 * Hp, 1.03 * Wp, 0.64 * Hp), 26.0,
      (0.60, 0.60, 0.57), 0.72, 2.0, 3.0, (0.62, 0.55), warm=(0.55, 0.47, 0.38))
    c("cl_right_mid2", (0.72 * Wp, 0.30 * Hp, 1.02 * Wp, 0.78 * Hp), 20.0,
      (0.68, 0.66, 0.61), 0.60, 2.6, 4.0, (0.55, 0.50), warm=(0.62, 0.52, 0.40))
    # lower-right grey-brown bank
    c("cl_right_low", (0.72 * Wp, 0.52 * Hp, 1.02 * Wp, 1.04 * Hp), 14.0,
      (0.42, 0.37, 0.31), 0.78, 2.3, 5.0, (0.6, 0.5), warm=(0.50, 0.38, 0.27))
    c("cl_right_low2", (0.64 * Wp, 0.66 * Hp, 0.94 * Wp, 1.06 * Hp), 11.0,
      (0.36, 0.31, 0.26), 0.72, 2.8, 6.0, (0.6, 0.5))
    # left mid / lower dark smoke
    c("cl_left_mid", (-0.04 * Wp, 0.24 * Hp, 0.34 * Wp, 0.78 * Hp), 12.0,
      (0.26, 0.22, 0.18), 0.62, 2.0, 7.0, (0.6, 0.55), warm=(0.30, 0.22, 0.14))
    c("cl_left_low", (-0.02 * Wp, 0.62 * Hp, 0.42 * Wp, 1.04 * Hp), 8.0,
      (0.24, 0.20, 0.16), 0.76, 2.4, 8.0, (0.6, 0.5), warm=(0.28, 0.20, 0.12))
    # warm haze over the fire base
    c("cl_fire_base", (0.22 * Wp, 0.62 * Hp, 0.72 * Wp, 1.04 * Hp), 9.5,
      (0.75, 0.40, 0.18), 0.35, 2.2, 9.0, (0.6, 0.5), warm=(0.55, 0.26, 0.10))
    # a soft warm veil across the centre-right (fire-lit smoke)
    c("cl_fire_side", (0.55 * Wp, 0.30 * Hp, 0.90 * Wp, 0.85 * Hp), 15.0,
      (0.66, 0.50, 0.36), 0.35, 2.5, 10.0, (0.55, 0.5))
    return cards


# ---------------------------------------------------------------------------------------------
# smoke / haze volumes

def build_smoke():''')

# main: build cloud cards after the backdrop
rep('''    build_backdrop(CAM)
    build_smoke()''',
'''    build_backdrop(CAM)
    build_cloud_cards()
    build_smoke()''')

# reduce the volume set to a few puffs that give depth
rep('''    # pale billowing clouds on the right, in front of the teal sky
    vol("smoke_pale_r1", (0.90, 0.31), 24.0, (8, 5.5, 5), 0.20, (0.72, 0.73, 0.71),
        ns=1.15, ms=0.10, seed=11, drift=(0.9, 0.0, 0.25))
    vol("smoke_pale_r3", (0.97, 0.44), 17.0, (6, 5, 4.5), 0.22, (0.66, 0.66, 0.63),
        ns=1.30, ms=0.06, seed=13, drift=(0.8, 0.0, 0.4))
    vol("smoke_pale_r4", (0.82, 0.45), 20.0, (7, 5, 4.5), 0.16, (0.74, 0.72, 0.68),
        ns=1.35, ms=0.08, seed=14, drift=(0.6, 0.1, 0.3))
    # lower-right grey-brown bank
    vol("smoke_right_low1", (0.92, 0.74), 12.0, (8, 6, 5.5), 0.24, (0.50, 0.46, 0.40),
        ns=1.40, ms=0.05, seed=21, drift=(0.9, 0.0, 0.35))
    vol("smoke_right_low2", (0.78, 0.82), 9.0, (7, 5, 5), 0.26, (0.44, 0.39, 0.34),
        ns=1.50, ms=0.0, seed=22, drift=(1.0, 0.0, 0.30))
    vol("smoke_right_mid", (0.76, 0.58), 16.0, (7, 5, 5), 0.15, (0.68, 0.63, 0.56),
        ns=1.35, ms=0.08, seed=23, drift=(0.7, 0.0, 0.3))
    # warm haze mass behind the fire
    vol("smoke_back_glow", (0.47, 0.46), 24.0, (14, 10, 10), 0.028, (1.0, 0.60, 0.36),
        ns=1.15, ms=0.08, seed=24, drift=(0.4, 0.0, 0.2))
    # left smoke: mid and low, cool grey-brown (the reference keeps the left shadow desaturated)
    vol("smoke_left_mid", (0.12, 0.52), 12.0, (7, 5, 6), 0.16, (0.36, 0.35, 0.33),
        ns=1.30, ms=0.02, seed=31, drift=(1.0, 0.0, 0.2))
    vol("smoke_left_low", (0.06, 0.84), 10.0, (6.5, 4.5, 4.5), 0.18, (0.26, 0.24, 0.22),
        ns=1.35, ms=0.0, seed=32, drift=(1.1, 0.0, 0.25))
    vol("smoke_bottom_l", (0.20, 1.02), 8.0, (6.5, 4, 3.5), 0.16, (0.25, 0.23, 0.21),
        ns=1.40, ms=0.0, seed=33, drift=(1.0, 0.0, 0.2))
    # foreground warm veils over the fire base
    vol("smoke_fg_fire", (0.46, 1.00), 9.5, (7, 4.5, 3.5), 0.025, (1.0, 0.55, 0.28),
        ns=1.25, ms=0.0, seed=34, drift=(0.5, 0.0, 0.3))
    vol("smoke_fg_low", (0.66, 1.12), 8.0, (6, 4, 3.5), 0.07, (0.52, 0.44, 0.36),
        ns=1.35, ms=0.0, seed=35, drift=(0.7, 0.0, 0.25))''',
'''    # a few real puffs give depth in front of the cards
    vol("smoke_right_puff", (0.92, 0.52), 17.0, (5.5, 4, 3.5), 0.16, (0.62, 0.60, 0.56),
        ns=1.35, ms=0.05, seed=11, drift=(0.9, 0.0, 0.25))
    vol("smoke_right_lowpuff", (0.86, 0.80), 11.0, (5, 3.5, 3), 0.20, (0.42, 0.37, 0.31),
        ns=1.45, ms=0.0, seed=22, drift=(1.0, 0.0, 0.30))
    vol("smoke_left_puff", (0.10, 0.66), 11.0, (5, 3.5, 4), 0.16, (0.28, 0.25, 0.22),
        ns=1.40, ms=0.0, seed=31, drift=(1.0, 0.0, 0.2))
    vol("smoke_fire_puff", (0.52, 0.82), 10.0, (4.5, 3.2, 2.6), 0.05, (1.0, 0.52, 0.24),
        ns=1.3, ms=0.0, seed=34, drift=(0.5, 0.0, 0.3))''')

open(p, 'w', encoding='utf-8').write(s)
print('done')
