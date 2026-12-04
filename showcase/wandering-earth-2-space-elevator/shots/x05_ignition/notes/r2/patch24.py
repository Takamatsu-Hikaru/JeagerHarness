p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()


def rep(a, b):
    global s
    if a not in s:
        print('MISS:', a[:100])
        return
    s = s.replace(a, b, 1)


# --- flame sheets can take 4 depths; flames fall toward the camera ---
rep('def flame_sheet(name, corners, depth, rgb, strength, seed=0.0, streak=7.0):',
    'def flame_sheet(name, corners, depth, rgb, strength, seed=0.0, streak=7.0):\n    depths = depth if isinstance(depth, (list, tuple)) else [depth] * 4')
rep('    ob = sr.proj.quad_at(name, CAM, F0, corners, depth)',
    '    ob = sr.proj.quad_at(name, CAM, F0, corners, depths)')
# far column: top at nozzle depth, bottom close to camera
rep('''                           [(0.468 * W, 0.195 * H), (0.536 * W, 0.195 * H),
                            (0.540 * W, 1.06 * H), (0.398 * W, 1.06 * H)],
                           11.35, (1.0, 0.30, 0.055), 1.7, seed=2.1, streak=8.0)''',
'''                           [(0.468 * W, 0.195 * H), (0.536 * W, 0.195 * H),
                            (0.540 * W, 1.06 * H), (0.398 * W, 1.06 * H)],
                           [11.7, 11.7, 3.2, 3.2], (1.0, 0.30, 0.055), 2.6, seed=2.1, streak=8.0)''')
rep('''                           [(0.483 * W, 0.190 * H), (0.521 * W, 0.190 * H),
                            (0.489 * W, 1.06 * H), (0.435 * W, 1.06 * H)],
                           11.15, (1.0, 0.58, 0.26), 2.3, seed=4.4, streak=11.0)''',
'''                           [(0.483 * W, 0.190 * H), (0.521 * W, 0.190 * H),
                            (0.489 * W, 1.06 * H), (0.435 * W, 1.06 * H)],
                           [11.6, 11.6, 3.0, 3.0], (1.0, 0.58, 0.26), 2.0, seed=4.4, streak=11.0)''')
rep('''                            [(0.362 * W, 0.352 * H), (0.424 * W, 0.352 * H),
                             (0.440 * W, 1.06 * H), (0.310 * W, 1.06 * H)],
                            10.15, (1.0, 0.30, 0.055), 1.6, seed=6.7, streak=8.5)''',
'''                            [(0.362 * W, 0.352 * H), (0.424 * W, 0.352 * H),
                             (0.440 * W, 1.06 * H), (0.310 * W, 1.06 * H)],
                            [10.5, 10.5, 2.8, 2.8], (1.0, 0.30, 0.055), 2.4, seed=6.7, streak=8.5)''')
rep('''                            [(0.375 * W, 0.352 * H), (0.411 * W, 0.352 * H),
                             (0.395 * W, 1.06 * H), (0.345 * W, 1.06 * H)],
                            9.95, (1.0, 0.58, 0.26), 2.1, seed=8.2, streak=11.0)''',
'''                            [(0.375 * W, 0.352 * H), (0.411 * W, 0.352 * H),
                             (0.395 * W, 1.06 * H), (0.345 * W, 1.06 * H)],
                            [10.4, 10.4, 2.7, 2.7], (1.0, 0.58, 0.26), 1.9, seed=8.2, streak=11.0)''')
rep('''                                (0.600 * W, 1.06 * H), (0.360 * W, 1.06 * H)],
             11.6, (1.0, 0.30, 0.06), 0.45, 11.3, 6.0)''',
'''                                (0.600 * W, 1.06 * H), (0.360 * W, 1.06 * H)],
             [11.9, 11.9, 3.6, 3.6], (1.0, 0.30, 0.06), 0.6, 11.3, 6.0)''')
rep('''                                 (0.478 * W, 1.06 * H), (0.276 * W, 1.06 * H)],
             10.4, (1.0, 0.30, 0.06), 0.40, 12.9, 6.0))):''',
'''                                 (0.478 * W, 1.06 * H), (0.276 * W, 1.06 * H)],
             [10.7, 10.7, 3.2, 3.2], (1.0, 0.30, 0.06), 0.55, 12.9, 6.0))):''')
