p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()
orig = s

def rep(a, b):
    global s
    if a not in s:
        print('MISS:', a.splitlines()[0][:90])
        return
    s = s.replace(a, b, 1)

# halo strengths / sizes
rep('cards.append(glow_card("halo_back", [(0.24 * W, 0.02 * H), (0.68 * W, 0.02 * H),\n                                         (0.70 * W, 0.95 * H), (0.22 * W, 0.95 * H)],\n                           13.0, (1.0, 0.40, 0.13), 0.85, y_soft=0.55, seed=1.0))',
    'cards.append(glow_card("halo_back", [(0.28 * W, 0.04 * H), (0.64 * W, 0.04 * H),\n                                         (0.66 * W, 0.92 * H), (0.26 * W, 0.92 * H)],\n                           13.0, (1.0, 0.36, 0.11), 0.30, y_soft=0.55, seed=1.0))')
rep('cards.append(glow_card("halo_far", [(0.40 * W, 0.10 * H), (0.60 * W, 0.10 * H),\n                                        (0.62 * W, 0.90 * H), (0.38 * W, 0.90 * H)],\n                           11.4, (1.0, 0.52, 0.22), 1.7, y_soft=0.7, seed=2.0))',
    'cards.append(glow_card("halo_far", [(0.43 * W, 0.10 * H), (0.59 * W, 0.10 * H),\n                                        (0.60 * W, 0.88 * H), (0.42 * W, 0.88 * H)],\n                           11.4, (1.0, 0.50, 0.20), 0.55, y_soft=0.8, seed=2.0))')
rep('cards.append(glow_card("halo_near", [(0.28 * W, 0.25 * H), (0.46 * W, 0.25 * H),\n                                         (0.48 * W, 0.98 * H), (0.26 * W, 0.98 * H)],\n                           9.8, (1.0, 0.55, 0.25), 1.5, y_soft=0.7, seed=3.0))',
    'cards.append(glow_card("halo_near", [(0.30 * W, 0.26 * H), (0.45 * W, 0.26 * H),\n                                         (0.47 * W, 0.96 * H), (0.28 * W, 0.96 * H)],\n                           9.8, (1.0, 0.52, 0.22), 0.45, y_soft=0.8, seed=3.0))')
rep('cards.append(glow_card("halo_front", [(0.20 * W, 0.30 * H), (0.68 * W, 0.30 * H),\n                                          (0.72 * W, 1.05 * H), (0.16 * W, 1.05 * H)],\n                           5.2, (1.0, 0.62, 0.36), 0.55, y_soft=0.9, seed=4.0))',
    'cards.append(glow_card("halo_front", [(0.24 * W, 0.40 * H), (0.66 * W, 0.40 * H),\n                                          (0.70 * W, 1.06 * H), (0.20 * W, 1.06 * H)],\n                           5.2, (1.0, 0.62, 0.36), 0.12, y_soft=0.95, seed=4.0))')

# plumes brighter
rep('("far", Mw, FLAME_DIR_FAR, 0.45, FLAME_LEN + 1.5, 9.5),',
    '("far", Mw, FLAME_DIR_FAR, 0.45, FLAME_LEN + 1.5, 13.0),')
rep('("near", Mn, FLAME_DIR_NEAR, 0.40, FLAME_LEN, 8.5),',
    '("near", Mn, FLAME_DIR_NEAR, 0.40, FLAME_LEN, 11.0),')
rep('("far_b", Mw + Vector((0.55, 0.25, 0.25)), FLAME_DIR_FAR, 0.24, FLAME_LEN - 2.0, 4.0),',
    '("far_b", Mw + Vector((0.55, 0.25, 0.25)), FLAME_DIR_FAR, 0.24, FLAME_LEN - 2.0, 5.5),')
rep('("near_b", Mn + Vector((-0.5, 0.2, -0.1)), FLAME_DIR_NEAR, 0.22, FLAME_LEN - 2.5, 3.5)):',
    '("near_b", Mn + Vector((-0.5, 0.2, -0.1)), FLAME_DIR_NEAR, 0.22, FLAME_LEN - 2.5, 5.0)):')
rep('FLAME_LEN + 1.0, 0.50, (1.0, 0.38, 0.16), 5.5, 63)',
    'FLAME_LEN + 1.0, 0.50, (1.0, 0.38, 0.16), 7.0, 63)')

# nozzle glows bigger
rep('disc2 = _disc_at(f"noz_glow_{nm}", R * 0.58, M0 - axis * 0.03, axis, glow_mat)',
    'disc2 = _disc_at(f"noz_glow_{nm}", R * 0.78, M0 - axis * 0.03, axis, glow_mat)')
rep('disc3 = _disc_at(f"noz_core_{nm}", R * 0.30, M0 - axis * 0.035, axis, M["hot2"])',
    'disc3 = _disc_at(f"noz_core_{nm}", R * 0.42, M0 - axis * 0.035, axis, M["hot2"])')

# rim loop closed again; bottom arc deeper (behind the flames)
rep('rim_pts = [(0.285, 0.315, 11.35), (0.272, 0.235, 11.45), (0.278, 0.160, 11.60),',
    'rim_pts = [(0.285, 0.315, 11.90), (0.272, 0.235, 11.60), (0.278, 0.160, 11.70),')
rep('(0.663, 0.232, 11.50), (0.635, 0.280, 11.42), (0.590, 0.310, 11.35),\n               (0.535, 0.326, 11.30), (0.475, 0.332, 11.28), (0.415, 0.330, 11.30),\n               (0.358, 0.322, 11.32), (0.310, 0.320, 11.33)]',
    '(0.663, 0.232, 11.70), (0.635, 0.280, 11.95), (0.590, 0.310, 12.05),\n               (0.535, 0.326, 12.10), (0.475, 0.332, 12.10), (0.415, 0.330, 12.05),\n               (0.358, 0.322, 11.98), (0.310, 0.320, 11.94)]')
rep('objs.append(curve_tube("pod_rim_loop", [world(p) for p in rim_pts[:14]], 0.115,\n                           M["rim2"], cyclic=False, res=6))',
    'objs.append(curve_tube("pod_rim_loop", [world(p) for p in rim_pts], 0.115,\n                           M["rim2"], cyclic=True, res=6))')

# sky patch stronger
rep('em.inputs["Strength"].default_value = 1.55', 'em.inputs["Strength"].default_value = 2.2')
rep('(1300.0, 0.255 * 564), (0.680 * 1280, 0.255 * 564)],',
    '(1300.0, 0.30 * 564), (0.680 * 1280, 0.30 * 564)],')

# right smoke lighter / more self-lit
rep('ns=0.95, ms=0.55, seed=11)', 'ns=0.95, ms=0.75, seed=11)')
rep('ns=1.05, ms=0.55, seed=12)', 'ns=1.05, ms=0.70, seed=12)')
rep('vol("smoke_right_low", (0.90, 0.70), 11.5, (6, 4, 4), 0.34, (0.40, 0.32, 0.27),\n        ns=1.2, ms=0.35, seed=13)',
    'vol("smoke_right_low", (0.90, 0.70), 11.5, (6, 4, 4), 0.26, (0.45, 0.38, 0.32),\n        ns=1.2, ms=0.45, seed=13)')

open(p, 'w', encoding='utf-8').write(s)
print('patched5, changed:', s != orig)
