p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()


def rep(a, b, n=1):
    global s
    if a not in s:
        print('MISS:', a[:110])
        return
    s = s.replace(a, b, n)


# lip band: face the camera (the dark radial wedges were back-facing polygons)
rep('''    me.from_pydata([tuple(v - c) for v in verts], [], faces)
    me.validate(); me.update()
    me.materials.append(M["rim2"])''',
'''    me.from_pydata([tuple(v - c) for v in verts], [], faces)
    me.validate(); me.update()
    if me.polygons and me.polygons[0].normal.dot(tuple(-axis)) < 0:
        me.flip_normals()
    me.materials.append(M["rim2"])''')

# ---------- fire: stronger orange bodies, less white plume ----------
rep('(1.0, 0.30, 0.055), 2.6, seed=2.1, streak=8.0)', '(1.0, 0.26, 0.04), 4.2, seed=2.1, streak=8.0)')
rep('(1.0, 0.30, 0.055), 2.4, seed=6.7, streak=8.5)', '(1.0, 0.26, 0.04), 3.9, seed=6.7, streak=8.5)')
rep('(1.0, 0.70, 0.42), 5.2, seed=4.4, streak=11.0)', '(1.0, 0.62, 0.32), 3.6, seed=4.4, streak=11.0)')
rep('(1.0, 0.70, 0.42), 4.9, seed=8.2, streak=11.0)', '(1.0, 0.62, 0.32), 3.4, seed=8.2, streak=11.0)')
rep('("far", Mw, FLAME_DIR_FAR, 0.44, FLAME_LEN + 1.0, 4.6),',
    '("far", Mw, FLAME_DIR_FAR, 0.42, FLAME_LEN + 1.0, 2.6),')
rep('("near", Mn, FLAME_DIR_NEAR, 0.41, FLAME_LEN, 4.2),',
    '("near", Mn, FLAME_DIR_NEAR, 0.39, FLAME_LEN, 2.3),')
# merge sheets: strong orange body
rep('(1.0, 0.50, 0.18), 0.0, seed=14.6, streak=9.0)',
    '(1.0, 0.34, 0.06), 0.0, seed=14.6, streak=9.0)')
rep('_key_strength(merge, [(F0, 0.0), (615, 0.0), (632, 1.2), (645, 2.8), (F1, 4.2)])',
    '_key_strength(merge, [(F0, 0.0), (615, 0.0), (632, 1.6), (645, 3.6), (F1, 5.4)])')

# ---------- less global fog, more contrast ----------
rep('fog.inputs["Color2"].default_value = (0.034, 0.026, 0.018, 1.0)',
    'fog.inputs["Color2"].default_value = (0.020, 0.015, 0.011, 1.0)')
rep('SATURATION = 1.04', 'SATURATION = 1.12')
rep('EXPOSURE = -0.38', 'EXPOSURE = -0.30')
# thin the smoke a little so the fire is not veiled
rep('''    vol("smoke_right_puff", (0.92, 0.50), 18.0, (7.5, 5.5, 5), 0.20, (0.66, 0.64, 0.60),
        ns=1.25, ms=0.10, seed=11, drift=(0.9, 0.0, 0.25))
    vol("smoke_right_puff2", (0.84, 0.30), 26.0, (7, 5, 4.5), 0.13, (0.70, 0.70, 0.67),
        ns=1.35, ms=0.10, seed=12, drift=(0.7, 0.1, 0.2))
    vol("smoke_right_lowpuff", (0.88, 0.80), 12.0, (7, 5, 4.5), 0.24, (0.46, 0.41, 0.35),
        ns=1.40, ms=0.0, seed=22, drift=(1.0, 0.0, 0.30))
    vol("smoke_left_puff", (0.10, 0.68), 12.0, (6, 4.5, 5), 0.20, (0.32, 0.30, 0.27),
        ns=1.35, ms=0.0, seed=31, drift=(1.0, 0.0, 0.2))
    vol("smoke_fire_puff", (0.52, 0.85), 10.0, (4.5, 3.2, 2.6), 0.04, (1.0, 0.52, 0.24),
        ns=1.3, ms=0.0, seed=34, drift=(0.5, 0.0, 0.3))''',
'''    vol("smoke_right_puff", (0.92, 0.50), 18.0, (7.5, 5.5, 5), 0.17, (0.66, 0.64, 0.60),
        ns=1.25, ms=0.06, seed=11, drift=(0.9, 0.0, 0.25))
    vol("smoke_right_puff2", (0.84, 0.30), 26.0, (7, 5, 4.5), 0.11, (0.70, 0.70, 0.67),
        ns=1.35, ms=0.06, seed=12, drift=(0.7, 0.1, 0.2))
    vol("smoke_right_lowpuff", (0.88, 0.80), 12.0, (7, 5, 4.5), 0.22, (0.46, 0.41, 0.35),
        ns=1.40, ms=0.0, seed=22, drift=(1.0, 0.0, 0.30))
    vol("smoke_left_puff", (0.10, 0.68), 12.0, (6, 4.5, 5), 0.17, (0.32, 0.30, 0.27),
        ns=1.35, ms=0.0, seed=31, drift=(1.0, 0.0, 0.2))
    vol("smoke_fire_puff", (0.52, 0.85), 10.0, (4.5, 3.2, 2.6), 0.03, (1.0, 0.52, 0.24),
        ns=1.3, ms=0.0, seed=34, drift=(0.5, 0.0, 0.3))''')

open(p, 'w', encoding='utf-8').write(s)
print('done')
