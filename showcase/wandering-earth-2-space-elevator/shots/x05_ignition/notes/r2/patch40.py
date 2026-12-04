p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()


def rep(a, b, n=1):
    global s
    if a not in s:
        print('MISS:', a[:110])
        return
    s = s.replace(a, b, n)


# fire: less blown white, orange sheath back
rep('("far", Mw, FLAME_DIR_FAR, 0.56, 13.0, 14.0),', '("far", Mw, FLAME_DIR_FAR, 0.56, 13.0, 10.0),')
rep('("near", Mn, FLAME_DIR_NEAR, 0.48, 12.0, 12.0),', '("near", Mn, FLAME_DIR_NEAR, 0.48, 12.0, 9.0),')
rep('("far_b", Mw + Vector((0.42, 0.25, 0.20)), FLAME_DIR_FAR, 0.34, 10.0, 7.0),',
    '("far_b", Mw + Vector((0.42, 0.25, 0.20)), FLAME_DIR_FAR, 0.34, 10.0, 5.0),')
rep('("near_b", Mn + Vector((-0.38, 0.18, -0.10)), FLAME_DIR_NEAR, 0.30,\n             10.0, 6.0)):',
    '("near_b", Mn + Vector((-0.38, 0.18, -0.10)), FLAME_DIR_NEAR, 0.30,\n             10.0, 4.5)):')
rep('12.0, 0.80, FIRE_RGB, 12.0, 63)', '12.0, 0.80, FIRE_RGB, 9.0, 63)')
rep('                nd.inputs["Strength"].default_value = 12.0 * fac',
    '                nd.inputs["Strength"].default_value = 9.0 * fac')
rep('(1.0, 0.26, 0.04), 0.45, seed=2.1, streak=8.0)', '(1.0, 0.30, 0.05), 0.9, seed=2.1, streak=8.0)')
rep('(1.0, 0.26, 0.04), 0.40, seed=6.7, streak=8.5)', '(1.0, 0.30, 0.05), 0.85, seed=6.7, streak=8.5)')
rep('(1.0, 0.62, 0.32), 0.55, seed=4.4, streak=11.0)', '(1.0, 0.60, 0.30), 0.55, seed=4.4, streak=11.0)')
rep('(1.0, 0.62, 0.32), 0.50, seed=8.2, streak=11.0)', '(1.0, 0.60, 0.30), 0.50, seed=8.2, streak=11.0)')
rep('_key_strength(merge, [(F0, 0.0), (615, 0.0), (632, 0.8), (645, 1.4), (F1, 2.0)])',
    '_key_strength(merge, [(F0, 0.0), (615, 0.0), (632, 0.9), (645, 1.6), (F1, 2.4)])')
rep('_key_strength(merge_core, [(F0, 0.0), (615, 0.0), (632, 0.6), (645, 1.2), (F1, 1.8)])',
    '_key_strength(merge_core, [(F0, 0.0), (615, 0.0), (632, 0.7), (645, 1.4), (F1, 2.0)])')

# exposure / glow: bring the highlight percentile down
rep('EXPOSURE = -0.30', 'EXPOSURE = -0.48')
rep('GLOW = 0.85', 'GLOW = 0.80')

# sky card stronger teal
rep('c("cl_sky_teal", (0.70 * W, -0.06 * H, 1.02 * W, 0.31 * H), 40.0,\n      (0.15, 0.35, 0.30), 0.60, 3.4, 0.5, (0.46, 0.42), warp=0.5)',
    'c("cl_sky_teal", (0.70 * W, -0.06 * H, 1.02 * W, 0.31 * H), 40.0,\n      (0.13, 0.38, 0.32), 0.82, 3.4, 0.5, (0.46, 0.42), warp=0.5)')

# wall darker
rep('M["wall"] = sr.mat.paint("x05_wall_orange", (0.165, 0.100, 0.055), rough=0.55, wear=0.35)',
    'M["wall"] = sr.mat.paint("x05_wall_orange", (0.145, 0.085, 0.045), rough=0.55, wear=0.35)')

# right smoke slightly brighter and cooler
rep('    vol("smoke_right_mid", (0.92, 0.38), 22.0, (8.5, 6, 5.5), 0.20, (0.66, 0.65, 0.62),',
    '    vol("smoke_right_mid", (0.92, 0.38), 22.0, (8.5, 6, 5.5), 0.22, (0.70, 0.70, 0.67),')
rep('    vol("smoke_right_mid2", (0.80, 0.52), 16.0, (6, 4.5, 4), 0.16, (0.60, 0.58, 0.54),',
    '    vol("smoke_right_mid2", (0.80, 0.52), 16.0, (6, 4.5, 4), 0.18, (0.66, 0.65, 0.61),')
# left smoke darker
rep('    vol("smoke_left_mid", (0.08, 0.52), 13.0, (6.5, 4.5, 5), 0.18, (0.38, 0.36, 0.32),',
    '    vol("smoke_left_mid", (0.08, 0.52), 13.0, (6.5, 4.5, 5), 0.18, (0.34, 0.32, 0.29),')
rep('    vol("smoke_left_low", (0.06, 0.82), 9.5, (6, 4, 4), 0.22, (0.34, 0.32, 0.29),',
    '    vol("smoke_left_low", (0.06, 0.82), 9.5, (6, 4, 4), 0.22, (0.30, 0.29, 0.26),')

# D ring a little smaller
rep('RIM_D = dict(c=(0.498, 0.192), rx=0.122, ry=0.162, rot=-12.0, depth=11.05, tube=0.095)',
    'RIM_D = dict(c=(0.498, 0.192), rx=0.108, ry=0.152, rot=-12.0, depth=11.05, tube=0.085)')

open(p, 'w', encoding='utf-8').write(s)
print('done')
