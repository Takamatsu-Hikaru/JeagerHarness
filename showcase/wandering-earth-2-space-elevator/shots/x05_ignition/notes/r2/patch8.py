p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()
orig = s

def rep(a, b):
    global s
    if a not in s:
        print('MISS:', a.splitlines()[0][:90])
        return
    s = s.replace(a, b, 1)

# ---- flame sheets: stronger and wider ----
rep('11.7, (1.0, 0.42, 0.15), 1.15, 0.055, 0.118, seed=2.1))',
    '11.7, (1.0, 0.42, 0.15), 3.2, 0.17, 0.36, seed=2.1))')
rep('11.3, (1.0, 0.60, 0.38), 1.25, 0.032, 0.072, seed=4.4))',
    '11.3, (1.0, 0.60, 0.38), 2.6, 0.10, 0.20, seed=4.4))')
rep('10.1, (1.0, 0.42, 0.15), 1.05, 0.045, 0.10, seed=6.7))',
    '10.1, (1.0, 0.42, 0.15), 2.8, 0.15, 0.33, seed=6.7))')
rep('9.8, (1.0, 0.60, 0.38), 1.15, 0.028, 0.062, seed=8.2))',
    '9.8, (1.0, 0.60, 0.38), 2.2, 0.09, 0.18, seed=8.2))')
# vertical fade: bright at top, softer at the bottom
rep('''    vfade.color_ramp.elements[0].position = 0.0
    vfade.color_ramp.elements[0].color = (0.35, 0.35, 0.35, 1)
    vfade.color_ramp.elements[1].position = 1.0
    vfade.color_ramp.elements[1].color = (1, 1, 1, 1)''',
'''    vfade.color_ramp.elements[0].position = 0.0
    vfade.color_ramp.elements[0].color = (1, 1, 1, 1)
    vfade.color_ramp.elements[1].position = 1.0
    vfade.color_ramp.elements[1].color = (0.55, 0.55, 0.55, 1)''')

# ---- plume strengths down a touch ----
rep('("far", Mw, FLAME_DIR_FAR, 0.55, FLAME_LEN + 1.5, 23.0),',
    '("far", Mw, FLAME_DIR_FAR, 0.55, FLAME_LEN + 1.5, 14.0),')
rep('("near", Mn, FLAME_DIR_NEAR, 0.50, FLAME_LEN, 20.0),',
    '("near", Mn, FLAME_DIR_NEAR, 0.50, FLAME_LEN, 12.0),')
rep('("far_b", Mw + Vector((0.55, 0.25, 0.25)), FLAME_DIR_FAR, 0.30, FLAME_LEN - 2.0, 9.0),',
    '("far_b", Mw + Vector((0.55, 0.25, 0.25)), FLAME_DIR_FAR, 0.30, FLAME_LEN - 2.0, 6.0),')
rep('("near_b", Mn + Vector((-0.5, 0.2, -0.1)), FLAME_DIR_NEAR, 0.28, FLAME_LEN - 2.5, 8.0)):',
    '("near_b", Mn + Vector((-0.5, 0.2, -0.1)), FLAME_DIR_NEAR, 0.28, FLAME_LEN - 2.5, 5.0)):')
rep('FLAME_LEN + 1.0, 0.60, (1.0, 0.38, 0.16), 10.0, 63)',
    'FLAME_LEN + 1.0, 0.60, (1.0, 0.38, 0.16), 7.0, 63)')

# ---- sky fade later ----
rep('''    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (1, 1, 1, 1)
    ramp.color_ramp.elements[1].position = 0.45
    ramp.color_ramp.elements[1].color = (0, 0, 0, 1)''',
'''    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (1, 1, 1, 1)
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = (0, 0, 0, 1)''')

# ---- left machine: back to grey, more detail ----
rep('(0.11, 0.155, 13.0), (0.02, 0.145, 13.6), (-0.03, 0.13, 14.0)], M["hull2"]))',
    '(0.11, 0.155, 13.0), (0.02, 0.145, 13.6), (-0.03, 0.13, 14.0)], M["machine"]))')
