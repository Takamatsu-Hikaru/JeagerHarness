p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()
orig = s

def rep(a, b):
    global s
    if a not in s:
        print('MISS:', a.splitlines()[0][:90])
        return
    s = s.replace(a, b, 1)

# flames: wider, stronger
rep('("far", Mw, FLAME_DIR_FAR, 0.45, FLAME_LEN + 1.5, 13.0),',
    '("far", Mw, FLAME_DIR_FAR, 0.55, FLAME_LEN + 1.5, 23.0),')
rep('("near", Mn, FLAME_DIR_NEAR, 0.40, FLAME_LEN, 11.0),',
    '("near", Mn, FLAME_DIR_NEAR, 0.50, FLAME_LEN, 20.0),')
rep('("far_b", Mw + Vector((0.55, 0.25, 0.25)), FLAME_DIR_FAR, 0.24, FLAME_LEN - 2.0, 5.5),',
    '("far_b", Mw + Vector((0.55, 0.25, 0.25)), FLAME_DIR_FAR, 0.30, FLAME_LEN - 2.0, 9.0),')
rep('("near_b", Mn + Vector((-0.5, 0.2, -0.1)), FLAME_DIR_NEAR, 0.22, FLAME_LEN - 2.5, 5.0)):',
    '("near_b", Mn + Vector((-0.5, 0.2, -0.1)), FLAME_DIR_NEAR, 0.28, FLAME_LEN - 2.5, 8.0)):')
rep('FLAME_LEN + 1.0, 0.50, (1.0, 0.38, 0.16), 7.0, 63)',
    'FLAME_LEN + 1.0, 0.60, (1.0, 0.38, 0.16), 10.0, 63)')
# halos a touch lower
rep('11.4, (1.0, 0.50, 0.20), 0.55, y_soft=0.8, seed=2.0))',
    '11.4, (1.0, 0.50, 0.20), 0.32, y_soft=0.8, seed=2.0))')
rep('9.8, (1.0, 0.52, 0.22), 0.45, y_soft=0.8, seed=3.0))',
    '9.8, (1.0, 0.52, 0.22), 0.28, y_soft=0.8, seed=3.0))')

# left machine lighter
rep('(0.11, 0.155, 13.0), (0.02, 0.145, 13.6), (-0.03, 0.13, 14.0)], M["machine"]))',
    '(0.11, 0.155, 13.0), (0.02, 0.145, 13.6), (-0.03, 0.13, 14.0)], M["hull2"]))')
rep('M["machine"] = sr.mat.paint("x05_machine", (0.52, 0.50, 0.46), rough=0.5, wear=0.3)',
    'M["machine"] = sr.mat.paint("x05_machine", (0.58, 0.55, 0.50), rough=0.5, wear=0.3)')

# wall: warmer, ribs as dark seams, extra horizontal bands
rep('M["wall"] = sr.mat.paint("x05_wall", (0.30, 0.235, 0.175), rough=0.55, wear=0.35)',
    'M["wall"] = sr.mat.paint("x05_wall", (0.36, 0.27, 0.19), rough=0.55, wear=0.35)')
rep('objs.append(screen_bar(f"left_wall_rib_{i}", (x0, 0.40, 9.8), (x1, 1.0, 5.6),\n                               4.0, 0.12, M["machine"]))',
    'objs.append(screen_bar(f"left_wall_rib_{i}", (x0, 0.40, 9.8), (x1, 1.0, 5.6),\n                               3.0, 0.12, M["soot"]))')
rep('''    # pale pipe running down behind the wall''',
'''    # warm highlight strips on the ribbed panel
    for i in range(3):
        t = i / 2.0
        x0 = 0.256 + t * 0.052
        x1 = 0.286 + t * 0.075
        objs.append(screen_bar(f"left_wall_hi_{i}", (x0, 0.46, 9.2), (x1, 0.95, 5.9),
                               3.0, 0.10, M["machine"]))
    # pale pipe running down behind the wall''')

# lights for the machine and wall
rep('''    L = sr.light.point("fire_left_up", world((0.16, 0.22, 9.0)), 2600.0,
                       (1.0, 0.62, 0.40), radius=2.8)''',
'''    L = sr.light.point("fire_left_up", world((0.16, 0.22, 8.5)), 4200.0,
                       (1.0, 0.62, 0.40), radius=3.2)
    lights.append(L)
    L = sr.light.area("machine_fill", world((0.18, 0.20, 8.0)),
                      world((0.10, 0.06, 13.5)), size=5.0, power=3200.0,
                      rgb=(1.0, 0.72, 0.52))''')

# right hardware lighter
rep('objs.append(_tube_obj("right_vpipe", A, B, 0.20, M["dark"], 18))',
    'objs.append(_tube_obj("right_vpipe", A, B, 0.26, M["grey"], 18))')
rep('objs.append(curve_tube("right_arm", [world(p) for p in arm_pts], 0.16, M["dark"], res=5))',
    'objs.append(curve_tube("right_arm", [world(p) for p in arm_pts], 0.20, M["grey"], res=5))')
rep('objs.append(beam("right_blade", (0.918, 0.212, 13.4), (1.03, 0.285, 13.0),\n                     0.120, 0.22, M["dark"]))',
    'objs.append(beam("right_blade", (0.918, 0.212, 13.4), (1.03, 0.285, 13.0),\n                     0.22, 0.30, M["grey"]))')
rep('objs.append(beam("right_blade_face", (0.930, 0.225, 13.35), (1.02, 0.278, 13.0),\n                     0.070, 0.14, M["grey"]))',
    'objs.append(beam("right_blade_face", (0.930, 0.225, 13.35), (1.02, 0.278, 13.0),\n                     0.12, 0.18, M["machine"]))')
rep('objs.append(_tube_obj("right_rod", world((0.905, 0.208, 13.5)),\n                          world((0.848, 0.318, 12.6)), 0.09, M["dark"], 10))',
    'objs.append(_tube_obj("right_rod", world((0.905, 0.208, 13.5)),\n                          world((0.848, 0.318, 12.6)), 0.10, M["grey"], 10))')
rep('objs.append(_tube_obj("right_low_pipe", p0, p1, 0.30, M["under2"], 22))',
    'objs.append(_tube_obj("right_low_pipe", p0, p1, 0.30, M["grey"], 22))')
rep('objs.append(_tube_obj("right_low_pipe_b", p0 + Vector((0.1, 0.2, 0.0)),\n                          p1 + Vector((0.1, 0.2, 0.0)), 0.13, M["dark"], 16))',
    'objs.append(_tube_obj("right_low_pipe_b", p0 + Vector((0.1, 0.2, 0.0)),\n                          p1 + Vector((0.1, 0.2, 0.0)), 0.14, M["under2"], 16))')

open(p, 'w', encoding='utf-8').write(s)
print('patched6, changed:', s != orig)
