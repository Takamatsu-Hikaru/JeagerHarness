p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()


def rep(a, b):
    global s
    if a not in s:
        print('MISS:', a[:100])
        return
    s = s.replace(a, b, 1)


# --- fire stronger and more saturated ---
rep("11.35, (1.0, 0.50, 0.22), 1.15, seed=2.1, streak=8.0)",
    "11.35, (1.0, 0.42, 0.13), 1.9, seed=2.1, streak=8.0)")
rep("11.15, (1.0, 0.80, 0.60), 2.1, seed=4.4, streak=11.0)",
    "11.15, (1.0, 0.72, 0.46), 2.7, seed=4.4, streak=11.0)")
rep("10.15, (1.0, 0.50, 0.22), 1.0, seed=6.7, streak=8.5)",
    "10.15, (1.0, 0.42, 0.13), 1.7, seed=6.7, streak=8.5)")
rep("9.95, (1.0, 0.80, 0.60), 1.9, seed=8.2, streak=11.0)",
    "9.95, (1.0, 0.72, 0.46), 2.5, seed=8.2, streak=11.0)")
rep("11.6, (1.0, 0.44, 0.16), 0.40, 11.3, 6.0)",
    "11.6, (1.0, 0.38, 0.11), 0.75, 11.3, 6.0)")
rep("10.4, (1.0, 0.44, 0.16), 0.35, 12.9, 6.0)",
    "10.4, (1.0, 0.38, 0.11), 0.65, 12.9, 6.0)")
rep("10.95, (1.0, 0.55, 0.26), 0.0, seed=14.6, streak=9.0)",
    "10.95, (1.0, 0.48, 0.18), 0.0, seed=14.6, streak=9.0)")
rep("10.85, (1.0, 0.84, 0.66), 0.0, seed=16.2, streak=12.0)",
    "10.85, (1.0, 0.76, 0.52), 0.0, seed=16.2, streak=12.0)")
rep("_key_strength(merge, [(F0, 0.0), (615, 0.0), (632, 0.7), (645, 1.6), (F1, 2.6)])",
    "_key_strength(merge, [(F0, 0.0), (615, 0.0), (632, 0.9), (645, 2.0), (F1, 3.2)])")
rep("_key_strength(merge_core, [(F0, 0.0), (615, 0.0), (632, 1.0), (645, 2.4), (F1, 4.0)])",
    "_key_strength(merge_core, [(F0, 0.0), (615, 0.0), (632, 1.3), (645, 3.0), (F1, 4.8)])")
rep('("far", Mw, FLAME_DIR_FAR, 0.60, FLAME_LEN + 1.0, 4.5),',
    '("far", Mw, FLAME_DIR_FAR, 0.60, FLAME_LEN + 1.0, 6.5),')
rep('("near", Mn, FLAME_DIR_NEAR, 0.52, FLAME_LEN, 3.8),',
    '("near", Mn, FLAME_DIR_NEAR, 0.52, FLAME_LEN, 5.5),')
rep('("far_b", Mw + Vector((0.45, 0.25, 0.20)), FLAME_DIR_FAR, 0.32, FLAME_LEN - 3.0, 2.0),',
    '("far_b", Mw + Vector((0.45, 0.25, 0.20)), FLAME_DIR_FAR, 0.32, FLAME_LEN - 3.0, 2.8),')
rep('("near_b", Mn + Vector((-0.42, 0.18, -0.10)), FLAME_DIR_NEAR, 0.30,\n             FLAME_LEN - 3.5, 1.7)):',
    '("near_b", Mn + Vector((-0.42, 0.18, -0.10)), FLAME_DIR_NEAR, 0.30,\n             FLAME_LEN - 3.5, 2.5)):')
rep("FLAME_LEN, 0.70, (1.0, 0.56, 0.28), 2.6, 63)",
    "FLAME_LEN, 0.70, (1.0, 0.50, 0.22), 3.4, 63)")
# mouth halos slightly stronger (white-hot mushrooms)
rep("11.2, (1.0, 0.78, 0.55), 0.45, y_soft=1.0, seed=4.0)",
    "11.2, (1.0, 0.80, 0.58), 0.60, y_soft=1.0, seed=4.0)")
rep("10.0, (1.0, 0.74, 0.50), 0.35, y_soft=1.0, seed=5.0)",
    "10.0, (1.0, 0.76, 0.52), 0.45, y_soft=1.0, seed=5.0)")

