p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()


def rep(a, b, n=1):
    global s
    if a not in s:
        print('MISS:', a[:110])
        return
    s = s.replace(a, b, n)


# ---------- all lights shadowless again: 49 s/frame was over budget ----------
rep('''        L = sr.light.point(f"fire_noz_{nm}", tuple(p), FIRE_P0 * power,
                           (1.0, 0.56, 0.30), radius=1.6)
        L.data.use_shadow = True''',
'''        L = sr.light.point(f"fire_noz_{nm}", tuple(p), FIRE_P0 * power,
                           (1.0, 0.56, 0.30), radius=1.8)
        L.data.use_shadow = False''')
rep('''    L = sr.light.point("fire_mid", tuple(p), 3200.0, (1.0, 0.52, 0.27), radius=3.0)
    L.data.use_shadow = False''',
'''    L = sr.light.point("fire_mid", tuple(p), 3200.0, (1.0, 0.52, 0.27), radius=3.2)
    L.data.use_shadow = False''')
rep('''    L = sr.light.point("rim_light", world((0.47, 0.30, 10.9)), 700.0,
                       (1.0, 0.72, 0.50), radius=1.2)
    L.data.use_shadow = True''',
'''    L = sr.light.point("rim_light", world((0.47, 0.30, 10.9)), 700.0,
                       (1.0, 0.72, 0.50), radius=1.6)
    L.data.use_shadow = False''')

# ---------- fire bigger / brighter ----------
rep('(1.0, 0.30, 0.06), 2.0, seed=2.1, streak=8.0)', '(1.0, 0.32, 0.07), 2.6, seed=2.1, streak=8.0)')
rep('(1.0, 0.30, 0.06), 1.9, seed=6.7, streak=8.5)', '(1.0, 0.32, 0.07), 2.4, seed=6.7, streak=8.5)')
rep('(1.0, 0.68, 0.40), 4.6, seed=4.4, streak=11.0)', '(1.0, 0.70, 0.42), 5.2, seed=4.4, streak=11.0)')
rep('(1.0, 0.68, 0.40), 4.3, seed=8.2, streak=11.0)', '(1.0, 0.70, 0.42), 4.9, seed=8.2, streak=11.0)')
rep('("far", Mw, FLAME_DIR_FAR, 0.40, FLAME_LEN + 1.0, 3.6),',
    '("far", Mw, FLAME_DIR_FAR, 0.44, FLAME_LEN + 1.0, 4.6),')
rep('("near", Mn, FLAME_DIR_NEAR, 0.37, FLAME_LEN, 3.2),',
    '("near", Mn, FLAME_DIR_NEAR, 0.41, FLAME_LEN, 4.2),')
# far column broader at the bottom
rep('(0.598 * W, 1.06 * H), (0.438 * W, 1.06 * H)]',
    '(0.618 * W, 1.06 * H), (0.425 * W, 1.06 * H)]')
# body colors more saturated
rep('(1.0, 0.32, 0.07), 2.6, seed=2.1, streak=8.0)', '(1.0, 0.30, 0.055), 2.6, seed=2.1, streak=8.0)')
rep('(1.0, 0.32, 0.07), 2.4, seed=6.7, streak=8.5)', '(1.0, 0.30, 0.055), 2.4, seed=6.7, streak=8.5)')

# ---------- bell: no radial spokes, smaller core ----------
rep('''    # dark petal seams on the band
    for i in range(9):
        a = 2 * math.pi * i / 9 + 0.35
        rad = e1 * math.cos(a) + e2 * math.sin(a)
        objs.append(_tube_obj(f"noz_seam_{nm}_{i}", front + rad * (ring_b * 1.02),
                              front + rad * (ring_a * 0.96), R * 0.022, M["soot"], 6))
''', '')
rep('    objs.append(curve_tube(f"noz_lipwave_{nm}", pts, R * 0.045, M["rim"], cyclic=True, res=4))',
    '    objs.append(curve_tube(f"noz_lipwave_{nm}", pts, R * 0.060, M["rim"], cyclic=True, res=4))')
rep('    objs.append(_disc_at(f"noz_core_{nm}", R * 0.34, M0 - axis * 0.085, axis, M["hot_core"], 40))',
    '    objs.append(_disc_at(f"noz_core_{nm}", R * 0.26, M0 - axis * 0.085, axis, M["hot_core"], 40))')

# ---------- left: less cool wash, darker machine, stronger wall ----------
rep('''    L = sr.light.area("left_cool", world((0.02, 0.04, 10.5)),
                      world((0.15, 0.28, 12.8)), size=9.0, power=1100.0,
                      rgb=(0.70, 0.80, 0.90))''',
'''    L = sr.light.area("left_cool", world((0.02, 0.04, 10.5)),
                      world((0.15, 0.28, 12.8)), size=9.0, power=520.0,
                      rgb=(0.70, 0.80, 0.90))''')
rep('M["machine"] = sr.mat.paint("x05_machine_hull", (0.255, 0.250, 0.225), rough=0.55, wear=0.5)',
    'M["machine"] = sr.mat.paint("x05_machine_hull", (0.225, 0.222, 0.205), rough=0.55, wear=0.5)')
rep('M["machine2"] = sr.mat.paint("x05_machine_panel", (0.33, 0.32, 0.285), rough=0.50, wear=0.35)',
    'M["machine2"] = sr.mat.paint("x05_machine_panel", (0.30, 0.295, 0.265), rough=0.50, wear=0.35)')

# ---------- D ring: brighter cream on top, dark on the lower left ----------
rep('''    # thick D-shaped roll-bar loop around the far nozzle
    objs.append(screen_ring("pod_rim_loop", RIM_D, M["rim"]))
    inner_spec = dict(RIM_D)''',
'''    # thick D-shaped roll-bar loop around the far nozzle (lit top half, dark lower left)
    top_pts, low_pts = [], []
    cx0, cy0 = RIM_D["c"]
    ca, sa = math.cos(math.radians(RIM_D["rot"])), math.sin(math.radians(RIM_D["rot"]))
    for i in range(25):
        a = -math.pi * 0.15 + math.pi * 1.35 * i / 24
        x = RIM_D["rx"] * math.cos(a)
        y = RIM_D["ry"] * math.sin(a)
        top_pts.append(world((cx0 + x * ca - y * sa, cy0 + x * sa + y * ca, RIM_D["depth"])))
    for i in range(25):
        a = math.pi * 1.20 + math.pi * 0.80 * i / 24
        x = RIM_D["rx"] * math.cos(a)
        y = RIM_D["ry"] * math.sin(a)
        low_pts.append(world((cx0 + x * ca - y * sa, cy0 + x * sa + y * ca, RIM_D["depth"])))
    objs.append(curve_tube("pod_rim_loop_a", top_pts, RIM_D["tube"], M["rim2"], res=6))
    objs.append(curve_tube("pod_rim_loop_b", low_pts, RIM_D["tube"], M["rim"], res=6))
    inner_spec = dict(RIM_D)''')
rep('''    inner_spec["depth"] = RIM_D["depth"] + 0.10
    objs.append(screen_ring("pod_rim_seam", inner_spec, M["soot"]))''',
'''    inner_spec["depth"] = RIM_D["depth"] + 0.10
    objs.append(screen_ring("pod_rim_seam", inner_spec, M["soot"]))''')

open(p, 'w', encoding='utf-8').write(s)
print('done')
