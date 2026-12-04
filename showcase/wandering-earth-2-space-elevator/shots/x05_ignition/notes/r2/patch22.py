p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()


def rep(a, b):
    global s
    if a not in s:
        print('MISS:', a[:100])
        return
    s = s.replace(a, b, 1)


# ------------------------------------------------------------------ fire sheets: narrow tops
rep('''    far_body = flame_sheet("flame_body_far",
                           [(0.458 * W, 0.185 * H), (0.556 * W, 0.185 * H),
                            (0.612 * W, 1.06 * H), (0.398 * W, 1.06 * H)],
                           11.35, (1.0, 0.42, 0.13), 1.9, seed=2.1, streak=8.0)
    far_core = flame_sheet("flame_core_far",
                           [(0.478 * W, 0.180 * H), (0.532 * W, 0.180 * H),
                            (0.560 * W, 1.06 * H), (0.432 * W, 1.06 * H)],
                           11.15, (1.0, 0.72, 0.46), 2.7, seed=4.4, streak=11.0)
    # near (lower-left) column
    near_body = flame_sheet("flame_body_near",
                            [(0.344 * W, 0.340 * H), (0.438 * W, 0.340 * H),
                             (0.492 * W, 1.06 * H), (0.282 * W, 1.06 * H)],
                            10.15, (1.0, 0.42, 0.13), 1.7, seed=6.7, streak=8.5)
    near_core = flame_sheet("flame_core_near",
                            [(0.368 * W, 0.340 * H), (0.416 * W, 0.340 * H),
                             (0.444 * W, 1.06 * H), (0.326 * W, 1.06 * H)],
                            9.95, (1.0, 0.72, 0.46), 2.5, seed=8.2, streak=11.0)''',
'''    far_body = flame_sheet("flame_body_far",
                           [(0.468 * W, 0.195 * H), (0.536 * W, 0.195 * H),
                            (0.540 * W, 1.06 * H), (0.398 * W, 1.06 * H)],
                           11.35, (1.0, 0.36, 0.09), 1.35, seed=2.1, streak=8.0)
    far_core = flame_sheet("flame_core_far",
                           [(0.483 * W, 0.190 * H), (0.521 * W, 0.190 * H),
                            (0.489 * W, 1.06 * H), (0.435 * W, 1.06 * H)],
                           11.15, (1.0, 0.70, 0.42), 2.2, seed=4.4, streak=11.0)
    # near (lower-left) column
    near_body = flame_sheet("flame_body_near",
                            [(0.362 * W, 0.352 * H), (0.424 * W, 0.352 * H),
                             (0.440 * W, 1.06 * H), (0.310 * W, 1.06 * H)],
                            10.15, (1.0, 0.36, 0.09), 1.25, seed=6.7, streak=8.5)
    near_core = flame_sheet("flame_core_near",
                            [(0.375 * W, 0.352 * H), (0.411 * W, 0.352 * H),
                             (0.395 * W, 1.06 * H), (0.345 * W, 1.06 * H)],
                            9.95, (1.0, 0.70, 0.42), 2.0, seed=8.2, streak=11.0)''')
rep('''            ("flame_fill_far", [(0.430 * W, 0.19 * H), (0.590 * W, 0.19 * H),
                                (0.640 * W, 1.06 * H), (0.372 * W, 1.06 * H)],
             11.6, (1.0, 0.38, 0.11), 0.75, 11.3, 6.0),
            ("flame_fill_near", [(0.318 * W, 0.35 * H), (0.462 * W, 0.35 * H),
                                 (0.512 * W, 1.06 * H), (0.258 * W, 1.06 * H)],
             10.4, (1.0, 0.38, 0.11), 0.65, 12.9, 6.0))):''',
'''            ("flame_fill_far", [(0.448 * W, 0.20 * H), (0.568 * W, 0.20 * H),
                                (0.600 * W, 1.06 * H), (0.360 * W, 1.06 * H)],
             11.6, (1.0, 0.34, 0.08), 0.32, 11.3, 6.0),
            ("flame_fill_near", [(0.338 * W, 0.36 * H), (0.452 * W, 0.36 * H),
                                 (0.478 * W, 1.06 * H), (0.276 * W, 1.06 * H)],
             10.4, (1.0, 0.34, 0.08), 0.28, 12.9, 6.0))):''')
