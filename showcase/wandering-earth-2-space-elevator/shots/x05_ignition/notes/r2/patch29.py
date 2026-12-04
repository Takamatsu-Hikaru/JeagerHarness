p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()


def rep(a, b, n=1):
    global s
    if a not in s:
        print('MISS:', a[:110])
        return
    s = s.replace(a, b, n)


# --- fill sheets only appear late (keep the two columns separate early) ---
rep('''        sheets.append(flame_sheet(name, corners, depth, rgb, st, seed=sd, streak=sk))''',
'''        fill = flame_sheet(name, corners, depth, rgb, st, seed=sd, streak=sk)
        _key_strength(fill, [(F0, 0.0), (615, 0.0), (630, 0.35), (F1, 1.1)])
        sheets.append(fill)''')
# rename variable shadowing check: the loop uses name/depth/rgb/st variables; fine

# --- bells: one scalloped lip, subtler ---
rep('    objs.append(_ring_at(f"noz_lip_{nm}", R * 0.98, R * 0.055, M0, axis, M["rim2"], 48))',
    '    objs.append(_ring_at(f"noz_lip_{nm}", R * 0.955, R * 0.040, M0, axis, M["rim"], 48))')
rep('    objs.append(curve_tube(f"noz_lipwave_{nm}", pts, R * 0.085, M["rim"], cyclic=True, res=4))',
    '    objs.append(curve_tube(f"noz_lipwave_{nm}", pts, R * 0.050, M["rim"], cyclic=True, res=4))')
rep('        bmesh.ops.scale(bm, vec=(R * 0.22, R * 0.20, R * 0.07), verts=bm.verts)',
    '        bmesh.ops.scale(bm, vec=(R * 0.20, R * 0.17, R * 0.055), verts=bm.verts)')

# --- D ring thicker ---
rep('RIM_D = dict(c=(0.492, 0.190), rx=0.112, ry=0.160, rot=-12.0, depth=11.05, tube=0.072)',
    'RIM_D = dict(c=(0.492, 0.190), rx=0.112, ry=0.160, rot=-12.0, depth=11.05, tube=0.085)')

# --- left machine darker, more panel breakup ---
rep('M["machine"] = sr.mat.paint("x05_machine_hull", (0.30, 0.295, 0.265), rough=0.55, wear=0.5)',
    'M["machine"] = sr.mat.paint("x05_machine_hull", (0.255, 0.250, 0.225), rough=0.55, wear=0.5)')
rep('M["machine2"] = sr.mat.paint("x05_machine_panel", (0.39, 0.38, 0.34), rough=0.50, wear=0.35)',
    'M["machine2"] = sr.mat.paint("x05_machine_panel", (0.33, 0.32, 0.285), rough=0.50, wear=0.35)')
rep('M["wall"] = sr.mat.paint("x05_wall_orange", (0.20, 0.125, 0.075), rough=0.55, wear=0.35)',
    'M["wall"] = sr.mat.paint("x05_wall_orange", (0.215, 0.125, 0.068), rough=0.55, wear=0.35)')
# add dark bands / recesses on the machine face
rep('''    # panel seams on the machine face
    for i in range(5):''',
'''    # dark brow band under the roof and a large lower-right recess
    objs.append(screen_poly("left_brow", [
        (0.006, 0.090, 14.3), (0.150, 0.075, 13.8), (0.212, 0.095, 13.3),
        (0.210, 0.128, 13.15), (0.140, 0.112, 13.6), (0.006, 0.122, 14.15)], M["machine3"]))
    objs.append(screen_poly("left_recess2", [
        (0.150, 0.090, 13.9), (0.212, 0.100, 13.35), (0.216, 0.190, 13.0),
        (0.168, 0.182, 13.4)], M["soot"]))
    # panel seams on the machine face
    for i in range(5):''')
rep('''    objs.append(screen_bar("left_seam_h", (0.000, 0.118, 14.2), (0.215, 0.130, 13.2),
                           2.6, 0.02, M["machine3"]))''',
'''    objs.append(screen_bar("left_seam_h", (0.000, 0.118, 14.2), (0.215, 0.130, 13.2),
                           2.6, 0.02, M["machine3"]))
    objs.append(screen_bar("left_seam_h2", (0.000, 0.176, 13.9), (0.205, 0.196, 12.9),
                           3.4, 0.02, M["machine3"]))''')
# slightly stronger warm light on wall
rep('''    L = sr.light.point("fire_left", world((0.27, 0.46, 7.5)), 1100.0,
                       (1.0, 0.68, 0.46), radius=3.4)''',
'''    L = sr.light.point("fire_left", world((0.27, 0.46, 7.5)), 1350.0,
                       (1.0, 0.68, 0.44), radius=3.4)''')