# --- smoke: clear the upper-right sky, less wash over the fire, cooler shadows ---
rep('''    vol("smoke_pale_r1", (0.90, 0.24), 20.0, (13, 9, 7), 0.18, (0.72, 0.72, 0.69),
        ns=1.10, ms=0.40, seed=11, drift=(0.9, 0.0, 0.25))
    vol("smoke_pale_r2", (0.74, 0.16), 24.0, (9, 7, 5), 0.15, (0.70, 0.71, 0.68),
        ns=1.25, ms=0.40, seed=12, drift=(0.7, 0.1, 0.2))
    vol("smoke_pale_r3", (0.98, 0.40), 16.0, (9, 8, 7), 0.20, (0.68, 0.66, 0.62),
        ns=1.30, ms=0.30, seed=13, drift=(0.8, 0.0, 0.4))
    vol("smoke_pale_r4", (0.82, 0.42), 22.0, (10, 7, 6), 0.13, (0.76, 0.74, 0.70),
        ns=1.35, ms=0.35, seed=14, drift=(0.6, 0.1, 0.3))''',
'''    vol("smoke_pale_r1", (0.94, 0.35), 20.0, (11, 8, 7), 0.20, (0.66, 0.66, 0.63),
        ns=1.10, ms=0.15, seed=11, drift=(0.9, 0.0, 0.25))
    vol("smoke_pale_r3", (0.99, 0.47), 16.0, (8, 7, 6), 0.22, (0.62, 0.61, 0.58),
        ns=1.30, ms=0.10, seed=13, drift=(0.8, 0.0, 0.4))
    vol("smoke_pale_r4", (0.84, 0.46), 22.0, (9, 7, 6), 0.15, (0.72, 0.70, 0.66),
        ns=1.35, ms=0.12, seed=14, drift=(0.6, 0.1, 0.3))''')
rep('''    vol("smoke_back_glow", (0.47, 0.42), 26.0, (20, 15, 15), 0.05, (1.0, 0.60, 0.36),
        ns=1.15, ms=0.30, seed=24, drift=(0.4, 0.0, 0.2))''',
'''    vol("smoke_back_glow", (0.47, 0.42), 26.0, (20, 15, 15), 0.032, (1.0, 0.60, 0.36),
        ns=1.15, ms=0.15, seed=24, drift=(0.4, 0.0, 0.2))''')
rep('''    vol("smoke_left_mid", (0.12, 0.52), 12.0, (7, 5, 6), 0.16, (0.34, 0.30, 0.25),
        ns=1.30, ms=0.05, seed=31, drift=(1.0, 0.0, 0.2))
    vol("smoke_left_low", (0.06, 0.80), 8.0, (8, 6, 6), 0.26, (0.26, 0.22, 0.18),
        ns=1.35, ms=0.0, seed=32, drift=(1.1, 0.0, 0.25))
    vol("smoke_bottom_l", (0.20, 0.95), 6.0, (8, 5, 5), 0.28, (0.23, 0.19, 0.15),
        ns=1.40, ms=0.0, seed=33, drift=(1.0, 0.0, 0.2))''',
'''    vol("smoke_left_mid", (0.12, 0.52), 12.0, (7, 5, 6), 0.16, (0.36, 0.35, 0.33),
        ns=1.30, ms=0.02, seed=31, drift=(1.0, 0.0, 0.2))
    vol("smoke_left_low", (0.06, 0.80), 8.0, (8, 6, 6), 0.22, (0.30, 0.29, 0.27),
        ns=1.35, ms=0.0, seed=32, drift=(1.1, 0.0, 0.25))
    vol("smoke_bottom_l", (0.20, 0.95), 6.0, (8, 5, 5), 0.24, (0.28, 0.27, 0.25),
        ns=1.40, ms=0.0, seed=33, drift=(1.0, 0.0, 0.2))''')
rep('''    vol("smoke_fg_fire", (0.46, 0.86), 7.5, (11, 8, 6), 0.08, (1.0, 0.55, 0.28),
        ns=1.25, ms=0.25, seed=34, drift=(0.5, 0.0, 0.3))
    vol("smoke_fg_low", (0.62, 1.02), 6.0, (9, 6, 5), 0.12, (0.60, 0.39, 0.24),
        ns=1.35, ms=0.15, seed=35, drift=(0.7, 0.0, 0.25))''',
'''    vol("smoke_fg_fire", (0.46, 0.90), 7.5, (10, 7, 6), 0.035, (1.0, 0.55, 0.28),
        ns=1.25, ms=0.10, seed=34, drift=(0.5, 0.0, 0.3))
    vol("smoke_fg_low", (0.62, 1.04), 6.0, (9, 6, 5), 0.10, (0.55, 0.42, 0.32),
        ns=1.35, ms=0.05, seed=35, drift=(0.7, 0.0, 0.25))''')

# --- left machine / wall: darker paint, less light ---
rep('M["machine"] = sr.mat.paint("x05_machine_hull", (0.40, 0.395, 0.355), rough=0.55, wear=0.5)',
    'M["machine"] = sr.mat.paint("x05_machine_hull", (0.30, 0.295, 0.265), rough=0.55, wear=0.5)')
rep('M["machine2"] = sr.mat.paint("x05_machine_panel", (0.50, 0.49, 0.44), rough=0.50, wear=0.35)',
    'M["machine2"] = sr.mat.paint("x05_machine_panel", (0.39, 0.38, 0.34), rough=0.50, wear=0.35)')
