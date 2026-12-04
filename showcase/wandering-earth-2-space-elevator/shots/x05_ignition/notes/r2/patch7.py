p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()
orig = s

def rep(a, b):
    global s
    if a not in s:
        print('MISS:', a.splitlines()[0][:90])
        return
    s = s.replace(a, b, 1)

# ---------------- flame body sheets (additive translucent columns) ----------------
rep("""def build_fire_halos():""",
"""def flame_sheet(name, corners, depth, rgb, strength, w_top, w_bot, seed=0.0, streak=7.0):
    \"\"\"Additive translucent flame body: soft-edged column, wider at the bottom, vertical streaks.\"\"\"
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
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (900, 0)
    em = nt.nodes.new("ShaderNodeEmission"); em.location = (650, 0)
    em.inputs["Color"].default_value = (*rgb, 1.0)
    uv = nt.nodes.new("ShaderNodeTexCoord").outputs["UV"]
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); sep.location = (-700, 100)
    nt.links.new(uv, sep.inputs["Vector"])
    # horizontal position relative to centre
    du = nt.nodes.new("ShaderNodeMath"); du.operation = 'SUBTRACT'; du.location = (-540, 140)
    du.inputs[1].default_value = 0.5
    nt.links.new(sep.outputs["X"], du.inputs[0])
    ad = nt.nodes.new("ShaderNodeMath"); ad.operation = 'ABSOLUTE'; ad.location = (-380, 140)
    nt.links.new(du.outputs[0], ad.inputs[0])
    # allowed half-width grows down the column: w(v) = w_top + (w_bot-w_top)*v
    wmix = nt.nodes.new("ShaderNodeMath"); wmix.operation = 'MULTIPLY_ADD'; wmix.location = (-540, -60)
    nt.links.new(sep.outputs["Y"], wmix.inputs[0])
    wmix.inputs[1].default_value = (w_bot - w_top)
    wmix.inputs[2].default_value = w_top
    r = nt.nodes.new("ShaderNodeMath"); r.operation = 'DIVIDE'; r.location = (-200, 100)
    nt.links.new(ad.outputs[0], r.inputs[0]); nt.links.new(wmix.outputs[0], r.inputs[1])
    edge = nt.nodes.new("ShaderNodeValToRGB"); edge.location = (-20, 140)
    edge.color_ramp.interpolation = 'EASE'
    edge.color_ramp.elements[0].position = 0.25
    edge.color_ramp.elements[0].color = (1, 1, 1, 1)
    edge.color_ramp.elements[1].position = 1.0
    edge.color_ramp.elements[1].color = (0, 0, 0, 1)
    nt.links.new(r.outputs[0], edge.inputs["Fac"])
    # vertical fade: soft at the very top, stronger body lower, fade at the bottom edge
    vfade = nt.nodes.new("ShaderNodeValToRGB"); vfade.location = (-20, -100)
    vfade.color_ramp.interpolation = 'EASE'
    vfade.color_ramp.elements[0].position = 0.0
    vfade.color_ramp.elements[0].color = (0.35, 0.35, 0.35, 1)
    vfade.color_ramp.elements[1].position = 1.0
    vfade.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(sep.outputs["Y"], vfade.inputs["Fac"])
    # vertical streak noise: stretch the noise along V
    mapn = nt.nodes.new("ShaderNodeMapping"); mapn.location = (-540, -320)
    mapn.inputs["Scale"].default_value = (streak, 1.6, 1.0)
    nt.links.new(uv, mapn.inputs["Vector"])
    noi = nt.nodes.new("ShaderNodeTexNoise"); noi.location = (-360, -320)
    noi.noise_dimensions = '4D'
    noi.inputs["Scale"].default_value = 1.4
    noi.inputs["Detail"].default_value = 4.0
    noi.inputs["Roughness"].default_value = 0.6
    noi.inputs["W"].default_value = float(seed)
    nt.links.new(mapn.outputs["Vector"], noi.inputs["Vector"])
    nramp = nt.nodes.new("ShaderNodeValToRGB"); nramp.location = (-160, -320)
    nramp.color_ramp.interpolation = 'EASE'
    nramp.color_ramp.elements[0].position = 0.32
    nramp.color_ramp.elements[0].color = (0.18, 0.18, 0.18, 1)
    nramp.color_ramp.elements[1].position = 0.72
    nramp.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(noi.outputs["Fac"], nramp.inputs["Fac"])
    m1 = nt.nodes.new("ShaderNodeMath"); m1.operation = 'MULTIPLY'; m1.location = (180, 60)
    nt.links.new(edge.outputs["Color"], m1.inputs[0])
    nt.links.new(vfade.outputs["Color"], m1.inputs[1])
    m2 = nt.nodes.new("ShaderNodeMath"); m2.operation = 'MULTIPLY'; m2.location = (340, 60)
    nt.links.new(m1.outputs[0], m2.inputs[0])
    nt.links.new(nramp.outputs["Color"], m2.inputs[1])
    m3 = nt.nodes.new("ShaderNodeMath"); m3.operation = 'MULTIPLY'; m3.location = (500, 60)
    nt.links.new(m2.outputs[0], m3.inputs[0])
    m3.inputs[1].default_value = strength
    nt.links.new(m3.outputs[0], em.inputs["Strength"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent"); tr.location = (500, -160)
    add = nt.nodes.new("ShaderNodeAddShader"); add.location = (760, -80)
    nt.links.new(tr.outputs["BSDF"], add.inputs[0])
    nt.links.new(em.outputs["Emission"], add.inputs[1])
    nt.links.new(add.outputs["Shader"], out.inputs["Surface"])
    ob.data.materials.append(m)
    ob.visible_shadow = False
    return ob


def build_fire_sheets():
    W = 1280.0; H = 564.0
    sheets = []
    # far column body (orange, translucent), then a hot core
    sheets.append(flame_sheet("flame_body_far",
                              [(0.445 * W, 0.11 * H), (0.560 * W, 0.11 * H),
                               (0.620 * W, 1.04 * H), (0.385 * W, 1.04 * H)],
                              11.7, (1.0, 0.42, 0.15), 1.15, 0.055, 0.118, seed=2.1))
    sheets.append(flame_sheet("flame_core_far",
                              [(0.470 * W, 0.11 * H), (0.545 * W, 0.11 * H),
                               (0.575 * W, 1.04 * H), (0.435 * W, 1.04 * H)],
                              11.3, (1.0, 0.60, 0.38), 1.25, 0.032, 0.072, seed=4.4))
    # near column
    sheets.append(flame_sheet("flame_body_near",
                              [(0.330 * W, 0.27 * H), (0.430 * W, 0.27 * H),
                               (0.475 * W, 1.04 * H), (0.280 * W, 1.04 * H)],
                              10.1, (1.0, 0.42, 0.15), 1.05, 0.045, 0.10, seed=6.7))
    sheets.append(flame_sheet("flame_core_near",
                              [(0.350 * W, 0.27 * H), (0.420 * W, 0.27 * H),
                               (0.445 * W, 1.04 * H), (0.325 * W, 1.04 * H)],
                              9.8, (1.0, 0.60, 0.38), 1.15, 0.028, 0.062, seed=8.2))
    return sheets


def build_fire_halos():""")

