p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()
orig = s

def rep(a, b):
    global s
    if a not in s:
        print('MISS:', a.splitlines()[0][:90])
        return
    s = s.replace(a, b, 1)

# ---------- tone ----------
rep("EXPOSURE = -0.25", "EXPOSURE = -0.55")
rep("GLOW = 0.95", "GLOW = 0.80")
rep("SATURATION = 1.05", "SATURATION = 1.12")
rep("FIRE_P0, FIRE_P1 = 1400.0, 4200.0", "FIRE_P0, FIRE_P1 = 900.0, 2600.0")

# ---------- materials ----------
rep('M["grey"] = sr.mat.paint("x05_lit_grey", (0.42, 0.40, 0.37), rough=0.55, wear=0.35)',
    'M["grey"] = sr.mat.paint("x05_lit_grey", (0.30, 0.28, 0.255), rough=0.58, wear=0.35)')
rep('M["under"] = sr.mat.paint("x05_under_dark", (0.135, 0.095, 0.062), rough=0.72, wear=0.45)',
    'M["under"] = sr.mat.paint("x05_under_dark", (0.075, 0.052, 0.032), rough=0.75, wear=0.45)')
rep('M["under2"] = sr.mat.paint("x05_under_mid", (0.22, 0.155, 0.10), rough=0.68, wear=0.4)',
    'M["under2"] = sr.mat.paint("x05_under_mid", (0.115, 0.078, 0.048), rough=0.70, wear=0.4)')
rep('M["rim"] = sr.mat.paint("x05_rim_cream", (0.60, 0.56, 0.50), rough=0.42, wear=0.45)',
    'M["rim"] = sr.mat.paint("x05_rim_cream", (0.34, 0.31, 0.27), rough=0.45, wear=0.45)')
rep('M["rim2"] = sr.mat.paint("x05_rim_cream2", (0.70, 0.67, 0.61), rough=0.35, wear=0.3)',
    'M["rim2"] = sr.mat.paint("x05_rim_cream2", (0.44, 0.41, 0.36), rough=0.40, wear=0.3)')
rep('M["bell"] = sr.mat.paint("x05_bell_paint", (0.30, 0.27, 0.24), rough=0.48, wear=0.6)',
    'M["bell"] = sr.mat.paint("x05_bell_paint", (0.085, 0.070, 0.058), rough=0.55, wear=0.6)')
rep('M["hot"] = sr.mat.emit("x05_nozzle_hot", (1.0, 0.72, 0.50), 14.0)',
    'M["hot"] = sr.mat.emit("x05_nozzle_hot", (1.0, 0.66, 0.42), 6.0)')
rep('M["hot2"] = sr.mat.emit("x05_nozzle_white", (1.0, 0.90, 0.80), 26.0)',
    'M["hot2"] = sr.mat.emit("x05_nozzle_white", (1.0, 0.82, 0.66), 12.0)')
rep('M["dark"] = sr.mat.metal_dark("x05_metal_dark", rough=0.5)',
    'M["dark"] = sr.mat.paint("x05_dark_paint", (0.045, 0.038, 0.032), rough=0.6, wear=0.3)')
rep('M["metal"] = sr.mat.metal_bright("x05_metal_bright", rough=0.30)',
    'M["metal"] = sr.mat.paint("x05_metal_warm", (0.22, 0.20, 0.18), rough=0.35, wear=0.2)')

# ---------- pod ----------
rep('objs.append(curve_tube("pod_rim_loop", [world(p) for p in rim_pts], 0.085, M["rim"],\n                           cyclic=True, res=6))',
    'objs.append(curve_tube("pod_rim_loop", [world(p) for p in rim_pts], 0.115, M["rim2"],\n                           cyclic=True, res=6))')
rep('BELL_LEN = 1.25', 'BELL_LEN = 0.55')
rep('objs.append(beam("pod_strut", (0.600, 0.165, 11.45), (0.447, 0.558, 8.75),\n                     0.20, 0.22, M["rim2"]))',
    'objs.append(beam("pod_strut", (0.600, 0.165, 11.35), (0.447, 0.558, 8.70),\n                     0.11, 0.16, M["rim2"]))')
# petals smaller and darker
rep('        bmesh.ops.scale(bm, vec=(R * 0.20, R * 0.055, R * 0.075), verts=bm.verts)',
    '        bmesh.ops.scale(bm, vec=(R * 0.11, R * 0.030, R * 0.055), verts=bm.verts)')
rep('        petal.materials.append(M["rim"])', '        petal.materials.append(M["grey"])')

