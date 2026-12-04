p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()


def rep(a, b, n=1):
    global s
    if a not in s:
        print('MISS:', a[:110])
        return
    s = s.replace(a, b, n)


# ---------- lights cast shadows (depth and dark/bright breakup on the pod) ----------
rep('''        L = sr.light.point(f"fire_noz_{nm}", tuple(p), FIRE_P0 * power,
                           (1.0, 0.56, 0.30), radius=2.4)
        L.data.use_shadow = False''',
'''        L = sr.light.point(f"fire_noz_{nm}", tuple(p), FIRE_P0 * power,
                           (1.0, 0.56, 0.30), radius=1.6)
        L.data.use_shadow = True''')
rep('''    L = sr.light.point("fire_mid", tuple(p), 3200.0, (1.0, 0.52, 0.27), radius=4.5)
    L.data.use_shadow = False''',
'''    L = sr.light.point("fire_mid", tuple(p), 3200.0, (1.0, 0.52, 0.27), radius=3.0)
    L.data.use_shadow = True''')
rep('''    L = sr.light.point("fire_pod_fill", tuple(p), 950.0, (1.0, 0.60, 0.38), radius=3.4)
    L.data.use_shadow = False''',
'''    L = sr.light.point("fire_pod_fill", tuple(p), 950.0, (1.0, 0.60, 0.38), radius=2.4)
    L.data.use_shadow = True''')
rep('''    L = sr.light.point("rim_light", world((0.47, 0.30, 10.9)), 900.0,
                       (1.0, 0.72, 0.50), radius=1.8)
    L.data.use_shadow = False''',
'''    L = sr.light.point("rim_light", world((0.47, 0.30, 10.9)), 700.0,
                       (1.0, 0.72, 0.50), radius=1.2)
    L.data.use_shadow = True''')
rep('''    L = sr.light.point("fire_left", world((0.27, 0.46, 7.5)), 1350.0,
                       (1.0, 0.68, 0.44), radius=3.4)
    L.data.use_shadow = False''',
'''    L = sr.light.point("fire_left", world((0.27, 0.46, 7.5)), 1350.0,
                       (1.0, 0.68, 0.44), radius=2.6)
    L.data.use_shadow = True''')
rep('''    L = sr.light.point("fire_left_up", world((0.14, 0.22, 9.0)), 850.0,
                       (1.0, 0.74, 0.55), radius=3.4)
    lights.append(L)''',
'''    L = sr.light.point("fire_left_up", world((0.14, 0.22, 9.0)), 850.0,
                       (1.0, 0.74, 0.55), radius=2.6)
    L.data.use_shadow = True
    lights.append(L)''')
rep('''                      rgb=(1.0, 0.74, 0.54))
    L.data.use_shadow = False
    lights.append(L)''',
'''                      rgb=(1.0, 0.74, 0.54))
    L.data.use_shadow = True
    lights.append(L)''')

# ---------- grade: keep the fire saturated, desaturate the rest ----------
rep('SATURATION = 1.22', 'SATURATION = 1.04')
rep('''            node.inputs["Color Lift"].default_value = (1.090, 1.070, 1.050, 1.0)
            node.inputs["Color Gamma"].default_value = (1.030, 1.000, 0.965, 1.0)
            node.inputs["Color Gain"].default_value = (1.080, 1.000, 0.885, 1.0)''',
'''            node.inputs["Color Lift"].default_value = (1.080, 1.075, 1.075, 1.0)
            node.inputs["Color Gamma"].default_value = (1.020, 1.000, 0.980, 1.0)
            node.inputs["Color Gain"].default_value = (1.050, 1.000, 0.930, 1.0)''')
# warmer fog add slightly less orange
rep('fog.inputs["Color2"].default_value = (0.040, 0.026, 0.013, 1.0)',
    'fog.inputs["Color2"].default_value = (0.034, 0.026, 0.018, 1.0)')

# ---------- fire source colours more saturated (grade no longer helps) ----------
rep('(1.0, 0.30, 0.055), 2.8, seed=2.1, streak=8.0)', '(1.0, 0.26, 0.04), 3.0, seed=2.1, streak=8.0)')
rep('(1.0, 0.30, 0.055), 2.6, seed=6.7, streak=8.5)', '(1.0, 0.26, 0.04), 2.8, seed=6.7, streak=8.5)')
rep('(1.0, 0.60, 0.26), 2.2, seed=4.4, streak=11.0)', '(1.0, 0.52, 0.18), 2.4, seed=4.4, streak=11.0)')
rep('(1.0, 0.60, 0.26), 2.1, seed=8.2, streak=11.0)', '(1.0, 0.52, 0.18), 2.3, seed=8.2, streak=11.0)')
rep('10.6, (1.0, 0.56, 0.26), 0.24, y_soft=1.1, seed=4.0)',
    '10.6, (1.0, 0.50, 0.20), 0.20, y_soft=1.1, seed=4.0)')
