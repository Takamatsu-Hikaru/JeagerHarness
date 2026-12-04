p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()


def rep(a, b, n=1):
    global s
    if a not in s:
        print('MISS:', a[:110])
        return
    s = s.replace(a, b, n)


# ---------- bells: subtle scallops, hot mouth fills the lip ----------
rep('        wave = 1.0 + 0.085 * math.cos(9 * a + 0.4)',
    '        wave = 1.0 + 0.022 * math.cos(9 * a + 0.4)')
rep('    objs.append(curve_tube(f"noz_lipwave_{nm}", pts, R * 0.085, M["rim"], cyclic=True, res=4))',
    '    objs.append(curve_tube(f"noz_lipwave_{nm}", pts, R * 0.055, M["rim"], cyclic=True, res=4))')
rep('''    objs.append(_disc_at(f"noz_throat_{nm}", R * 0.74, M0 - axis * 0.055, axis,
                         M["throat_grad"], 48))
    objs.append(_disc_at(f"noz_core_{nm}", R * 0.36, M0 - axis * 0.070, axis, M["hot_core"], 40))''',
'''    objs.append(_disc_at(f"noz_throat_{nm}", R * 0.90, M0 - axis * 0.060, axis,
                         M["throat_grad"], 48))
    objs.append(_disc_at(f"noz_core_{nm}", R * 0.42, M0 - axis * 0.075, axis, M["hot_core"], 40))''')
# gradient brighter and whiter in the middle
rep('    em.inputs["Strength"].default_value = 9.0', '    em.inputs["Strength"].default_value = 13.0')
rep('''    ramp.color_ramp.elements[0].color = (1.0, 0.96, 0.86, 1)
    ramp.color_ramp.elements[1].color = (1.0, 0.38, 0.08, 1)
    ramp.color_ramp.elements.new(0.55).color = (1.0, 0.78, 0.45, 1)''',
'''    ramp.color_ramp.elements[0].color = (1.0, 0.98, 0.92, 1)
    ramp.color_ramp.elements[1].color = (1.0, 0.36, 0.07, 1)
    ramp.color_ramp.elements.new(0.45).color = (1.0, 0.90, 0.70, 1)
    ramp.color_ramp.elements.new(0.75).color = (1.0, 0.62, 0.25, 1)''')

# ---------- fire: bright white cores, orange sheath ----------
rep('(1.0, 0.26, 0.04), 3.0, seed=2.1, streak=8.0)', '(1.0, 0.30, 0.06), 2.0, seed=2.1, streak=8.0)')
rep('(1.0, 0.26, 0.04), 2.8, seed=6.7, streak=8.5)', '(1.0, 0.30, 0.06), 1.9, seed=6.7, streak=8.5)')
rep('(1.0, 0.52, 0.18), 2.4, seed=4.4, streak=11.0)', '(1.0, 0.68, 0.40), 4.6, seed=4.4, streak=11.0)')
rep('(1.0, 0.52, 0.18), 2.3, seed=8.2, streak=11.0)', '(1.0, 0.68, 0.40), 4.3, seed=8.2, streak=11.0)')
rep('("far", Mw, FLAME_DIR_FAR, 0.38, FLAME_LEN + 1.0, 2.2),',
    '("far", Mw, FLAME_DIR_FAR, 0.40, FLAME_LEN + 1.0, 3.6),')
rep('("near", Mn, FLAME_DIR_NEAR, 0.35, FLAME_LEN, 2.0),',
    '("near", Mn, FLAME_DIR_NEAR, 0.37, FLAME_LEN, 3.2),')
rep('("far_b", Mw + Vector((0.40, 0.25, 0.20)), FLAME_DIR_FAR, 0.24, FLAME_LEN - 3.0, 1.3),',
    '("far_b", Mw + Vector((0.40, 0.25, 0.20)), FLAME_DIR_FAR, 0.26, FLAME_LEN - 3.0, 2.0),')
rep('("near_b", Mn + Vector((-0.36, 0.18, -0.10)), FLAME_DIR_NEAR, 0.22,\n             FLAME_LEN - 3.5, 1.2)):',
    '("near_b", Mn + Vector((-0.36, 0.18, -0.10)), FLAME_DIR_NEAR, 0.24,\n             FLAME_LEN - 3.5, 1.8)):')
rep('10.6, (1.0, 0.50, 0.20), 0.20, y_soft=1.1, seed=4.0)',
    '10.6, (1.0, 0.60, 0.30), 0.30, y_soft=1.1, seed=4.0)')
rep('9.5, (1.0, 0.48, 0.18), 0.17, y_soft=1.1, seed=5.0)',
    '9.5, (1.0, 0.58, 0.28), 0.26, y_soft=1.1, seed=5.0)')
# merge core whiter
rep('(1.0, 0.72, 0.44), 0.0, seed=16.2, streak=12.0)',
    '(1.0, 0.80, 0.55), 0.0, seed=16.2, streak=12.0)')