rep("""    build_smoke()
    build_fire_halos()
    build_flames(CAM, M)""",
"""    build_smoke()
    build_fire_halos()
    build_fire_sheets()
    build_flames(CAM, M)""")

# ---------------- wall narrower + warm, horizontal bands ----------------
rep('wall_pts = [(0.222, 0.285, 11.7), (0.330, 0.300, 11.2),\n                (0.390, 1.04, 5.6), (0.252, 1.04, 5.4)]',
    'wall_pts = [(0.224, 0.285, 11.7), (0.322, 0.300, 11.2),\n                (0.372, 1.04, 5.6), (0.254, 1.04, 5.4)]')
rep('        objs.append(screen_bar(f"left_wall_joint_{j}", (0.262, yy, 8.9 - 2.0 * yy),\n                               (0.372, yy + 0.012, 8.8 - 2.0 * yy), 3.0, 0.08, M["soot"]))',
    '        objs.append(screen_bar(f"left_wall_joint_{j}", (0.262, yy, 8.9 - 2.0 * yy),\n                               (0.360, yy + 0.012, 8.7 - 2.0 * yy), 5.0, 0.10, M["soot"]))')

# ---------------- sky clear of near smoke ----------------
rep('vol("smoke_pale_right", (0.86, 0.47), 16.0, (8, 6, 5), 0.30, (0.72, 0.70, 0.64),',
    'vol("smoke_pale_right", (0.86, 0.55), 16.0, (8, 6, 4), 0.30, (0.72, 0.70, 0.64),')
rep('vol("smoke_pale_right2", (0.86, 0.34), 21.0, (7, 4, 3.5), 0.20, (0.66, 0.65, 0.60),',
    'vol("smoke_pale_right2", (0.88, 0.44), 21.0, (7, 4, 2.5), 0.20, (0.66, 0.65, 0.60),')

open(p, 'w', encoding='utf-8').write(s)
print('patched7, changed:', s != orig)
