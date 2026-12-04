p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()


def rep(a, b):
    global s
    if a not in s:
        print('MISS:', a[:90])
        return
    s = s.replace(a, b, 1)


# ---------------- backdrop: use UV coords (Generated X was mirrored) ----------------
rep('''    tc = nt.nodes.new("ShaderNodeTexCoord"); tc.location = (-1400, 0)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); sep.location = (-1220, 120)
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])''',
'''    tc = nt.nodes.new("ShaderNodeTexCoord"); tc.location = (-1400, 0)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); sep.location = (-1220, 120)
    nt.links.new(tc.outputs["UV"], sep.inputs["Vector"])''')
rep('''    tx = mnode('MULTIPLY', mnode('SUBTRACT', sep.outputs["X"], 0.52), 3.2, (-1100, -200))
    ty = mnode('MULTIPLY', mnode('SUBTRACT', 0.42, sep.outputs["Y"]), 3.0, (-1100, -340))''',
'''    tx = mnode('MULTIPLY', mnode('SUBTRACT', sep.outputs["X"], 0.50), 3.0, (-1100, -200))
    ty = mnode('MULTIPLY', mnode('SUBTRACT', 0.46, sep.outputs["Y"]), 3.0, (-1100, -340))''')
rep('''    mapn.inputs["Scale"].default_value = (1.1, 1.0, 1.0)
    nt.links.new(tc.outputs["Generated"], mapn.inputs["Vector"])''',
'''    mapn.inputs["Scale"].default_value = (1.1, 1.0, 1.0)
    nt.links.new(tc.outputs["UV"], mapn.inputs["Vector"])''')
rep('    tealcol.outputs[0].default_value = (0.30, 0.44, 0.385, 1)',
    '    tealcol.outputs[0].default_value = (0.20, 0.34, 0.30, 1)')
rep('''    for f, col in ((F0, (0.30, 0.44, 0.385, 1)), (618, (0.34, 0.44, 0.37, 1)),
                   (640, (0.46, 0.43, 0.32, 1)), (F1, (0.52, 0.46, 0.34, 1))):''',
'''    for f, col in ((F0, (0.20, 0.34, 0.30, 1)), (618, (0.24, 0.34, 0.29, 1)),
                   (640, (0.36, 0.32, 0.24, 1)), (F1, (0.42, 0.36, 0.26, 1))):''')
rep('    em.inputs["Strength"].default_value = 1.05', '    em.inputs["Strength"].default_value = 0.80')
rep('    em.inputs["Strength"].default_value = 1.35', '    em.inputs["Strength"].default_value = 1.05')

# ---------------- glow cards: use UV ----------------
rep('''    tc = nt.nodes.new("ShaderNodeTexCoord"); tc.location = (-700, 0)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); sep.location = (-520, 60)
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])''',
'''    tc = nt.nodes.new("ShaderNodeTexCoord"); tc.location = (-700, 0)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); sep.location = (-520, 60)
    nt.links.new(tc.outputs["UV"], sep.inputs["Vector"])''')
rep('    nt.links.new(tc.outputs["Generated"], noi.inputs["Vector"])',
    '    nt.links.new(tc.outputs["UV"], noi.inputs["Vector"])')

# ---------------- fire strengths down ----------------
rep('("far", Mw, FLAME_DIR_FAR, 0.85, FLAME_LEN + 1.0, 18.0),',
    '("far", Mw, FLAME_DIR_FAR, 0.60, FLAME_LEN + 1.0, 4.5),')
rep('("near", Mn, FLAME_DIR_NEAR, 0.72, FLAME_LEN, 15.0),',
    '("near", Mn, FLAME_DIR_NEAR, 0.52, FLAME_LEN, 3.8),')
rep('("far_b", Mw + Vector((0.45, 0.25, 0.20)), FLAME_DIR_FAR, 0.45, FLAME_LEN - 3.0, 8.0),',
    '("far_b", Mw + Vector((0.45, 0.25, 0.20)), FLAME_DIR_FAR, 0.32, FLAME_LEN - 3.0, 2.0),')
rep('''("near_b", Mn + Vector((-0.42, 0.18, -0.10)), FLAME_DIR_NEAR, 0.40,
             FLAME_LEN - 3.5, 7.0)):''',
'''("near_b", Mn + Vector((-0.42, 0.18, -0.10)), FLAME_DIR_NEAR, 0.30,
             FLAME_LEN - 3.5, 1.7)):''')