# ---------- flames ----------
rep('''    for nm, mouth, direction, radius, length, strength in (
            ("far", Mw, FLAME_DIR_FAR, 0.34, FLAME_LEN + 1.5, 26.0),
            ("near", Mn, FLAME_DIR_NEAR, 0.30, FLAME_LEN, 22.0),
            # offset tongues for ragged silhouette
            ("far_b", Mw + Vector((0.55, 0.25, 0.25)), FLAME_DIR_FAR, 0.20, FLAME_LEN - 2.0, 12.0),
            ("near_b", Mn + Vector((-0.5, 0.2, -0.1)), FLAME_DIR_NEAR, 0.18, FLAME_LEN - 2.5, 10.0)):''',
    '''    for nm, mouth, direction, radius, length, strength in (
            ("far", Mw, FLAME_DIR_FAR, 0.62, FLAME_LEN + 1.5, 8.5),
            ("near", Mn, FLAME_DIR_NEAR, 0.55, FLAME_LEN, 7.5),
            # offset tongues for ragged silhouette
            ("far_b", Mw + Vector((0.55, 0.25, 0.25)), FLAME_DIR_FAR, 0.34, FLAME_LEN - 2.0, 4.0),
            ("near_b", Mn + Vector((-0.5, 0.2, -0.1)), FLAME_DIR_NEAR, 0.32, FLAME_LEN - 2.5, 3.5)):''')
rep('    central = sr.fx.plume("flame_merge", tuple(mid), (-0.10, 0.30, -0.95),\n                          FLAME_LEN + 1.0, 0.55, (1.0, 0.38, 0.16), 16.0, 63)',
    '    central = sr.fx.plume("flame_merge", tuple(mid), (-0.10, 0.30, -0.95),\n                          FLAME_LEN + 1.0, 0.80, (1.0, 0.38, 0.16), 5.5, 63)')

# ---------- lights ----------
rep('        p = world((spec["c"][0], spec["c"][1] + 0.06, spec["depth"] - 0.3))\n        L = sr.light.point(f"fire_noz_{nm}", tuple(p), FIRE_P0 * power,\n                           (1.0, 0.60, 0.36), radius=2.2)',
    '        p = world((spec["c"][0], spec["c"][1] + 0.06, spec["depth"] - 0.3))\n        L = sr.light.point(f"fire_noz_{nm}", tuple(p), FIRE_P0 * power,\n                           (1.0, 0.55, 0.30), radius=2.2)')
rep('L = sr.light.point("fire_mid", tuple(p), 5000.0, (1.0, 0.55, 0.30), radius=4.5)',
    'L = sr.light.point("fire_mid", tuple(p), 3200.0, (1.0, 0.52, 0.28), radius=4.5)')
rep('    L.data.energy = 13000.0', '    L.data.energy = 8200.0')
rep('L = sr.light.point("fire_pod_fill", tuple(p), 2200.0, (1.0, 0.62, 0.40), radius=3.0)',
    'L = sr.light.point("fire_pod_fill", tuple(p), 1300.0, (1.0, 0.60, 0.38), radius=3.0)')

# ---------- smoke ----------
rep('vol("smoke_pale_right", (0.84, 0.36), 17.0, (10, 8, 8), 0.22, (0.86, 0.75, 0.64),',
    'vol("smoke_pale_right", (0.86, 0.45), 16.0, (10, 7, 8), 0.30, (0.72, 0.70, 0.64),')
rep('vol("smoke_pale_right2", (0.80, 0.55), 14.0, (8, 6, 6), 0.14, (0.92, 0.82, 0.70),',
    'vol("smoke_pale_right2", (0.82, 0.30), 21.0, (9, 5, 6), 0.20, (0.66, 0.65, 0.60),')
rep('vol("smoke_right_low", (0.90, 0.72), 11.5, (7, 6, 6), 0.26, (0.52, 0.41, 0.34),',
    'vol("smoke_right_low", (0.90, 0.72), 11.5, (7, 6, 6), 0.34, (0.40, 0.32, 0.27),')
rep('vol("smoke_left_low", (0.10, 0.82), 8.0, (8, 6, 6), 0.22, (0.42, 0.29, 0.20),',
    'vol("smoke_left_low", (0.10, 0.82), 8.0, (8, 6, 6), 0.32, (0.30, 0.20, 0.14),')

