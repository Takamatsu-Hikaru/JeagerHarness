p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()
orig = s

def rep(a, b):
    global s
    if a not in s:
        print('MISS:', a.splitlines()[0][:90])
        return
    s = s.replace(a, b, 1)

# ---------- glow card alpha: opaque at centre, transparent at edges ----------
rep('''    ramp = nt.nodes.new("ShaderNodeValToRGB"); ramp.location = (460, 40)
    ramp.color_ramp.interpolation = 'EASE'
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
    ramp.color_ramp.elements[1].position = 1.25
    ramp.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(nsub.outputs[0], ramp.inputs["Fac"])
    mul = nt.nodes.new("ShaderNodeMath"); mul.operation = 'MULTIPLY'; mul.location = (600, 0)
    mul.inputs[1].default_value = 0.85
    nt.links.new(ramp.outputs["Color"], mul.inputs[0])''',
'''    ramp = nt.nodes.new("ShaderNodeValToRGB"); ramp.location = (460, 40)
    ramp.color_ramp.interpolation = 'EASE'
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (1, 1, 1, 1)
    ramp.color_ramp.elements[1].position = 0.92
    ramp.color_ramp.elements[1].color = (0, 0, 0, 1)
    nt.links.new(nsub.outputs[0], ramp.inputs["Fac"])
    mul = nt.nodes.new("ShaderNodeMath"); mul.operation = 'MULTIPLY'; mul.location = (600, 0)
    mul.inputs[1].default_value = 1.0
    nt.links.new(ramp.outputs["Color"], mul.inputs[0])''')

# smoother noise contribution
rep('    nadd.inputs[1].default_value = 1.6\n    nadd.inputs[2].default_value = 0.35',
    '    nadd.inputs[1].default_value = 1.15\n    nadd.inputs[2].default_value = 0.30')
# increase halo strengths a bit
rep('13.0, (1.0, 0.40, 0.13), 0.55, y_soft=0.55, seed=1.0))',
    '13.0, (1.0, 0.40, 0.13), 0.85, y_soft=0.55, seed=1.0))')
rep('11.4, (1.0, 0.52, 0.22), 1.0, y_soft=0.7, seed=2.0))',
    '11.4, (1.0, 0.52, 0.22), 1.7, y_soft=0.7, seed=2.0))')
rep('9.8, (1.0, 0.55, 0.25), 0.9, y_soft=0.7, seed=3.0))',
    '9.8, (1.0, 0.55, 0.25), 1.5, y_soft=0.7, seed=3.0))')
rep('5.2, (1.0, 0.62, 0.36), 0.30, y_soft=0.9, seed=4.0))',
    '5.2, (1.0, 0.62, 0.36), 0.55, y_soft=0.9, seed=4.0))')

# ---------- rim loop: open D (remove the bottom arc) ----------
rep('''    objs.append(curve_tube("pod_rim_loop", [world(p) for p in rim_pts], 0.115, M["rim2"],
                           cyclic=True, res=6))''',
'''    objs.append(curve_tube("pod_rim_loop", [world(p) for p in rim_pts[:14]], 0.115,
                           M["rim2"], cyclic=False, res=6))''')

# ---------- wall / machine materials ----------
s = s.replace('M["sky"] = None  # built with the sky card',
              'M["wall"] = sr.mat.paint("x05_wall", (0.30, 0.235, 0.175), rough=0.55, wear=0.35)\n'
              'M["machine"] = sr.mat.paint("x05_machine", (0.52, 0.50, 0.46), rough=0.5, wear=0.3)\n'
              'M["sky"] = None  # built with the sky card')
rep('(0.11, 0.155, 13.0), (0.02, 0.145, 13.6), (-0.03, 0.13, 14.0)], M["grey"]))',
    '(0.11, 0.155, 13.0), (0.02, 0.145, 13.6), (-0.03, 0.13, 14.0)], M["machine"]))')
rep('objs.append(screen_poly("left_wall", wall_pts, M["under2"]))',
    'objs.append(screen_poly("left_wall", wall_pts, M["wall"]))')
rep('objs.append(screen_bar("left_wall_edge", (0.229, 0.295, 11.55), (0.257, 1.02, 5.5),\n                       11.0, 0.30, M["rim2"]))',
    'objs.append(screen_bar("left_wall_edge", (0.228, 0.295, 11.4), (0.256, 1.02, 5.4),\n                       13.0, 0.30, M["rim2"]))')
# wall ribs brighter, seams dark between them
rep('objs.append(screen_bar(f"left_wall_rib_{i}", (x0, 0.40, 9.8), (x1, 1.0, 5.6),\n                               4.0, 0.12, M["grey"]))',
    'objs.append(screen_bar(f"left_wall_rib_{i}", (x0, 0.40, 9.8), (x1, 1.0, 5.6),\n                               4.0, 0.12, M["machine"]))')
