p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()
orig = s

def rep(a, b):
    global s
    if a not in s:
        print('MISS:', a.splitlines()[0][:90])
        return
    s = s.replace(a, b, 1)

# ---- darker pod plate / bells ----
rep('M["under"] = sr.mat.paint("x05_under_dark", (0.075, 0.052, 0.032), rough=0.75, wear=0.45)',
    'M["under"] = sr.mat.paint("x05_under_dark", (0.042, 0.029, 0.018), rough=0.78, wear=0.45)')
rep('M["under2"] = sr.mat.paint("x05_under_mid", (0.115, 0.078, 0.048), rough=0.70, wear=0.4)',
    'M["under2"] = sr.mat.paint("x05_under_mid", (0.070, 0.048, 0.030), rough=0.72, wear=0.4)')
rep('M["bell"] = sr.mat.paint("x05_bell_paint", (0.085, 0.070, 0.058), rough=0.55, wear=0.6)',
    'M["bell"] = sr.mat.paint("x05_bell_paint", (0.045, 0.038, 0.032), rough=0.58, wear=0.6)')
rep('M["rim2"] = sr.mat.paint("x05_rim_cream2", (0.44, 0.41, 0.36), rough=0.40, wear=0.3)',
    'M["rim2"] = sr.mat.paint("x05_rim_cream2", (0.50, 0.47, 0.42), rough=0.40, wear=0.3)')
rep('M["rim"] = sr.mat.paint("x05_rim_cream", (0.34, 0.31, 0.27), rough=0.45, wear=0.45)',
    'M["rim"] = sr.mat.paint("x05_rim_cream", (0.38, 0.35, 0.30), rough=0.45, wear=0.45)')

# ---- thinner rim tube ----
rep('0.115,\n                           M["rim2"], cyclic=True, res=6))',
    '0.085,\n                           M["rim2"], cyclic=True, res=6))')

# ---- bells: smaller hot area, darker rim, more scallops visible ----
rep('objs.append(_disc_at(f"noz_mouth_{nm}", R * 1.00, M0 - axis * 0.04, axis, M["bell"]))',
    'objs.append(_disc_at(f"noz_mouth_{nm}", R * 1.00, M0 - axis * 0.04, axis, M["bell"]))')
rep('ring = _ring_at(f"noz_lip_{nm}", R * 1.02, R * 0.085, M0 - axis * 0.02, axis, M["grey"])',
    'ring = _ring_at(f"noz_lip_{nm}", R * 1.01, R * 0.075, M0 - axis * 0.02, axis, M["bell_mouth"])')
rep('disc = _disc_at(f"noz_dark_{nm}", R * 0.86, M0 - axis * 0.07, axis, M["bell_mouth"])',
    'disc = _disc_at(f"noz_dark_{nm}", R * 0.92, M0 - axis * 0.07, axis, M["bell_mouth"])')
rep('disc2 = _disc_at(f"noz_glow_{nm}", R * 0.78, M0 - axis * 0.03, axis, glow_mat)',
    'disc2 = _disc_at(f"noz_glow_{nm}", R * 0.55, M0 - axis * 0.03, axis, glow_mat)')
rep('disc3 = _disc_at(f"noz_core_{nm}", R * 0.42, M0 - axis * 0.035, axis, M["hot2"])',
    'disc3 = _disc_at(f"noz_core_{nm}", R * 0.30, M0 - axis * 0.035, axis, M["hot2"])')
rep('        bmesh.ops.scale(bm, vec=(R * 0.11, R * 0.030, R * 0.055), verts=bm.verts)',
    '        bmesh.ops.scale(bm, vec=(R * 0.13, R * 0.034, R * 0.050), verts=bm.verts)')
rep('        petal.materials.append(M["grey"])', '        petal.materials.append(M["rim2"])')

# ---- strut thinner/darker ----
rep('objs.append(beam("pod_strut", (0.600, 0.165, 11.20), (0.447, 0.558, 8.55),\n                     0.16, 0.20, M["rim2"]))',
    'objs.append(beam("pod_strut", (0.600, 0.165, 11.20), (0.447, 0.558, 8.55),\n                     0.07, 0.12, M["rim2"]))')