rep('FLAME_LEN, 1.05, (1.0, 0.56, 0.28), 9.0, 63)', 'FLAME_LEN, 0.70, (1.0, 0.56, 0.28), 2.6, 63)')
rep('11.35, (1.0, 0.50, 0.22), 3.0, seed=2.1, streak=8.0)',
    '11.35, (1.0, 0.50, 0.22), 1.15, seed=2.1, streak=8.0)')
rep('11.15, (1.0, 0.80, 0.60), 5.6, seed=4.4, streak=11.0)',
    '11.15, (1.0, 0.80, 0.60), 2.1, seed=4.4, streak=11.0)')
rep('10.15, (1.0, 0.50, 0.22), 2.7, seed=6.7, streak=8.5)',
    '10.15, (1.0, 0.50, 0.22), 1.0, seed=6.7, streak=8.5)')
rep('9.95, (1.0, 0.80, 0.60), 4.8, seed=8.2, streak=11.0)',
    '9.95, (1.0, 0.80, 0.60), 1.9, seed=8.2, streak=11.0)')
rep('11.6, (1.0, 0.44, 0.16), 1.15, seed=11.3, streak=6.0)',
    '11.6, (1.0, 0.44, 0.16), 0.40, seed=11.3, streak=6.0)')
rep('10.4, (1.0, 0.44, 0.16), 1.0, seed=12.9, streak=6.0)',
    '10.4, (1.0, 0.44, 0.16), 0.35, seed=12.9, streak=6.0)')
rep('_key_strength(merge, [(F0, 0.0), (615, 0.0), (632, 1.1), (645, 2.6), (F1, 4.2)])',
    '_key_strength(merge, [(F0, 0.0), (615, 0.0), (632, 0.7), (645, 1.6), (F1, 2.6)])')
rep('_key_strength(merge_core, [(F0, 0.0), (615, 0.0), (632, 1.6), (645, 3.8), (F1, 6.4)])',
    '_key_strength(merge_core, [(F0, 0.0), (615, 0.0), (632, 1.0), (645, 2.4), (F1, 4.0)])')
rep('13.5, (1.0, 0.42, 0.14), 0.10, y_soft=0.60, seed=1.0)',
    '13.5, (1.0, 0.42, 0.14), 0.05, y_soft=0.60, seed=1.0)')
rep('11.0, (1.0, 0.52, 0.22), 0.16, y_soft=0.9, seed=2.0)',
    '11.0, (1.0, 0.52, 0.22), 0.07, y_soft=0.9, seed=2.0)')
rep('9.8, (1.0, 0.50, 0.20), 0.14, y_soft=0.9, seed=3.0)',
    '9.8, (1.0, 0.50, 0.20), 0.06, y_soft=0.9, seed=3.0)')
rep('11.2, (1.0, 0.78, 0.55), 1.5, y_soft=1.0, seed=4.0)',
    '11.2, (1.0, 0.78, 0.55), 0.45, y_soft=1.0, seed=4.0)')
rep('10.0, (1.0, 0.74, 0.50), 1.1, y_soft=1.0, seed=5.0)',
    '10.0, (1.0, 0.74, 0.50), 0.35, y_soft=1.0, seed=5.0)')

# ---------------- smoke: thinner / less bright ----------------
for a, b in [
        ('(13, 9, 7), 0.30, (0.80, 0.80, 0.77)', '(13, 9, 7), 0.18, (0.72, 0.72, 0.69)'),
        ('(9, 7, 5), 0.24, (0.78, 0.79, 0.76)', '(9, 7, 5), 0.15, (0.70, 0.71, 0.68)'),
        ('(9, 8, 7), 0.34, (0.76, 0.74, 0.70)', '(9, 8, 7), 0.20, (0.68, 0.66, 0.62)'),
        ('(10, 7, 6), 0.22, (0.84, 0.82, 0.78)', '(10, 7, 6), 0.13, (0.76, 0.74, 0.70)'),
        ('(10, 7, 7), 0.36, (0.50, 0.44, 0.37)', '(10, 7, 7), 0.22, (0.44, 0.39, 0.33)'),
        ('(8, 6, 6), 0.40, (0.42, 0.36, 0.30)', '(8, 6, 6), 0.24, (0.38, 0.32, 0.27)'),
        ('(7, 6, 6), 0.24, (0.74, 0.68, 0.59)', '(7, 6, 6), 0.15, (0.66, 0.60, 0.52)'),
        ('(20, 15, 15), 0.075, (1.0, 0.60, 0.36)', '(20, 15, 15), 0.05, (1.0, 0.60, 0.36)'),
        ('(7, 5, 6), 0.26, (0.38, 0.33, 0.27)', '(7, 5, 6), 0.16, (0.34, 0.30, 0.25)'),
        ('(8, 6, 6), 0.42, (0.28, 0.24, 0.19)', '(8, 6, 6), 0.26, (0.26, 0.22, 0.18)'),
        ('(8, 5, 5), 0.44, (0.24, 0.20, 0.16)', '(8, 5, 5), 0.28, (0.23, 0.19, 0.15)'),
        ('(11, 8, 6), 0.13, (1.0, 0.55, 0.28)', '(11, 8, 6), 0.08, (1.0, 0.55, 0.28)'),
        ('(9, 6, 5), 0.20, (0.65, 0.42, 0.25)', '(9, 6, 5), 0.12, (0.60, 0.39, 0.24)')]:
    rep(a, b)