rep('objs.append(screen_poly("left_machine_slot", [\n        (0.055, 0.025, 14.5), (0.105, 0.02, 14.2), (0.145, 0.055, 13.8),\n        (0.09, 0.075, 14.1)], M["soot"]))',
    'objs.append(screen_poly("left_machine_slot", [\n        (0.055, 0.025, 14.5), (0.105, 0.02, 14.2), (0.145, 0.055, 13.8),\n        (0.09, 0.075, 14.1)], M["soot"]))\n'
    '    for i, (x, y, w, h) in enumerate(((0.010, 0.030, 0.028, 0.020),\n'
    '                                      (0.020, 0.070, 0.020, 0.014),\n'
    '                                      (0.150, 0.085, 0.024, 0.016),\n'
    '                                      (0.175, 0.040, 0.018, 0.022))):\n'
    '        objs.append(screen_poly(f"left_machine_box_{i}", [\n'
    '            (x, y, 14.0), (x + w, y, 14.0), (x + w, y + h, 13.95),\n'
    '            (x, y + h, 13.95)], M["hull2"]))')

# ---------- lights ----------
rep('''    L = sr.light.point("fire_left", world((0.28, 0.46, 8.0)), 2400.0,
                       (1.0, 0.55, 0.30), radius=3.0)''',
'''    L = sr.light.point("fire_left", world((0.27, 0.46, 7.5)), 4200.0,
                       (1.0, 0.55, 0.30), radius=3.2)''')
rep('''    L = sr.light.point("fire_left_up", world((0.16, 0.22, 9.5)), 900.0,
                       (1.0, 0.62, 0.40), radius=2.5)''',
'''    L = sr.light.point("fire_left_up", world((0.16, 0.22, 9.0)), 2600.0,
                       (1.0, 0.62, 0.40), radius=2.8)''')

# ---------- sky patch bigger + stronger ----------
rep('em.inputs["Strength"].default_value = 1.05', 'em.inputs["Strength"].default_value = 1.55')
rep("[(0.680 * 1280, 0.0), (1280, 0.0),\n                          (1280, 0.255 * 564), (0.680 * 1280, 0.255 * 564)],",
    "[(0.680 * 1280, -20.0), (1300.0, -20.0),\n                          (1300.0, 0.255 * 564), (0.680 * 1280, 0.255 * 564)],")

# ---------- smoke positions ----------
rep('vol("smoke_pale_right", (0.86, 0.45), 16.0, (10, 7, 8), 0.30, (0.72, 0.70, 0.64),\n        ns=0.95, ms=0.55, seed=11)',
    'vol("smoke_pale_right", (0.86, 0.47), 16.0, (8, 6, 5), 0.30, (0.72, 0.70, 0.64),\n        ns=0.95, ms=0.55, seed=11)')
rep('vol("smoke_pale_right2", (0.82, 0.30), 21.0, (9, 5, 6), 0.20, (0.66, 0.65, 0.60),\n        ns=1.05, ms=0.55, seed=12)',
    'vol("smoke_pale_right2", (0.86, 0.34), 21.0, (7, 4, 3.5), 0.20, (0.66, 0.65, 0.60),\n        ns=1.05, ms=0.55, seed=12)')
rep('vol("smoke_right_low", (0.90, 0.72), 11.5, (7, 6, 6), 0.34, (0.40, 0.32, 0.27),',
    'vol("smoke_right_low", (0.90, 0.70), 11.5, (6, 4, 4), 0.34, (0.40, 0.32, 0.27),')
rep('vol("smoke_left_mid", (0.16, 0.46), 12.0, (7, 6, 7), 0.16, (0.72, 0.50, 0.36),',
    'vol("smoke_left_mid", (0.14, 0.52), 12.0, (6, 4, 4.5), 0.18, (0.72, 0.50, 0.36),')
rep('vol("smoke_left_low", (0.10, 0.82), 8.0, (8, 6, 6), 0.32, (0.30, 0.20, 0.14),',
    'vol("smoke_left_low", (0.10, 0.82), 8.0, (7, 5, 4.5), 0.34, (0.30, 0.20, 0.14),')

# ---------- flames slightly wider / brighter core ----------
rep('("far", Mw, FLAME_DIR_FAR, 0.40, FLAME_LEN + 1.5, 8.5),',
    '("far", Mw, FLAME_DIR_FAR, 0.45, FLAME_LEN + 1.5, 9.5),')
rep('("near", Mn, FLAME_DIR_NEAR, 0.36, FLAME_LEN, 7.5),',
    '("near", Mn, FLAME_DIR_NEAR, 0.40, FLAME_LEN, 8.5),')

# ---------- strut more prominent ----------
rep('objs.append(beam("pod_strut", (0.600, 0.165, 11.35), (0.447, 0.558, 8.70),\n                     0.11, 0.16, M["rim2"]))',
    'objs.append(beam("pod_strut", (0.600, 0.165, 11.20), (0.447, 0.558, 8.55),\n                     0.16, 0.20, M["rim2"]))')

open(p, 'w', encoding='utf-8').write(s)
print('patched4, changed:', s != orig)