rep('9.5, (1.0, 0.54, 0.24), 0.20, y_soft=1.1, seed=5.0)',
    '9.5, (1.0, 0.48, 0.18), 0.17, y_soft=1.1, seed=5.0)')
rep('10.5, (1.0, 0.52, 0.22), 0.07, y_soft=0.9, seed=2.0)',
    '10.5, (1.0, 0.44, 0.16), 0.04, y_soft=0.9, seed=2.0)')
rep('9.4, (1.0, 0.50, 0.20), 0.06, y_soft=0.9, seed=3.0)',
    '9.4, (1.0, 0.42, 0.14), 0.03, y_soft=0.9, seed=3.0)')

# ---------- D ring position/thickness ----------
rep('RIM_D = dict(c=(0.492, 0.190), rx=0.112, ry=0.160, rot=-12.0, depth=11.05, tube=0.085)',
    'RIM_D = dict(c=(0.498, 0.192), rx=0.122, ry=0.162, rot=-12.0, depth=11.05, tube=0.095)')
# bell scallops: fewer, deeper lobes; remove the smooth lip torus
rep('    objs.append(_ring_at(f"noz_lip_{nm}", R * 0.95, R * 0.028, M0, axis, M["rim"], 48))',
    '')
rep('        wave = 1.0 + 0.045 * math.cos(11 * a + 0.4)',
    '        wave = 1.0 + 0.085 * math.cos(9 * a + 0.4)')
rep('    objs.append(curve_tube(f"noz_lipwave_{nm}", pts, R * 0.062, M["rim"], cyclic=True, res=4))',
    '    objs.append(curve_tube(f"noz_lipwave_{nm}", pts, R * 0.085, M["rim"], cyclic=True, res=4))')

# ---------- sky card teal, clouds less warm ----------
rep('c("cl_sky_r", (0.72 * Wp, -0.04 * Hp, 1.02 * Wp, 0.30 * Hp), 42.0,\n      (0.50, 0.58, 0.56), 0.24, 2.8, 1.0, (0.5, 0.5))',
    'c("cl_sky_r", (0.72 * Wp, -0.04 * Hp, 1.02 * Wp, 0.30 * Hp), 42.0,\n      (0.24, 0.42, 0.37), 0.34, 2.8, 1.0, (0.5, 0.5))')
rep('c("cl_sky_r2", (0.84 * Wp, 0.02 * Hp, 1.01 * Wp, 0.24 * Hp), 44.0,\n      (0.58, 0.63, 0.60), 0.28, 3.6, 2.0, (0.38, 0.30))',
    'c("cl_sky_r2", (0.84 * Wp, 0.02 * Hp, 1.01 * Wp, 0.24 * Hp), 44.0,\n      (0.50, 0.58, 0.54), 0.22, 3.6, 2.0, (0.38, 0.30))')
# cloud cards: envelope dies before the card border
rep('''    env.color_ramp.elements[0].position = 0.06
    env.color_ramp.elements[0].color = (1, 1, 1, 1)
    env.color_ramp.elements[1].position = 0.92
    env.color_ramp.elements[1].color = (0, 0, 0, 1)''',
'''    env.color_ramp.elements[0].position = 0.04
    env.color_ramp.elements[0].color = (1, 1, 1, 1)
    env.color_ramp.elements[1].position = 0.78
    env.color_ramp.elements[1].color = (0, 0, 0, 1)''')
# neutral grey bottom-left / left mid
rep('c("cl_left_low", (-0.01 * Wp, 0.66 * Hp, 0.36 * Wp, 1.02 * Hp), 8.0,\n      (0.27, 0.22, 0.18), 0.70, 2.5, 8.0, (0.5, 0.5), warm=(0.30, 0.21, 0.13))',
    'c("cl_left_low", (-0.01 * Wp, 0.66 * Hp, 0.36 * Wp, 1.02 * Hp), 8.0,\n      (0.30, 0.28, 0.24), 0.74, 2.5, 8.0, (0.5, 0.5), warm=(0.32, 0.26, 0.19))')
rep('c("cl_left_mid", (-0.02 * Wp, 0.28 * Hp, 0.30 * Wp, 0.76 * Hp), 12.0,\n      (0.28, 0.24, 0.20), 0.58, 2.2, 7.0, (0.5, 0.5), warm=(0.34, 0.25, 0.16))',
    'c("cl_left_mid", (-0.02 * Wp, 0.28 * Hp, 0.30 * Wp, 0.76 * Hp), 12.0,\n      (0.30, 0.27, 0.23), 0.60, 2.2, 7.0, (0.5, 0.5), warm=(0.34, 0.27, 0.19))')
# wall less bright
rep('M["wall"] = sr.mat.paint("x05_wall_orange", (0.215, 0.125, 0.068), rough=0.55, wear=0.35)',
    'M["wall"] = sr.mat.paint("x05_wall_orange", (0.185, 0.112, 0.062), rough=0.55, wear=0.35)')

open(p, 'w', encoding='utf-8').write(s)
print('done')