# --- grade: lift shadows, brighter overall, keep warm highlights ---
rep('EXPOSURE = -0.55', 'EXPOSURE = -0.38')
rep('''            node.inputs["Color Lift"].default_value = (1.010, 1.015, 1.060, 1.0)
            node.inputs["Color Gamma"].default_value = (1.020, 1.000, 0.985, 1.0)
            node.inputs["Color Gain"].default_value = (1.050, 1.000, 0.915, 1.0)''',
'''            node.inputs["Color Lift"].default_value = (1.080, 1.070, 1.075, 1.0)
            node.inputs["Color Gamma"].default_value = (1.020, 1.000, 0.985, 1.0)
            node.inputs["Color Gain"].default_value = (1.055, 1.000, 0.920, 1.0)''')

# --- cloud cards: brighter right side, keep dark left, softer borders ---
rep('c("cl_right_mid", (0.70 * Wp, 0.20 * Hp, 1.02 * Wp, 0.62 * Hp), 26.0,\n      (0.55, 0.55, 0.52), 0.62, 2.2, 3.0, (0.5, 0.5), warm=(0.50, 0.43, 0.35))',
    'c("cl_right_mid", (0.70 * Wp, 0.20 * Hp, 1.02 * Wp, 0.62 * Hp), 26.0,\n      (0.68, 0.67, 0.63), 0.66, 2.2, 3.0, (0.5, 0.5), warm=(0.60, 0.52, 0.42))')
rep('c("cl_right_mid2", (0.74 * Wp, 0.34 * Hp, 1.01 * Wp, 0.76 * Hp), 20.0,\n      (0.62, 0.60, 0.55), 0.50, 2.8, 4.0, (0.48, 0.48), warm=(0.56, 0.47, 0.36))',
    'c("cl_right_mid2", (0.74 * Wp, 0.34 * Hp, 1.01 * Wp, 0.76 * Hp), 20.0,\n      (0.72, 0.70, 0.64), 0.55, 2.8, 4.0, (0.48, 0.48), warm=(0.64, 0.54, 0.42))')
rep('c("cl_right_low", (0.74 * Wp, 0.54 * Hp, 1.02 * Wp, 1.02 * Hp), 14.0,\n      (0.40, 0.35, 0.29), 0.70, 2.4, 5.0, (0.5, 0.5), warm=(0.48, 0.36, 0.25))',
    'c("cl_right_low", (0.74 * Wp, 0.54 * Hp, 1.02 * Wp, 1.02 * Hp), 14.0,\n      (0.50, 0.44, 0.36), 0.72, 2.4, 5.0, (0.5, 0.5), warm=(0.56, 0.42, 0.29))')
rep('c("cl_right_low2", (0.66 * Wp, 0.70 * Hp, 0.94 * Wp, 1.04 * Hp), 11.0,\n      (0.34, 0.29, 0.24), 0.65, 2.8, 6.0, (0.5, 0.5))',
    'c("cl_right_low2", (0.66 * Wp, 0.70 * Hp, 0.94 * Wp, 1.04 * Hp), 11.0,\n      (0.42, 0.36, 0.29), 0.66, 2.8, 6.0, (0.5, 0.5))')
rep('c("cl_left_mid", (-0.02 * Wp, 0.28 * Hp, 0.30 * Wp, 0.76 * Hp), 12.0,\n      (0.22, 0.18, 0.15), 0.55, 2.2, 7.0, (0.5, 0.5), warm=(0.28, 0.20, 0.12))',
    'c("cl_left_mid", (-0.02 * Wp, 0.28 * Hp, 0.30 * Wp, 0.76 * Hp), 12.0,\n      (0.28, 0.24, 0.20), 0.58, 2.2, 7.0, (0.5, 0.5), warm=(0.34, 0.25, 0.16))')
rep('c("cl_left_low", (-0.01 * Wp, 0.66 * Hp, 0.36 * Wp, 1.02 * Hp), 8.0,\n      (0.22, 0.18, 0.14), 0.70, 2.5, 8.0, (0.5, 0.5), warm=(0.26, 0.18, 0.10))',
    'c("cl_left_low", (-0.01 * Wp, 0.66 * Hp, 0.36 * Wp, 1.02 * Hp), 8.0,\n      (0.27, 0.22, 0.18), 0.70, 2.5, 8.0, (0.5, 0.5), warm=(0.30, 0.21, 0.13))')
rep('c("cl_sky_r", (0.72 * Wp, -0.04 * Hp, 1.02 * Wp, 0.30 * Hp), 42.0,\n      (0.46, 0.52, 0.50), 0.30, 2.8, 1.0, (0.5, 0.5))',
    'c("cl_sky_r", (0.72 * Wp, -0.04 * Hp, 1.02 * Wp, 0.30 * Hp), 42.0,\n      (0.55, 0.62, 0.60), 0.32, 2.8, 1.0, (0.5, 0.5))')

open(p, 'w', encoding='utf-8').write(s)
print('done')