rep('''                        [(0.360 * W, 0.240 * H), (0.600 * W, 0.240 * H),
                         (0.655 * W, 1.06 * H), (0.272 * W, 1.06 * H)],
                        10.95, (1.0, 0.42, 0.13), 0.0, seed=14.6, streak=9.0)''',
'''                        [(0.360 * W, 0.240 * H), (0.600 * W, 0.240 * H),
                         (0.655 * W, 1.06 * H), (0.272 * W, 1.06 * H)],
                        [11.3, 11.3, 2.9, 2.9], (1.0, 0.42, 0.13), 0.0, seed=14.6, streak=9.0)''')
rep('''                             [(0.430 * W, 0.230 * H), (0.562 * W, 0.230 * H),
                              (0.600 * W, 1.06 * H), (0.392 * W, 1.06 * H)],
                             10.85, (1.0, 0.66, 0.38), 0.0, seed=16.2, streak=12.0)''',
'''                             [(0.430 * W, 0.230 * H), (0.562 * W, 0.230 * H),
                              (0.600 * W, 1.06 * H), (0.392 * W, 1.06 * H)],
                             [11.2, 11.2, 2.8, 2.8], (1.0, 0.66, 0.38), 0.0, seed=16.2, streak=12.0)''')

# --- bells: dark gap becomes a ring; hot discs in front of the cone ---
rep('    objs.append(_disc_at(f"noz_lipgap_{nm}", R * 0.94, M0 - axis * 0.015, axis, M["bell"], 48))',
    '    objs.append(_ring_at(f"noz_lipgap_{nm}", R * 0.86, R * 0.055, M0 - axis * 0.01, axis, M["bell"], 48))')
rep('''    objs.append(_disc_at(f"noz_throat_{nm}", R * 0.70, M0 + axis * 0.012, axis, glow_mat, 48))
    objs.append(_disc_at(f"noz_core_{nm}", R * 0.40, M0 + axis * 0.020, axis, M["hot_core"], 40))''',
'''    objs.append(_disc_at(f"noz_throat_{nm}", R * 0.70, M0 - axis * 0.030, axis, glow_mat, 48))
    objs.append(_disc_at(f"noz_core_{nm}", R * 0.40, M0 - axis * 0.045, axis, M["hot_core"], 40))''')
# petals in front of the lip plane
rep('        pos = M0 + radial * (R * 1.04) - axis * 0.015',
    '        pos = M0 + radial * (R * 1.04) - axis * 0.035')

# --- smoke: foreground pulled back further and left darker ---
rep('''    vol("smoke_left_low", (0.06, 0.82), 9.0, (7, 5, 5), 0.20, (0.32, 0.30, 0.27),
        ns=1.35, ms=0.0, seed=32, drift=(1.1, 0.0, 0.25))
    vol("smoke_bottom_l", (0.20, 0.98), 7.0, (7, 4.5, 4), 0.20, (0.30, 0.28, 0.25),
        ns=1.40, ms=0.0, seed=33, drift=(1.0, 0.0, 0.2))''',
'''    vol("smoke_left_low", (0.06, 0.84), 10.0, (6.5, 4.5, 4.5), 0.18, (0.26, 0.24, 0.22),
        ns=1.35, ms=0.0, seed=32, drift=(1.1, 0.0, 0.25))
    vol("smoke_bottom_l", (0.20, 1.02), 8.0, (6.5, 4, 3.5), 0.16, (0.25, 0.23, 0.21),
        ns=1.40, ms=0.0, seed=33, drift=(1.0, 0.0, 0.2))''')
rep('''    vol("smoke_fg_fire", (0.46, 0.96), 9.0, (8, 5, 4), 0.035, (1.0, 0.55, 0.28),
        ns=1.25, ms=0.02, seed=34, drift=(0.5, 0.0, 0.3))
    vol("smoke_fg_low", (0.66, 1.08), 7.5, (7, 4.5, 4), 0.10, (0.52, 0.44, 0.36),
        ns=1.35, ms=0.0, seed=35, drift=(0.7, 0.0, 0.25))''',
'''    vol("smoke_fg_fire", (0.46, 1.00), 9.5, (7, 4.5, 3.5), 0.025, (1.0, 0.55, 0.28),
        ns=1.25, ms=0.0, seed=34, drift=(0.5, 0.0, 0.3))
    vol("smoke_fg_low", (0.66, 1.12), 8.0, (6, 4, 3.5), 0.07, (0.52, 0.44, 0.36),
        ns=1.35, ms=0.0, seed=35, drift=(0.7, 0.0, 0.25))''')

open(p, 'w', encoding='utf-8').write(s)
print('done')