# ---------- backdrop ----------
rep('    em.inputs["Strength"].default_value = 0.55', '    em.inputs["Strength"].default_value = 0.32')
rep('''    ramp.color_ramp.elements[0].position = 0.05
    ramp.color_ramp.elements[0].color = (0.060, 0.038, 0.026, 1)
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = (0.62, 0.50, 0.42, 1)
    mid = ramp.color_ramp.elements.new(0.45)
    mid.color = (0.86, 0.58, 0.38, 1)''',
'''    ramp.color_ramp.elements[0].position = 0.05
    ramp.color_ramp.elements[0].color = (0.030, 0.019, 0.012, 1)
    ramp.color_ramp.elements[1].position = 0.90
    ramp.color_ramp.elements[1].color = (0.52, 0.48, 0.42, 1)
    mid = ramp.color_ramp.elements.new(0.45)
    mid.color = (0.72, 0.44, 0.26, 1)''')
rep('    for f_, col0 in ((F0, (0.070, 0.045, 0.030, 1)), (F1, (0.105, 0.062, 0.036, 1))):',
    '    for f_, col0 in ((F0, (0.034, 0.021, 0.013, 1)), (F1, (0.055, 0.032, 0.018, 1))):')

# ---------- sky bigger ----------
rep('[(0.705 * 1280, 0.0), (1280, 0.0),\n                          (1280, 0.235 * 564), (0.705 * 1280, 0.235 * 564)],',
    '[(0.680 * 1280, 0.0), (1280, 0.0),\n                          (1280, 0.255 * 564), (0.680 * 1280, 0.255 * 564)],')

# ---------- left structure ----------
rep('(0.11, 0.155, 13.0), (0.02, 0.145, 13.6), (-0.03, 0.13, 14.0)], M["grey"]))',
    '(0.11, 0.155, 13.0), (0.02, 0.145, 13.6), (-0.03, 0.13, 14.0)], M["grey"]))')
rep('objs.append(beam("left_arm", (-0.03, 0.192, 13.2), (0.232, 0.246, 11.6),\n                     0.30, 0.42, M["hull"]))',
    'objs.append(beam("left_arm", (-0.03, 0.196, 13.2), (0.232, 0.246, 11.6),\n                     0.22, 0.30, M["grey"]))')
rep('objs.append(beam("left_arm_low", (-0.03, 0.262, 13.0), (0.196, 0.292, 11.8),\n                     0.18, 0.24, M["hull2"]))',
    'objs.append(beam("left_arm_low", (-0.03, 0.262, 13.0), (0.196, 0.292, 11.8),\n                     0.14, 0.18, M["grey"]))')
rep('objs.append(screen_bar("left_wall_edge", (0.228, 0.295, 11.55), (0.258, 1.02, 5.5),\n                       16.0, 0.30, M["metal"]))',
    'objs.append(screen_bar("left_wall_edge", (0.229, 0.295, 11.55), (0.257, 1.02, 5.5),\n                       11.0, 0.30, M["rim2"]))')
# wall material darker
rep('objs.append(screen_poly("left_wall", wall_pts, M["grey"]))',
    'objs.append(screen_poly("left_wall", wall_pts, M["under2"]))')
rep('objs.append(screen_bar(f"left_wall_rib_{i}", (x0, 0.40, 9.8), (x1, 1.0, 5.6),\n                               5.0, 0.12, M["hull2"]))',
    'objs.append(screen_bar(f"left_wall_rib_{i}", (x0, 0.40, 9.8), (x1, 1.0, 5.6),\n                               4.0, 0.12, M["grey"]))')

# ---------- right ----------
rep('objs.append(_disc_at("right_pivot", 0.44, world((0.905, 0.208, 13.5)),\n                         Vector((0.94, 0.20, 0.28)).normalized(), M["grey"], 32))',
    'objs.append(_disc_at("right_pivot", 0.44, world((0.905, 0.208, 13.5)),\n                         Vector((0.94, 0.20, 0.28)).normalized(), M["rim"], 32))')
rep('objs.append(_tube_obj("right_low_pipe", p0, p1, 0.30, M["grey"], 22))',
    'objs.append(_tube_obj("right_low_pipe", p0, p1, 0.30, M["under2"], 22))')
rep('    for i, t in enumerate((0.22, 0.52, 0.80)):\n        c = p0.lerp(p1, t)\n        objs.append(_disc_at(f"right_low_clamp_{i}", 0.38, c,\n                             (p1 - p0).normalized(), M["grey"], 18))',
    '    for i, t in enumerate((0.45,)):\n        c = p0.lerp(p1, t)\n        objs.append(_disc_at(f"right_low_clamp_{i}", 0.34, c,\n                             (p1 - p0).normalized(), M["grey"], 18))')

open(p, 'w', encoding='utf-8').write(s)
print('patched2, changed:', s != orig)
