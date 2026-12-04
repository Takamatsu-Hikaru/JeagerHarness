p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()
orig = s

def rep(a, b):
    global s
    if a not in s:
        print('MISS:', a.splitlines()[0][:90])
        return
    s = s.replace(a, b, 1)

# ---- plume cores less white at 587 ----
rep('("far", Mw, FLAME_DIR_FAR, 0.48, FLAME_LEN + 1.5, 11.0),',
    '("far", Mw, FLAME_DIR_FAR, 0.48, FLAME_LEN + 1.5, 7.5),')
rep('("near", Mn, FLAME_DIR_NEAR, 0.44, FLAME_LEN, 9.5),',
    '("near", Mn, FLAME_DIR_NEAR, 0.44, FLAME_LEN, 6.5),')
rep('("far_b", Mw + Vector((0.55, 0.25, 0.25)), FLAME_DIR_FAR, 0.30, FLAME_LEN - 2.0, 6.0),',
    '("far_b", Mw + Vector((0.55, 0.25, 0.25)), FLAME_DIR_FAR, 0.30, FLAME_LEN - 2.0, 4.0),')
rep('("near_b", Mn + Vector((-0.5, 0.2, -0.1)), FLAME_DIR_NEAR, 0.28, FLAME_LEN - 2.5, 5.0)):',
    '("near_b", Mn + Vector((-0.5, 0.2, -0.1)), FLAME_DIR_NEAR, 0.28, FLAME_LEN - 2.5, 3.5)):')

# ---- merge wall wider/brighter at the end ----
rep('''    merge = flame_sheet("flame_merge_body",
                        [(0.345 * W, 0.30 * H), (0.600 * W, 0.30 * H),
                         (0.650 * W, 1.05 * H), (0.290 * W, 1.05 * H)],
                        10.6, (1.0, 0.38, 0.12), 1.0, 0.10, 0.46, seed=14.6)
    for f_, v in ((F0, 0.0), (615, 0.0), (632, 1.2), (645, 2.6), (F1, 3.4)):''',
'''    merge = flame_sheet("flame_merge_body",
                        [(0.330 * W, 0.30 * H), (0.615 * W, 0.30 * H),
                         (0.660 * W, 1.05 * H), (0.280 * W, 1.05 * H)],
                        10.6, (1.0, 0.36, 0.10), 1.0, 0.10, 0.50, seed=14.6)
    for f_, v in ((F0, 0.0), (615, 0.0), (632, 1.8), (645, 4.0), (F1, 6.0)):''')
rep('''    for f_, v in ((F0, 0.0), (615, 0.0), (632, 1.4), (645, 2.8), (F1, 3.8)):''',
    '''    for f_, v in ((F0, 0.0), (615, 0.0), (632, 2.2), (645, 4.6), (F1, 7.0)):''')
rep('[(0.455 * W, 0.30 * H), (0.545 * W, 0.30 * H),\n                              (0.575 * W, 1.05 * H), (0.420 * W, 1.05 * H)],',
    '[(0.440 * W, 0.30 * H), (0.555 * W, 0.30 * H),\n                              (0.595 * W, 1.05 * H), (0.400 * W, 1.05 * H)],')

# ---- left wall: stronger bright edge + dark recesses ----
rep('objs.append(screen_bar("left_wall_edge", (0.228, 0.295, 11.4), (0.256, 1.02, 5.4),\n                       13.0, 0.30, M["rim2"]))',
    'objs.append(screen_bar("left_wall_edge", (0.227, 0.295, 11.35), (0.255, 1.02, 5.35),\n                       15.0, 0.30, M["rim2"]))')
rep('''    # warm highlight strips on the ribbed panel''',
'''    # dark recessed panels between the ribs
    for i in range(3):
        t = (i + 0.5) / 3.0
        x0 = 0.264 + t * 0.055
        x1 = 0.292 + t * 0.080
        objs.append(screen_poly(f"left_wall_recess_{i}", [
            (x0, 0.46 + 0.02 * i, 9.1), (x0 + 0.022, 0.46, 9.0),
            (x1 + 0.020, 0.90, 6.2), (x1, 0.90, 6.2)], M["soot"]))
    # warm highlight strips on the ribbed panel''')

# ---- cooler, brighter left machine ----
rep('M["machine"] = sr.mat.paint("x05_machine", (0.46, 0.47, 0.44), rough=0.5, wear=0.3)',
    'M["machine"] = sr.mat.paint("x05_machine", (0.48, 0.50, 0.48), rough=0.5, wear=0.3)')
rep('''    L = sr.light.area("left_cool", world((0.05, 0.10, 11.0)),
                      world((0.17, 0.30, 12.5)), size=8.0, power=1600.0,
                      rgb=(0.72, 0.80, 0.84))''',
'''    L = sr.light.area("left_cool", world((0.02, 0.04, 10.0)),
                      world((0.15, 0.28, 12.5)), size=9.0, power=3400.0,
                      rgb=(0.72, 0.80, 0.84))''')

# ---- sky clear above the right smoke ----
rep('vol("smoke_pale_right2", (0.88, 0.44), 21.0, (7, 4, 2.5), 0.30, (0.70, 0.71, 0.69),\n        ns=1.25, ms=0.35, seed=12)',
    'vol("smoke_pale_right2", (0.90, 0.52), 21.0, (7, 4, 2.2), 0.30, (0.70, 0.71, 0.69),\n        ns=1.25, ms=0.35, seed=12)')
rep('vol("smoke_right_mid", (0.74, 0.28), 18.0, (5, 4, 3), 0.34, (0.82, 0.79, 0.72),\n        ns=1.3, ms=0.40, seed=22)',
    'vol("smoke_right_mid", (0.76, 0.34), 18.0, (5, 4, 3), 0.34, (0.82, 0.79, 0.72),\n        ns=1.3, ms=0.30, seed=22)')
rep('    ob = sr.proj.quad_at("sky_patch", cam, F0,', '    ob = sr.proj.quad_at("sky_patch", cam, F0,')

# ---- extra distinct smoke lobes to break the smooth right cloud ----
rep('''    vol("smoke_right_lobe", (0.96, 0.52), 12.0, (4, 4, 4), 0.38, (0.66, 0.60, 0.53),
        ns=1.45, ms=0.35, seed=23)''',
'''    vol("smoke_right_lobe", (0.96, 0.52), 12.0, (4, 4, 4), 0.38, (0.66, 0.60, 0.53),
        ns=1.45, ms=0.20, seed=23)
    vol("smoke_right_lobe2", (0.70, 0.62), 14.0, (5, 4, 3.5), 0.32, (0.78, 0.74, 0.67),
        ns=1.5, ms=0.20, seed=24)
    vol("smoke_right_lobe3", (0.84, 0.20), 17.0, (4, 3, 2.5), 0.22, (0.76, 0.74, 0.69),
        ns=1.5, ms=0.25, seed=25)''')

open(p, 'w', encoding='utf-8').write(s)
print('patched15, changed:', s != orig)