# ---- fire sheets: narrow at the mouth, start at the mouth ----
rep('[(0.445 * W, 0.11 * H), (0.560 * W, 0.11 * H),\n                               (0.620 * W, 1.04 * H), (0.385 * W, 1.04 * H)],\n                              11.7, (1.0, 0.38, 0.11), 3.6, 0.17, 0.36, seed=2.1))',
    '[(0.465 * W, 0.145 * H), (0.550 * W, 0.145 * H),\n                               (0.620 * W, 1.04 * H), (0.385 * W, 1.04 * H)],\n                              11.7, (1.0, 0.38, 0.11), 4.2, 0.075, 0.36, seed=2.1))')
rep('[(0.470 * W, 0.11 * H), (0.545 * W, 0.11 * H),\n                               (0.575 * W, 1.04 * H), (0.435 * W, 1.04 * H)],\n                              11.3, (1.0, 0.55, 0.28), 1.9, 0.10, 0.20, seed=4.4))',
    '[(0.483 * W, 0.145 * H), (0.535 * W, 0.145 * H),\n                               (0.575 * W, 1.04 * H), (0.435 * W, 1.04 * H)],\n                              11.3, (1.0, 0.55, 0.28), 2.4, 0.045, 0.20, seed=4.4))')
rep('[(0.330 * W, 0.27 * H), (0.430 * W, 0.27 * H),\n                               (0.475 * W, 1.04 * H), (0.280 * W, 1.04 * H)],\n                              10.1, (1.0, 0.38, 0.11), 3.2, 0.15, 0.33, seed=6.7))',
    '[(0.345 * W, 0.315 * H), (0.425 * W, 0.315 * H),\n                               (0.475 * W, 1.04 * H), (0.280 * W, 1.04 * H)],\n                              10.1, (1.0, 0.38, 0.11), 3.8, 0.070, 0.33, seed=6.7))')
rep('[(0.350 * W, 0.27 * H), (0.420 * W, 0.27 * H),\n                               (0.445 * W, 1.04 * H), (0.325 * W, 1.04 * H)],\n                              9.8, (1.0, 0.55, 0.28), 1.7, 0.09, 0.18, seed=8.2))',
    '[(0.362 * W, 0.315 * H), (0.412 * W, 0.315 * H),\n                               (0.445 * W, 1.04 * H), (0.325 * W, 1.04 * H)],\n                              9.8, (1.0, 0.55, 0.28), 2.2, 0.042, 0.18, seed=8.2))')

# ---- halos: deeper orange, less milky ----
rep('13.0, (1.0, 0.36, 0.11), 0.30, y_soft=0.55, seed=1.0))',
    '13.0, (1.0, 0.33, 0.08), 0.22, y_soft=0.55, seed=1.0))')
rep('11.4, (1.0, 0.50, 0.20), 0.32, y_soft=0.8, seed=2.0))',
    '11.4, (1.0, 0.45, 0.15), 0.30, y_soft=0.8, seed=2.0))')
rep('9.8, (1.0, 0.52, 0.22), 0.28, y_soft=0.8, seed=3.0))',
    '9.8, (1.0, 0.48, 0.18), 0.26, y_soft=0.8, seed=3.0))')
rep('5.2, (1.0, 0.62, 0.36), 0.12, y_soft=0.95, seed=4.0))',
    '5.2, (1.0, 0.55, 0.28), 0.08, y_soft=0.95, seed=4.0))')

# ---- fire lights lower so the pod stays dark ----
rep('L = sr.light.point("fire_pod_fill", tuple(p), 1300.0, (1.0, 0.60, 0.38), radius=3.0)',
    'L = sr.light.point("fire_pod_fill", tuple(p), 700.0, (1.0, 0.60, 0.38), radius=3.0)')

# ---- wall: warmer/darker, ribs alternating ----
rep('objs.append(screen_bar(f"left_wall_rib_{i}", (x0, 0.40, 9.8), (x1, 1.0, 5.6),\n                               3.0, 0.12, M["soot"]))',
    '''mat_rib = M["machine"] if i % 2 == 0 else M["soot"]
        objs.append(screen_bar(f"left_wall_rib_{i}", (x0, 0.40, 9.8), (x1, 1.0, 5.6),
                               4.0 if i % 2 == 0 else 2.5, 0.12, mat_rib))''')

# ---- darker shadows in the grade ----
rep('node.inputs["Color Lift"].default_value = (0.96, 0.97, 1.00, 1.0)',
    'node.inputs["Color Lift"].default_value = (0.91, 0.93, 0.97, 1.0)')

open(p, 'w', encoding='utf-8').write(s)
print('patched10, changed:', s != orig)