# plumes narrower, lower strength
rep('("far", Mw, FLAME_DIR_FAR, 0.60, FLAME_LEN + 1.0, 6.5),',
    '("far", Mw, FLAME_DIR_FAR, 0.42, FLAME_LEN + 1.0, 3.2),')
rep('("near", Mn, FLAME_DIR_NEAR, 0.52, FLAME_LEN, 5.5),',
    '("near", Mn, FLAME_DIR_NEAR, 0.38, FLAME_LEN, 2.8),')
rep('("far_b", Mw + Vector((0.45, 0.25, 0.20)), FLAME_DIR_FAR, 0.32, FLAME_LEN - 3.0, 2.8),',
    '("far_b", Mw + Vector((0.40, 0.25, 0.20)), FLAME_DIR_FAR, 0.24, FLAME_LEN - 3.0, 1.3),')
rep('("near_b", Mn + Vector((-0.42, 0.18, -0.10)), FLAME_DIR_NEAR, 0.30,\n             FLAME_LEN - 3.5, 2.5)):',
    '("near_b", Mn + Vector((-0.36, 0.18, -0.10)), FLAME_DIR_NEAR, 0.22,\n             FLAME_LEN - 3.5, 1.2)):')
rep('FLAME_LEN, 0.70, (1.0, 0.50, 0.22), 3.4, 63)',
    'FLAME_LEN, 0.55, (1.0, 0.50, 0.22), 1.8, 63)')

# ------------------------------------------------------------------ smoke: billows only, no big veils
rep('''    vol("smoke_pale_r1", (0.94, 0.35), 20.0, (11, 8, 7), 0.20, (0.66, 0.66, 0.63),
        ns=1.10, ms=0.15, seed=11, drift=(0.9, 0.0, 0.25))
    vol("smoke_pale_r3", (0.99, 0.47), 16.0, (8, 7, 6), 0.22, (0.62, 0.61, 0.58),
        ns=1.30, ms=0.10, seed=13, drift=(0.8, 0.0, 0.4))
    vol("smoke_pale_r4", (0.84, 0.46), 22.0, (9, 7, 6), 0.15, (0.72, 0.70, 0.66),
        ns=1.35, ms=0.12, seed=14, drift=(0.6, 0.1, 0.3))''',
'''    vol("smoke_pale_r1", (0.90, 0.31), 24.0, (8, 5.5, 5), 0.20, (0.72, 0.73, 0.71),
        ns=1.15, ms=0.10, seed=11, drift=(0.9, 0.0, 0.25))
    vol("smoke_pale_r3", (0.97, 0.44), 17.0, (6, 5, 4.5), 0.22, (0.66, 0.66, 0.63),
        ns=1.30, ms=0.06, seed=13, drift=(0.8, 0.0, 0.4))
    vol("smoke_pale_r4", (0.82, 0.45), 20.0, (7, 5, 4.5), 0.16, (0.74, 0.72, 0.68),
        ns=1.35, ms=0.08, seed=14, drift=(0.6, 0.1, 0.3))''')
rep('''    vol("smoke_right_low1", (0.92, 0.74), 12.0, (10, 7, 7), 0.22, (0.44, 0.39, 0.33),
        ns=1.40, ms=0.10, seed=21, drift=(0.9, 0.0, 0.35))
    vol("smoke_right_low2", (0.78, 0.82), 9.0, (8, 6, 6), 0.24, (0.38, 0.32, 0.27),
        ns=1.50, ms=0.0, seed=22, drift=(1.0, 0.0, 0.30))
    vol("smoke_right_mid", (0.72, 0.52), 15.0, (7, 6, 6), 0.15, (0.66, 0.60, 0.52),
        ns=1.35, ms=0.20, seed=23, drift=(0.7, 0.0, 0.3))''',
'''    vol("smoke_right_low1", (0.92, 0.74), 12.0, (8, 6, 5.5), 0.24, (0.50, 0.46, 0.40),
        ns=1.40, ms=0.05, seed=21, drift=(0.9, 0.0, 0.35))
    vol("smoke_right_low2", (0.78, 0.82), 9.0, (7, 5, 5), 0.26, (0.44, 0.39, 0.34),
        ns=1.50, ms=0.0, seed=22, drift=(1.0, 0.0, 0.30))
    vol("smoke_right_mid", (0.76, 0.58), 16.0, (7, 5, 5), 0.15, (0.68, 0.63, 0.56),
        ns=1.35, ms=0.08, seed=23, drift=(0.7, 0.0, 0.3))''')