# ---------------- left machine: warm grey paint instead of white hull grid ----------------
rep('M["machine"] = sr.mat.hull_white("x05_machine_hull", wear=0.45, panel=0.8)',
    'M["machine"] = sr.mat.paint("x05_machine_hull", (0.40, 0.395, 0.355), rough=0.55, wear=0.5)')
rep('M["machine2"] = sr.mat.paint("x05_machine_panel", (0.40, 0.40, 0.36), rough=0.52, wear=0.35)',
    'M["machine2"] = sr.mat.paint("x05_machine_panel", (0.50, 0.49, 0.44), rough=0.50, wear=0.35)')
rep('M["machine3"] = sr.mat.paint("x05_machine_dark", (0.16, 0.15, 0.13), rough=0.6, wear=0.4)',
    'M["machine3"] = sr.mat.paint("x05_machine_dark", (0.115, 0.105, 0.090), rough=0.6, wear=0.4)')
rep('''    objs.append(beam("left_arm", (-0.04, 0.205, 13.1), (0.232, 0.248, 11.55),
                     0.24, 0.32, M["machine"]))''',
'''    objs.append(beam("left_arm", (-0.04, 0.205, 13.1), (0.232, 0.248, 11.55),
                     0.16, 0.24, M["machine"]))''')
rep('''    objs.append(beam("left_bracket", (0.214, 0.218, 11.9), (0.252, 0.272, 11.35),
                     0.30, 0.38, M["machine3"]))''',
'''    objs.append(beam("left_bracket", (0.214, 0.218, 11.9), (0.252, 0.272, 11.35),
                     0.22, 0.30, M["machine3"]))''')
rep('M["hull_dark"] = sr.mat.paint("x05_hull_shadow", (0.075, 0.062, 0.050), rough=0.78, wear=0.4)',
    'M["hull_dark"] = sr.mat.paint("x05_hull_shadow", (0.045, 0.036, 0.028), rough=0.80, wear=0.4)')

# ---------------- right clamp: real sizes, camera-facing discs ----------------
rep('''    A, B = world((0.894, -0.10, 15.2)), world((0.888, 0.155, 13.9))
    objs.append(_tube_obj("right_vpipe", A, B, 0.24, M["clamp"], 18))
    objs.append(_tube_obj("right_vpipe_hi", A + Vector((-0.05, -0.12, 0)),
                          B + Vector((-0.05, -0.12, 0)), 0.06, M["clamp_lit"], 10))''',
'''    A, B = world((0.894, -0.10, 15.2)), world((0.888, 0.155, 13.9))
    objs.append(_tube_obj("right_vpipe", A, B, 0.115, M["clamp"], 18))
    objs.append(_tube_obj("right_vpipe_hi", A + Vector((-0.04, -0.08, 0)),
                          B + Vector((-0.04, -0.08, 0)), 0.030, M["clamp_lit"], 10))''')
rep('objs.append(curve_tube("right_arm", [world(p) for p in arm_pts], 0.135, M["clamp"], res=5))',
    'objs.append(curve_tube("right_arm", [world(p) for p in arm_pts], 0.075, M["clamp"], res=5))')
rep('''    objs.append(_disc_at("right_bracket", 0.46, world((0.900, 0.208, 13.55)),
                         Vector((-0.15, -0.97, 0.2)).normalized(), M["clamp_lit"], 28))
    objs.append(_disc_at("right_pivot", 0.30, world((0.900, 0.205, 13.48)),
                         Vector((-0.15, -0.97, 0.2)).normalized(), M["clamp_lit"], 26))
    objs.append(_disc_at("right_pivot_in", 0.19, world((0.900, 0.203, 13.43)),
                         Vector((-0.15, -0.97, 0.2)).normalized(), M["dark"], 22))''',
'''    P = world((0.900, 0.208, 13.55))
    face = (-P).normalized()
    objs.append(_disc_at("right_bracket", 0.26, P, face, M["clamp_lit"], 28))
    objs.append(_disc_at("right_pivot", 0.155, P + face * 0.02, face, M["clamp"], 26))
    objs.append(_disc_at("right_pivot_in", 0.085, P + face * 0.03, face, M["dark"], 22))''')
