p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()


def rep(a, b):
    global s
    if a not in s:
        print('MISS:', a[:100])
        return
    s = s.replace(a, b, 1)


# --- fire: more saturated orange, less pale white; slightly wider/bright ---
rep("11.35, (1.0, 0.36, 0.09), 1.35, seed=2.1, streak=8.0)",
    "11.35, (1.0, 0.30, 0.055), 1.7, seed=2.1, streak=8.0)")
rep("11.15, (1.0, 0.70, 0.42), 2.2, seed=4.4, streak=11.0)",
    "11.15, (1.0, 0.58, 0.26), 2.3, seed=4.4, streak=11.0)")
rep("10.15, (1.0, 0.36, 0.09), 1.25, seed=6.7, streak=8.5)",
    "10.15, (1.0, 0.30, 0.055), 1.6, seed=6.7, streak=8.5)")
rep("9.95, (1.0, 0.70, 0.42), 2.0, seed=8.2, streak=11.0)",
    "9.95, (1.0, 0.58, 0.26), 2.1, seed=8.2, streak=11.0)")
rep("11.6, (1.0, 0.34, 0.08), 0.32, 11.3, 6.0)", "11.6, (1.0, 0.30, 0.06), 0.45, 11.3, 6.0)")
rep("10.4, (1.0, 0.34, 0.08), 0.28, 12.9, 6.0)", "10.4, (1.0, 0.30, 0.06), 0.40, 12.9, 6.0)")
rep("10.95, (1.0, 0.48, 0.18), 0.0, seed=14.6, streak=9.0)",
    "10.95, (1.0, 0.42, 0.13), 0.0, seed=14.6, streak=9.0)")
rep("10.85, (1.0, 0.76, 0.52), 0.0, seed=16.2, streak=12.0)",
    "10.85, (1.0, 0.66, 0.38), 0.0, seed=16.2, streak=12.0)")
rep("FLAME_LEN, 0.55, (1.0, 0.50, 0.22), 1.8, 63)",
    "FLAME_LEN, 0.55, (1.0, 0.42, 0.14), 2.4, 63)")
rep("FIRE_RGB = (1.0, 0.50, 0.22)", "FIRE_RGB = (1.0, 0.42, 0.14)")
# mouth halos: smaller and more orange
rep('''    cards.append(glow_card("halo_mouth_far", [(0.435 * W, 0.130 * H), (0.568 * W, 0.130 * H),
                                             (0.585 * W, 0.300 * H), (0.420 * W, 0.300 * H)],
                           11.2, (1.0, 0.80, 0.58), 0.60, y_soft=1.0, seed=4.0))
    cards.append(glow_card("halo_mouth_near", [(0.328 * W, 0.295 * H), (0.458 * W, 0.295 * H),
                                              (0.472 * W, 0.455 * H), (0.315 * W, 0.455 * H)],
                           10.0, (1.0, 0.76, 0.52), 0.45, y_soft=1.0, seed=5.0))''',
'''    cards.append(glow_card("halo_mouth_far", [(0.448 * W, 0.150 * H), (0.556 * W, 0.150 * H),
                                             (0.566 * W, 0.275 * H), (0.438 * W, 0.275 * H)],
                           11.2, (1.0, 0.66, 0.36), 0.42, y_soft=1.0, seed=4.0))
    cards.append(glow_card("halo_mouth_near", [(0.344 * W, 0.315 * H), (0.444 * W, 0.315 * H),
                                              (0.452 * W, 0.425 * H), (0.336 * W, 0.425 * H)],
                           10.0, (1.0, 0.62, 0.32), 0.32, y_soft=1.0, seed=5.0))''')

# --- pod plate darker; rim less blown ---
rep('M["plate"] = sr.mat.paint("x05_plate_dark", (0.032, 0.021, 0.013), rough=0.72, wear=0.5)',
    'M["plate"] = sr.mat.paint("x05_plate_dark", (0.020, 0.012, 0.007), rough=0.72, wear=0.5)')
rep('M["plate2"] = sr.mat.paint("x05_plate_mid", (0.055, 0.036, 0.022), rough=0.68, wear=0.45)',
    'M["plate2"] = sr.mat.paint("x05_plate_mid", (0.038, 0.024, 0.014), rough=0.68, wear=0.45)')
rep('M["plate3"] = sr.mat.paint("x05_plate_warm", (0.085, 0.055, 0.032), rough=0.62, wear=0.4)',
    'M["plate3"] = sr.mat.paint("x05_plate_warm", (0.060, 0.038, 0.021), rough=0.62, wear=0.4)')