# ---------- backdrop: visible cloud structure (cheap) ----------
rep('''    nramp.color_ramp.elements[0].position = 0.34
    nramp.color_ramp.elements[0].color = (0.62, 0.62, 0.62, 1)
    nramp.color_ramp.elements[1].position = 0.72
    nramp.color_ramp.elements[1].color = (1.15, 1.15, 1.15, 1)''',
'''    nramp.color_ramp.elements[0].position = 0.30
    nramp.color_ramp.elements[0].color = (0.42, 0.42, 0.42, 1)
    nramp.color_ramp.elements[1].position = 0.74
    nramp.color_ramp.elements[1].color = (1.32, 1.32, 1.32, 1)''')
rep('    mul.inputs["Fac"].default_value = 0.72', '    mul.inputs["Fac"].default_value = 0.85')

# ---------- no cloud cards: the backdrop + volumes carry the smoke ----------
rep('''    build_backdrop(CAM)
    build_cloud_cards()
    build_smoke()''',
'''    build_backdrop(CAM)
    build_smoke()''')

# ---------- fewer shadowed lights for speed ----------
rep('''    L = sr.light.point("fire_mid", tuple(p), 3200.0, (1.0, 0.52, 0.27), radius=3.0)
    L.data.use_shadow = True''',
'''    L = sr.light.point("fire_mid", tuple(p), 3200.0, (1.0, 0.52, 0.27), radius=3.0)
    L.data.use_shadow = False''')
rep('''    L = sr.light.point("fire_pod_fill", tuple(p), 950.0, (1.0, 0.60, 0.38), radius=2.4)
    L.data.use_shadow = True''',
'''    L = sr.light.point("fire_pod_fill", tuple(p), 950.0, (1.0, 0.60, 0.38), radius=2.4)
    L.data.use_shadow = False''')
rep('''    L = sr.light.point("fire_left", world((0.27, 0.46, 7.5)), 1350.0,
                       (1.0, 0.68, 0.44), radius=2.6)
    L.data.use_shadow = True''',
'''    L = sr.light.point("fire_left", world((0.27, 0.46, 7.5)), 1100.0,
                       (1.0, 0.68, 0.44), radius=2.6)
    L.data.use_shadow = False''')
rep('''    L = sr.light.point("fire_left_up", world((0.14, 0.22, 9.0)), 850.0,
                       (1.0, 0.74, 0.55), radius=2.6)
    L.data.use_shadow = True''',
'''    L = sr.light.point("fire_left_up", world((0.14, 0.22, 9.0)), 850.0,
                       (1.0, 0.74, 0.55), radius=2.6)
    L.data.use_shadow = False''')
rep('''                      rgb=(1.0, 0.74, 0.54))
    L.data.use_shadow = True''',
'''                      rgb=(1.0, 0.74, 0.54))
    L.data.use_shadow = False''')

# ---------- volumes a bit more present (only 4, cheap) ----------
rep('''    vol("smoke_right_puff", (0.92, 0.52), 17.0, (5.5, 4, 3.5), 0.16, (0.62, 0.60, 0.56),
        ns=1.35, ms=0.05, seed=11, drift=(0.9, 0.0, 0.25))
    vol("smoke_right_lowpuff", (0.86, 0.80), 11.0, (5, 3.5, 3), 0.20, (0.42, 0.37, 0.31),
        ns=1.45, ms=0.0, seed=22, drift=(1.0, 0.0, 0.30))
    vol("smoke_left_puff", (0.10, 0.66), 11.0, (5, 3.5, 4), 0.16, (0.28, 0.25, 0.22),
        ns=1.40, ms=0.0, seed=31, drift=(1.0, 0.0, 0.2))
    vol("smoke_fire_puff", (0.52, 0.82), 10.0, (4.5, 3.2, 2.6), 0.05, (1.0, 0.52, 0.24),
        ns=1.3, ms=0.0, seed=34, drift=(0.5, 0.0, 0.3))''',
'''    vol("smoke_right_puff", (0.92, 0.50), 18.0, (7.5, 5.5, 5), 0.20, (0.66, 0.64, 0.60),
        ns=1.25, ms=0.10, seed=11, drift=(0.9, 0.0, 0.25))
    vol("smoke_right_puff2", (0.84, 0.30), 26.0, (7, 5, 4.5), 0.13, (0.70, 0.70, 0.67),
        ns=1.35, ms=0.10, seed=12, drift=(0.7, 0.1, 0.2))
    vol("smoke_right_lowpuff", (0.88, 0.80), 12.0, (7, 5, 4.5), 0.24, (0.46, 0.41, 0.35),
        ns=1.40, ms=0.0, seed=22, drift=(1.0, 0.0, 0.30))
    vol("smoke_left_puff", (0.10, 0.68), 12.0, (6, 4.5, 5), 0.20, (0.32, 0.30, 0.27),
        ns=1.35, ms=0.0, seed=31, drift=(1.0, 0.0, 0.2))
    vol("smoke_fire_puff", (0.52, 0.85), 10.0, (4.5, 3.2, 2.6), 0.04, (1.0, 0.52, 0.24),
        ns=1.3, ms=0.0, seed=34, drift=(0.5, 0.0, 0.3))''')

open(p, 'w', encoding='utf-8').write(s)
print('done')