rep('''    vol("smoke_back_glow", (0.47, 0.42), 26.0, (20, 15, 15), 0.032, (1.0, 0.60, 0.36),
        ns=1.15, ms=0.15, seed=24, drift=(0.4, 0.0, 0.2))''',
'''    vol("smoke_back_glow", (0.47, 0.46), 24.0, (14, 10, 10), 0.028, (1.0, 0.60, 0.36),
        ns=1.15, ms=0.08, seed=24, drift=(0.4, 0.0, 0.2))''')
rep('''    vol("smoke_fg_fire", (0.46, 0.90), 7.5, (10, 7, 6), 0.035, (1.0, 0.55, 0.28),
        ns=1.25, ms=0.10, seed=34, drift=(0.5, 0.0, 0.3))
    vol("smoke_fg_low", (0.62, 1.04), 6.0, (9, 6, 5), 0.10, (0.55, 0.42, 0.32),
        ns=1.35, ms=0.05, seed=35, drift=(0.7, 0.0, 0.25))''',
'''    vol("smoke_fg_fire", (0.46, 0.92), 8.0, (9, 6, 5), 0.04, (1.0, 0.55, 0.28),
        ns=1.25, ms=0.04, seed=34, drift=(0.5, 0.0, 0.3))
    vol("smoke_fg_low", (0.62, 1.05), 6.5, (8, 5, 4.5), 0.12, (0.52, 0.44, 0.36),
        ns=1.35, ms=0.0, seed=35, drift=(0.7, 0.0, 0.25))''')

# ------------------------------------------------------------------ right clamp: solid cream bracket tab
rep('''    P = world((0.900, 0.208, 13.55))
    face = (-P).normalized()
    objs.append(_disc_at("right_bracket", 0.20, P, face, M["clamp_lit"], 28))
    objs.append(_disc_at("right_pivot", 0.115, P + face * 0.02, face, M["clamp"], 26))
    objs.append(_disc_at("right_pivot_in", 0.060, P + face * 0.03, face, M["dark"], 22))''',
'''    P = world((0.900, 0.212, 13.55))
    face = (-P).normalized()
    # solid cream tab with a dark pivot hole (reference: a flat cheek plate, not a ring)
    objs.append(screen_bar("right_tab", (0.868, 0.238, 13.60), (0.938, 0.190, 13.55),
                           74.0, 0.22, M["clamp_lit"]))
    objs.append(_disc_at("right_pivot", 0.085, P + face * 0.10, face, M["dark"], 24))
    objs.append(_disc_at("right_pivot_hi", 0.030, P + face * 0.12, face, M["clamp_lit"], 16))''')
rep('objs.append(curve_tube("right_arm", [world(p) for p in arm_pts], 0.075, M["clamp"], res=5))',
    'objs.append(curve_tube("right_arm", [world(p) for p in arm_pts], 0.105, M["clamp"], res=5))')

# ------------------------------------------------------------------ left: remove hard shadow plane, narrow wall
rep('''    # shadowed near hull side at the lower left (dark, cool-grey)
    objs.append(screen_poly("left_hull_shadow", [
        (-0.04, 0.285, 12.6), (0.222, 0.290, 11.3), (0.240, 1.06, 4.95),
        (-0.04, 1.06, 5.40)], M["hull_dark"]))
    return objs''', '''    return objs''')
rep('''    objs.append(screen_poly("left_wall", [
        (0.222, 0.278, 11.45), (0.330, 0.292, 10.85),
        (0.392, 1.05, 5.10), (0.240, 1.05, 4.95)], M["wall"]))''',
'''    objs.append(screen_poly("left_wall", [
        (0.222, 0.278, 11.45), (0.330, 0.292, 10.85),
        (0.372, 1.05, 5.10), (0.240, 1.05, 4.95)], M["wall"]))''')
rep('''        objs.append(screen_bar(f"left_wall_rib_{i}", (x0, 0.40, 9.8), (x1, 1.0, 5.2),
                               4.5 if i % 2 == 0 else 2.6, 0.12, mat_rib))''',
'''        objs.append(screen_bar(f"left_wall_rib_{i}", (x0, 0.40, 9.8), (x1, 1.0, 5.2),
                               4.5 if i % 2 == 0 else 2.6, 0.12, mat_rib))''')

open(p, 'w', encoding='utf-8').write(s)
print('done')