rep('M["rim"] = sr.mat.paint("x05_rim_cream", (0.46, 0.41, 0.32), rough=0.42, wear=0.35)',
    'M["rim"] = sr.mat.paint("x05_rim_cream", (0.29, 0.255, 0.195), rough=0.42, wear=0.35)')
rep('M["rim2"] = sr.mat.paint("x05_rim_cream2", (0.62, 0.57, 0.46), rough=0.38, wear=0.28)',
    'M["rim2"] = sr.mat.paint("x05_rim_cream2", (0.44, 0.40, 0.32), rough=0.38, wear=0.28)')
rep('M["wall"] = sr.mat.paint("x05_wall_orange", (0.235, 0.165, 0.110), rough=0.55, wear=0.35)',
    'M["wall"] = sr.mat.paint("x05_wall_orange", (0.20, 0.125, 0.075), rough=0.55, wear=0.35)')
rep('M["wall2"] = sr.mat.paint("x05_wall_rib", (0.31, 0.225, 0.155), rough=0.5, wear=0.3)',
    'M["wall2"] = sr.mat.paint("x05_wall_rib", (0.27, 0.185, 0.120), rough=0.5, wear=0.3)')
# sky slightly brighter teal
rep('tealcol.outputs[0].default_value = (0.20, 0.34, 0.30, 1)',
    'tealcol.outputs[0].default_value = (0.22, 0.40, 0.35, 1)')
rep('''    for f, col in ((F0, (0.20, 0.34, 0.30, 1)), (618, (0.24, 0.34, 0.29, 1)),
                   (640, (0.36, 0.32, 0.24, 1)), (F1, (0.42, 0.36, 0.26, 1))):''',
'''    for f, col in ((F0, (0.22, 0.40, 0.35, 1)), (618, (0.26, 0.39, 0.33, 1)),
                   (640, (0.38, 0.34, 0.26, 1)), (F1, (0.44, 0.38, 0.28, 1))):''')
# rim light down a touch
rep('L = sr.light.point("rim_light", world((0.47, 0.30, 10.9)), 1400.0,',
    'L = sr.light.point("rim_light", world((0.47, 0.30, 10.9)), 900.0,')
rep('    L = sr.light.point("fire_pod_fill", tuple(p), 1400.0,',
    '    L = sr.light.point("fire_pod_fill", tuple(p), 950.0,')

# --- foreground smoke pulls back so the frame is not veiled ---
rep('''    vol("smoke_fg_fire", (0.46, 0.92), 8.0, (9, 6, 5), 0.04, (1.0, 0.55, 0.28),
        ns=1.25, ms=0.04, seed=34, drift=(0.5, 0.0, 0.3))
    vol("smoke_fg_low", (0.62, 1.05), 6.5, (8, 5, 4.5), 0.12, (0.52, 0.44, 0.36),
        ns=1.35, ms=0.0, seed=35, drift=(0.7, 0.0, 0.25))''',
'''    vol("smoke_fg_fire", (0.46, 0.96), 9.0, (8, 5, 4), 0.035, (1.0, 0.55, 0.28),
        ns=1.25, ms=0.02, seed=34, drift=(0.5, 0.0, 0.3))
    vol("smoke_fg_low", (0.66, 1.08), 7.5, (7, 4.5, 4), 0.10, (0.52, 0.44, 0.36),
        ns=1.35, ms=0.0, seed=35, drift=(0.7, 0.0, 0.25))''')
rep('''    vol("smoke_left_low", (0.06, 0.80), 8.0, (8, 6, 6), 0.22, (0.30, 0.29, 0.27),
        ns=1.35, ms=0.0, seed=32, drift=(1.1, 0.0, 0.25))
    vol("smoke_bottom_l", (0.20, 0.95), 6.0, (8, 5, 5), 0.24, (0.28, 0.27, 0.25),
        ns=1.40, ms=0.0, seed=33, drift=(1.0, 0.0, 0.2))''',
'''    vol("smoke_left_low", (0.06, 0.82), 9.0, (7, 5, 5), 0.20, (0.32, 0.30, 0.27),
        ns=1.35, ms=0.0, seed=32, drift=(1.1, 0.0, 0.25))
    vol("smoke_bottom_l", (0.20, 0.98), 7.0, (7, 4.5, 4), 0.20, (0.30, 0.28, 0.25),
        ns=1.40, ms=0.0, seed=33, drift=(1.0, 0.0, 0.2))''')

open(p, 'w', encoding='utf-8').write(s)
print('done')