rep('''    for i, (x, y, w, h) in enumerate(((0.010, 0.030, 0.028, 0.020),''',
'''    # dark panel seams and recesses on the machine face
    for i in range(4):
        xx = 0.020 + i * 0.045
        objs.append(screen_bar(f"left_machine_seam_{i}", (xx, 0.010, 14.4),
                               (xx + 0.004, 0.140, 13.6), 2.5, 0.02, M["soot"]))
    objs.append(screen_bar("left_machine_hseam", (0.005, 0.100, 14.2),
                           (0.205, 0.115, 13.3), 2.5, 0.02, M["soot"]))
    objs.append(screen_poly("left_machine_recess", [
        (0.085, -0.005, 14.3), (0.165, -0.005, 14.1), (0.170, 0.070, 13.8),
        (0.090, 0.075, 14.0)], M["soot"]))
    for i, (x, y, w, h) in enumerate(((0.010, 0.030, 0.028, 0.020),''')
# arm colour grey + bolts
rep('objs.append(beam("left_arm", (-0.03, 0.196, 13.2), (0.232, 0.246, 11.6),\n                     0.22, 0.30, M["grey"]))',
    'objs.append(beam("left_arm", (-0.03, 0.196, 13.2), (0.232, 0.246, 11.6),\n                     0.22, 0.30, M["machine"]))')
rep('''    # end bracket + round joint at the arm tip''',
'''    # bolts along the arm
    for i in range(6):
        t = (i + 0.5) / 6.0
        bx = -0.02 + t * 0.24
        by = 0.198 + t * 0.046
        objs.append(_disc_at(f"left_arm_bolt_{i}", 0.020, world((bx, by - 0.012, 12.6 - t * 1.3)),
                             Vector((0, -1, 0.25)).normalized(), M["rim2"], 12))
    # end bracket + round joint at the arm tip''')
# machine fill less
rep('world((0.10, 0.06, 13.5)), size=5.0, power=3200.0,', 'world((0.10, 0.06, 13.5)), size=5.0, power=1800.0,')

# ---- right clamp darker/thinner ----
rep('objs.append(_tube_obj("right_vpipe", A, B, 0.26, M["grey"], 18))',
    'objs.append(_tube_obj("right_vpipe", A, B, 0.22, M["under2"], 18))')
rep('objs.append(curve_tube("right_arm", [world(p) for p in arm_pts], 0.20, M["grey"], res=5))',
    'objs.append(curve_tube("right_arm", [world(p) for p in arm_pts], 0.15, M["under2"], res=5))')
rep('Vector((0.94, 0.20, 0.28)).normalized(), M["rim"], 32))',
    'Vector((0.94, 0.20, 0.28)).normalized(), M["grey"], 32))')
rep('objs.append(beam("right_blade", (0.918, 0.212, 13.4), (1.03, 0.285, 13.0),\n                     0.22, 0.30, M["grey"]))',
    'objs.append(beam("right_blade", (0.918, 0.212, 13.4), (1.03, 0.285, 13.0),\n                     0.18, 0.24, M["under2"]))')
rep('objs.append(beam("right_blade_face", (0.930, 0.225, 13.35), (1.02, 0.278, 13.0),\n                     0.12, 0.18, M["machine"]))',
    'objs.append(beam("right_blade_face", (0.930, 0.225, 13.35), (1.02, 0.278, 13.0),\n                     0.10, 0.14, M["grey"]))')
rep('objs.append(_tube_obj("right_rod", world((0.905, 0.208, 13.5)),\n                          world((0.848, 0.318, 12.6)), 0.10, M["grey"], 10))',
    'objs.append(_tube_obj("right_rod", world((0.905, 0.208, 13.5)),\n                          world((0.848, 0.318, 12.6)), 0.07, M["under2"], 10))')

open(p, 'w', encoding='utf-8').write(s)
print('patched8, changed:', s != orig)
