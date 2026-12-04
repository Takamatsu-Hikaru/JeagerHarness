p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()


def rep(a, b, n=1):
    global s
    if a not in s:
        print('MISS:', a[:110])
        return
    s = s.replace(a, b, n)


# ---------- flame colour warmer (more green: orange rather than magenta) ----------
rep('FIRE_RGB = (1.0, 0.42, 0.14)', 'FIRE_RGB = (1.0, 0.52, 0.16)')
rep('("far", Mw, FLAME_DIR_FAR, 0.56, 13.0, 18.0),',
    '("far", Mw, FLAME_DIR_FAR, 0.56, 13.0, 14.0),')
rep('("near", Mn, FLAME_DIR_NEAR, 0.48, 12.0, 16.0),',
    '("near", Mn, FLAME_DIR_NEAR, 0.48, 12.0, 12.0),')
rep('("far_b", Mw + Vector((0.42, 0.25, 0.20)), FLAME_DIR_FAR, 0.34, 10.0, 8.0),',
    '("far_b", Mw + Vector((0.42, 0.25, 0.20)), FLAME_DIR_FAR, 0.34, 10.0, 7.0),')
rep('("near_b", Mn + Vector((-0.38, 0.18, -0.10)), FLAME_DIR_NEAR, 0.30,\n             10.0, 7.0)):',
    '("near_b", Mn + Vector((-0.38, 0.18, -0.10)), FLAME_DIR_NEAR, 0.30,\n             10.0, 6.0)):')
# merge plume: visible only late, keyframe its emission nodes
rep('''    central = sr.fx.plume("flame_merge", tuple(mid), (-0.11, 0.30, -0.95),
                          FLAME_LEN, 0.55, (1.0, 0.42, 0.14), 2.4, 63)
    plumes.append(central)''',
'''    central = sr.fx.plume("flame_merge", tuple(mid), (-0.11, 0.30, -0.95),
                          12.0, 0.80, FIRE_RGB, 12.0, 63)
    for nd in central.data.materials[0].node_tree.nodes:
        if nd.type == 'EMISSION':
            for f, fac in ((F0, 0.0), (615, 0.0), (632, 0.35), (645, 0.75), (F1, 1.0)):
                nd.inputs["Strength"].default_value = 12.0 * fac
                nd.inputs["Strength"].keyframe_insert("default_value", frame=f)
    plumes.append(central)''')
rep('''        if ob.name == "flame_merge":
            ramp = [(F0, base), (615, base), (632, 0.75), (645, 1.25), (F1, 1.80)]
            nd = ob.data.materials[0].node_tree.nodes.get("strength")
            if nd is not None:
                for f, v in ((F0, 0.0), (615, 0.0), (632, 5.0), (645, 10.0), (F1, 14.0)):
                    nd.inputs[1].default_value = v
                    nd.inputs[1].keyframe_insert("default_value", frame=f)''',
'''        if ob.name == "flame_merge":
            ramp = [(F0, base), (615, base), (632, 0.55), (645, 1.05), (F1, 1.55)]''')

# ---------- add a teal sky card and neutral smoke cards back (only where needed) ----------
rep('''    build_backdrop(CAM)
    build_smoke()''',
'''    build_backdrop(CAM)
    build_cloud_cards()
    build_smoke()''')
rep('''    Wp, Hp = W, H
    # upper-right sky clouds (thin, keep the teal patch readable)''',
'''    Wp, Hp = W, H
    # clear teal sky patch (the grade warms the backdrop; this card keeps it green)
    c("cl_sky_teal", (0.70 * Wp, -0.05 * Hp, 1.02 * Wp, 0.30 * Hp), 40.0,
      (0.16, 0.36, 0.31), 0.62, 3.4, 0.5, (0.46, 0.42), warp=0.5)
    # neutral smoke at the lower left and left mid
    c("cl_left_low2", (-0.02 * Wp, 0.62 * Hp, 0.34 * Wp, 1.04 * Hp), 8.5,
      (0.40, 0.38, 0.34), 0.60, 2.4, 8.5, (0.46, 0.46), warm=(0.40, 0.34, 0.27))
    c("cl_left_mid2", (-0.02 * Wp, 0.30 * Hp, 0.30 * Wp, 0.74 * Hp), 12.5,
      (0.34, 0.32, 0.28), 0.50, 2.2, 7.5, (0.46, 0.46), warm=(0.36, 0.28, 0.20))
    # upper-right sky clouds (thin, keep the teal patch readable)''')
rep('c("cl_sky_r", (0.72 * Wp, -0.04 * Hp, 1.02 * Wp, 0.30 * Hp), 42.0,\n      (0.24, 0.42, 0.37), 0.34, 2.8, 1.0, (0.5, 0.5))',
    'c("cl_sky_r", (0.74 * Wp, 0.02 * Hp, 1.02 * Wp, 0.30 * Hp), 42.0,\n      (0.34, 0.48, 0.43), 0.30, 2.8, 1.0, (0.5, 0.5))')
rep('c("cl_sky_r2", (0.84 * Wp, 0.02 * Hp, 1.01 * Wp, 0.24 * Hp), 44.0,\n      (0.50, 0.58, 0.54), 0.22, 3.6, 2.0, (0.38, 0.30))',
    'c("cl_sky_r2", (0.86 * Wp, 0.00 * Hp, 1.01 * Wp, 0.22 * Hp), 44.0,\n      (0.52, 0.60, 0.56), 0.20, 3.6, 2.0, (0.38, 0.30))')

# ---------- lights down on pod/plate/wall ----------
rep('    L = sr.light.point("fire_pod_fill", tuple(p), 950.0, (1.0, 0.60, 0.38), radius=2.4)',
    '    L = sr.light.point("fire_pod_fill", tuple(p), 650.0, (1.0, 0.60, 0.38), radius=2.4)')
rep('    L = sr.light.point("rim_light", world((0.47, 0.30, 10.9)), 700.0,\n                       (1.0, 0.72, 0.50), radius=1.6)',
    '    L = sr.light.point("rim_light", world((0.47, 0.30, 10.9)), 450.0,\n                       (1.0, 0.72, 0.50), radius=1.6)')
rep('    L = sr.light.point("fire_left", world((0.27, 0.46, 7.5)), 1100.0,\n                       (1.0, 0.68, 0.44), radius=2.6)',
    '    L = sr.light.point("fire_left", world((0.27, 0.46, 7.5)), 850.0,\n                       (1.0, 0.68, 0.44), radius=2.6)')
rep('M["wall"] = sr.mat.paint("x05_wall_orange", (0.185, 0.112, 0.062), rough=0.55, wear=0.35)',
    'M["wall"] = sr.mat.paint("x05_wall_orange", (0.165, 0.100, 0.055), rough=0.55, wear=0.35)')

# remove the upper-right volume puff that veils the sky
rep('''    vol("smoke_right_puff2", (0.84, 0.30), 26.0, (7, 5, 4.5), 0.11, (0.70, 0.70, 0.67),
        ns=1.35, ms=0.06, seed=12, drift=(0.7, 0.1, 0.2))
''', '')

open(p, 'w', encoding='utf-8').write(s)
print('done')
