p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()
orig = s

def rep(a, b):
    global s
    if a not in s:
        print('MISS:', a.splitlines()[0][:90])
        return
    s = s.replace(a, b, 1)

# sheets: wider, stronger
rep('11.7, (1.0, 0.38, 0.11), 6.0, 0.075, 0.36, seed=2.1))',
    '11.7, (1.0, 0.36, 0.10), 9.0, 0.22, 0.50, seed=2.1))')
rep('11.3, (1.0, 0.55, 0.28), 3.4, 0.045, 0.20, seed=4.4))',
    '11.3, (1.0, 0.52, 0.26), 5.0, 0.12, 0.26, seed=4.4))')
rep('10.1, (1.0, 0.38, 0.11), 5.4, 0.070, 0.33, seed=6.7))',
    '10.1, (1.0, 0.36, 0.10), 8.0, 0.20, 0.46, seed=6.7))')
rep('9.8, (1.0, 0.55, 0.28), 3.1, 0.042, 0.18, seed=8.2))',
    '9.8, (1.0, 0.52, 0.26), 4.5, 0.11, 0.24, seed=8.2))')
rep('11.9, (1.0, 0.31, 0.07), 2.4, 0.11, 0.46, seed=11.3))',
    '11.9, (1.0, 0.30, 0.07), 4.0, 0.30, 0.68, seed=11.3))')
rep('10.3, (1.0, 0.31, 0.07), 2.2, 0.10, 0.44, seed=12.9))',
    '10.3, (1.0, 0.30, 0.07), 3.6, 0.28, 0.64, seed=12.9))')

# plumes: texture only
rep('("far", Mw, FLAME_DIR_FAR, 0.48, FLAME_LEN + 1.5, 7.5),',
    '("far", Mw, FLAME_DIR_FAR, 0.40, FLAME_LEN + 1.5, 5.0),')
rep('("near", Mn, FLAME_DIR_NEAR, 0.44, FLAME_LEN, 6.5),',
    '("near", Mn, FLAME_DIR_NEAR, 0.38, FLAME_LEN, 4.5),')
rep('("far_b", Mw + Vector((0.55, 0.25, 0.25)), FLAME_DIR_FAR, 0.30, FLAME_LEN - 2.0, 4.0),',
    '("far_b", Mw + Vector((0.55, 0.25, 0.25)), FLAME_DIR_FAR, 0.26, FLAME_LEN - 2.0, 3.0),')
rep('("near_b", Mn + Vector((-0.5, 0.2, -0.1)), FLAME_DIR_NEAR, 0.28, FLAME_LEN - 2.5, 3.5)):',
    '("near_b", Mn + Vector((-0.5, 0.2, -0.1)), FLAME_DIR_NEAR, 0.24, FLAME_LEN - 2.5, 2.5)):')
rep('FLAME_LEN + 1.0, 0.60, (1.0, 0.38, 0.16), 7.0, 63)',
    'FLAME_LEN + 1.0, 0.60, (1.0, 0.38, 0.16), 4.0, 63)')

# right mid smoke less covering
rep('vol("smoke_right_mid", (0.76, 0.34), 18.0, (5, 4, 3), 0.34, (0.82, 0.79, 0.72),\n        ns=1.3, ms=0.30, seed=22)',
    'vol("smoke_right_mid", (0.78, 0.40), 18.0, (4, 3, 2.5), 0.26, (0.82, 0.79, 0.72),\n        ns=1.3, ms=0.30, seed=22)')

open(p, 'w', encoding='utf-8').write(s)
print('patched16, changed:', s != orig)