rep('M["wall"] = sr.mat.paint("x05_wall_orange", (0.30, 0.215, 0.145), rough=0.55, wear=0.35)',
    'M["wall"] = sr.mat.paint("x05_wall_orange", (0.235, 0.165, 0.110), rough=0.55, wear=0.35)')
rep('M["wall2"] = sr.mat.paint("x05_wall_rib", (0.39, 0.285, 0.195), rough=0.5, wear=0.3)',
    'M["wall2"] = sr.mat.paint("x05_wall_rib", (0.31, 0.225, 0.155), rough=0.5, wear=0.3)')
rep('''    L = sr.light.point("fire_left", world((0.27, 0.46, 7.5)), 1600.0,
                       (1.0, 0.72, 0.52), radius=3.4)''',
'''    L = sr.light.point("fire_left", world((0.27, 0.46, 7.5)), 1100.0,
                       (1.0, 0.68, 0.46), radius=3.4)''')
rep('''    L = sr.light.point("fire_left_up", world((0.14, 0.22, 9.0)), 1300.0,
                       (1.0, 0.76, 0.58), radius=3.4)''',
'''    L = sr.light.point("fire_left_up", world((0.14, 0.22, 9.0)), 850.0,
                       (1.0, 0.74, 0.55), radius=3.4)''')
rep('''                      world((0.10, 0.04, 13.5)), size=5.0, power=1200.0,
                      rgb=(1.0, 0.74, 0.54))''',
'''                      world((0.10, 0.04, 13.5)), size=5.0, power=520.0,
                      rgb=(1.0, 0.74, 0.54))''')
rep('''                      world((0.15, 0.28, 12.8)), size=9.0, power=1300.0,
                      rgb=(0.72, 0.80, 0.84))''',
'''                      world((0.15, 0.28, 12.8)), size=9.0, power=650.0,
                      rgb=(0.72, 0.80, 0.84))''')
# right smoke side-light neutral and weaker
rep('''    L = sr.light.point("smoke_side", world((0.68, 0.42, 12.0)), 1500.0,
                       (1.0, 0.80, 0.64), radius=3.5)''',
'''    L = sr.light.point("smoke_side", world((0.68, 0.42, 12.0)), 700.0,
                       (0.92, 0.94, 0.96), radius=3.5)''')
rep('''    L = sr.light.point("smoke_up", world((0.8, 0.75, 8.0)), 1800.0,
                       (1.0, 0.6, 0.35), radius=3.0)''',
'''    L = sr.light.point("smoke_up", world((0.8, 0.78, 8.0)), 1000.0,
                       (1.0, 0.66, 0.44), radius=3.0)''')

# --- right clamp bracket smaller / darker cream ---
rep('''    objs.append(_disc_at("right_bracket", 0.26, P, face, M["clamp_lit"], 28))
    objs.append(_disc_at("right_pivot", 0.155, P + face * 0.02, face, M["clamp"], 26))
    objs.append(_disc_at("right_pivot_in", 0.085, P + face * 0.03, face, M["dark"], 22))''',
'''    objs.append(_disc_at("right_bracket", 0.20, P, face, M["clamp_lit"], 28))
    objs.append(_disc_at("right_pivot", 0.115, P + face * 0.02, face, M["clamp"], 26))
    objs.append(_disc_at("right_pivot_in", 0.060, P + face * 0.03, face, M["dark"], 22))''')

# --- D ring: thicker, a touch darker ---
rep('RIM_D = dict(c=(0.490, 0.185), rx=0.106, ry=0.155, rot=-12.0, depth=11.05, tube=0.060)',
    'RIM_D = dict(c=(0.492, 0.190), rx=0.112, ry=0.160, rot=-12.0, depth=11.05, tube=0.072)')
rep('objs.append(screen_ring("pod_rim_loop", RIM_D, M["rim2"]))',
    'objs.append(screen_ring("pod_rim_loop", RIM_D, M["rim"]))')

# --- exposure/grade: darker mids, neutral lifted shadows, warm highlights ---
rep('EXPOSURE = -0.35', 'EXPOSURE = -0.55')
rep('SATURATION = 1.18', 'SATURATION = 1.04')
rep('''            node.inputs["Color Lift"].default_value = (1.035, 1.015, 0.985, 1.0)
            node.inputs["Color Gamma"].default_value = (1.030, 1.000, 0.955, 1.0)
            node.inputs["Color Gain"].default_value = (1.045, 1.000, 0.925, 1.0)''',
'''            node.inputs["Color Lift"].default_value = (1.010, 1.015, 1.060, 1.0)
            node.inputs["Color Gamma"].default_value = (1.020, 1.000, 0.985, 1.0)
            node.inputs["Color Gain"].default_value = (1.050, 1.000, 0.915, 1.0)''')

open(p, 'w', encoding='utf-8').write(s)
print('done')