rep('''    objs.append(_tube_obj("right_rod", world((0.902, 0.205, 13.5)),
                          world((0.842, 0.330, 12.4)), 0.070, M["clamp"], 10))
    objs.append(_tube_obj("right_rod2", world((0.868, 0.180, 13.8)),
                          world((0.812, 0.400, 11.8)), 0.050, M["clamp"], 10))''',
'''    objs.append(_tube_obj("right_rod", world((0.902, 0.205, 13.5)),
                          world((0.842, 0.330, 12.4)), 0.045, M["clamp"], 10))
    objs.append(_tube_obj("right_rod2", world((0.868, 0.180, 13.8)),
                          world((0.812, 0.400, 11.8)), 0.035, M["clamp"], 10))''')
rep('objs.append(_tube_obj("right_low_pipe", p0, p1, 0.36, M["pipe"], 22))',
    'objs.append(_tube_obj("right_low_pipe", p0, p1, 0.27, M["pipe"], 22))')
rep('''    objs.append(_tube_obj("right_low_pipe_hi", p0 + Vector((-0.16, -0.30, 0.10)),
                          p1 + Vector((-0.16, -0.30, 0.10)), 0.09, M["clamp_lit"], 12))''',
'''    objs.append(_tube_obj("right_low_pipe_hi", p0 + Vector((-0.12, -0.22, 0.08)),
                          p1 + Vector((-0.12, -0.22, 0.08)), 0.06, M["clamp_lit"], 12))''')
rep('objs.append(_disc_at(f"right_low_clamp_{i}", 0.40, c,',
    'objs.append(_disc_at(f"right_low_clamp_{i}", 0.31, c,')

# ---------------- bells: fewer, chunkier petals slightly behind the throat ----------------
rep('    n = 11\n', '    n = 9\n')
rep('        a = 2 * math.pi * i / n + 0.13\n', '        a = 2 * math.pi * i / n + 0.30\n')
rep('        pos = M0 + radial * (R * 1.06) + axis * 0.02\n', '        pos = M0 + radial * (R * 1.04) - axis * 0.015\n')
rep('        bmesh.ops.scale(bm, vec=(R * 0.34, R * 0.17, R * 0.10), verts=bm.verts)',
    '        bmesh.ops.scale(bm, vec=(R * 0.30, R * 0.20, R * 0.12), verts=bm.verts)')
rep('        me.materials.append(M["rim2"])\n        ob = bpy.data.objects.new(f"noz_petal_{nm}_{i}", me)',
    '        me.materials.append(M["rim"])\n        ob = bpy.data.objects.new(f"noz_petal_{nm}_{i}", me)')
rep('''    objs.append(screen_bar("pod_blade", (0.604, 0.138, 10.90), (0.470, 0.573, 7.40),
                           13.0, 0.14, M["rim2"]))''',
'''    objs.append(screen_bar("pod_blade", (0.604, 0.138, 10.90), (0.470, 0.573, 7.40),
                           11.0, 0.14, M["rim"]))''')

# ---------------- lights ----------------
rep('''L = sr.light.area("sky_fill", world((0.98, 0.02, 22.0)),
                      world((0.85, 0.42, 10.0)), size=22.0, power=7000.0,''',
'''L = sr.light.area("sky_fill", world((0.98, 0.02, 22.0)),
                      world((0.85, 0.42, 10.0)), size=22.0, power=3500.0,''')
rep('    L = sr.light.point("fire_pod_fill", tuple(p), 900.0,',
    '    L = sr.light.point("fire_pod_fill", tuple(p), 1400.0,')
rep('L = sr.light.point("rim_light", world((0.47, 0.30, 10.9)), 900.0,',
    'L = sr.light.point("rim_light", world((0.47, 0.30, 10.9)), 1400.0,')
rep('L = sr.light.point("smoke_side", world((0.68, 0.42, 12.0)), 2200.0,',
    'L = sr.light.point("smoke_side", world((0.68, 0.42, 12.0)), 1500.0,')

open(p, 'w', encoding='utf-8').write(s)
print('done')
