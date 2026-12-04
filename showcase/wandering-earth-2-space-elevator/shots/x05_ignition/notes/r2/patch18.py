p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()
orig = s

def rep(a, b):
    global s
    if a not in s:
        print('MISS:', a.splitlines()[0][:90])
        return
    s = s.replace(a, b, 1)

# stronger growth toward 659
rep('            for f_, mul in ((F0, 1.0), (630, 1.2), (645, 1.55), (F1, 1.9)):',
    '            for f_, mul in ((F0, 1.0), (630, 1.35), (645, 1.9), (F1, 2.5)):')
rep('    for f_, v in ((F0, 0.0), (615, 0.0), (632, 1.2), (645, 2.4), (F1, 3.6)):',
    '    for f_, v in ((F0, 0.0), (615, 0.0), (632, 1.4), (645, 3.2), (F1, 5.4)):')
rep('    for f_, v in ((F0, 0.0), (615, 0.0), (632, 1.6), (645, 3.2), (F1, 4.6)):',
    '    for f_, v in ((F0, 0.0), (615, 0.0), (632, 1.8), (645, 4.2), (F1, 6.6)):')

# fire lights ramp higher
rep('FIRE_P0, FIRE_P1 = 900.0, 2600.0', 'FIRE_P0, FIRE_P1 = 900.0, 4200.0')
rep('    L.data.energy = 8200.0', '    L.data.energy = 14000.0')

# rims a little thicker
rep('0.085,\n                           M["rim2"], cyclic=True, res=6))',
    '0.105,\n                           M["rim2"], cyclic=True, res=6))')

# warmer fire color (less blue)
rep('11.7, (1.0, 0.34, 0.08), 4.0, 0.22, 0.50, seed=2.1))',
    '11.7, (1.0, 0.33, 0.06), 4.2, 0.22, 0.50, seed=2.1))')
rep('10.1, (1.0, 0.34, 0.08), 3.6, 0.20, 0.46, seed=6.7))',
    '10.1, (1.0, 0.33, 0.06), 3.8, 0.20, 0.46, seed=6.7))')

# plumes bring back the hot white streaks
rep('("far", Mw, FLAME_DIR_FAR, 0.40, FLAME_LEN + 1.5, 5.0),',
    '("far", Mw, FLAME_DIR_FAR, 0.40, FLAME_LEN + 1.5, 10.0),')
rep('("near", Mn, FLAME_DIR_NEAR, 0.38, FLAME_LEN, 4.5),',
    '("near", Mn, FLAME_DIR_NEAR, 0.38, FLAME_LEN, 8.5),')
rep('("far_b", Mw + Vector((0.55, 0.25, 0.25)), FLAME_DIR_FAR, 0.26, FLAME_LEN - 2.0, 3.0),',
    '("far_b", Mw + Vector((0.55, 0.25, 0.25)), FLAME_DIR_FAR, 0.26, FLAME_LEN - 2.0, 5.0),')
rep('("near_b", Mn + Vector((-0.5, 0.2, -0.1)), FLAME_DIR_NEAR, 0.24, FLAME_LEN - 2.5, 2.5)):',
    '("near_b", Mn + Vector((-0.5, 0.2, -0.1)), FLAME_DIR_NEAR, 0.24, FLAME_LEN - 2.5, 4.5)):')
rep('FLAME_LEN + 1.0, 0.60, (1.0, 0.38, 0.16), 4.0, 63)',
    'FLAME_LEN + 1.0, 0.60, (1.0, 0.38, 0.16), 7.0, 63)')

open(p, 'w', encoding='utf-8').write(s)
print('patched18, changed:', s != orig)
