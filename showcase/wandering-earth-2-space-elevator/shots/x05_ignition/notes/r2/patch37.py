p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()


def rep(a, b, n=1):
    global s
    if a not in s:
        print('MISS:', a[:110])
        return
    s = s.replace(a, b, n)


# ---------- primary fire = sr.fx plumes at the recipe's tested strength ----------
rep('("far", Mw, FLAME_DIR_FAR, 0.42, FLAME_LEN + 1.0, 2.6),',
    '("far", Mw, FLAME_DIR_FAR, 0.56, 13.0, 18.0),')
rep('("near", Mn, FLAME_DIR_NEAR, 0.39, FLAME_LEN, 2.3),',
    '("near", Mn, FLAME_DIR_NEAR, 0.48, 12.0, 16.0),')
rep('("far_b", Mw + Vector((0.40, 0.25, 0.20)), FLAME_DIR_FAR, 0.26, FLAME_LEN - 3.0, 2.0),',
    '("far_b", Mw + Vector((0.42, 0.25, 0.20)), FLAME_DIR_FAR, 0.34, 10.0, 8.0),')
rep('("near_b", Mn + Vector((-0.36, 0.18, -0.10)), FLAME_DIR_NEAR, 0.24,\n             FLAME_LEN - 3.5, 1.8)):',
    '("near_b", Mn + Vector((-0.38, 0.18, -0.10)), FLAME_DIR_NEAR, 0.30,\n             10.0, 7.0)):')
rep('FLAME_LEN, 0.55, (1.0, 0.50, 0.22), 2.4, 63)',
    '12.0, 0.80, (1.0, 0.42, 0.14), 0.0, 63)')
rep('''        if ob.name == "flame_merge":
            ramp = [(F0, base), (615, base), (632, 0.75), (645, 1.25), (F1, 1.80)]''',
'''        if ob.name == "flame_merge":
            ramp = [(F0, base), (615, base), (632, 0.75), (645, 1.25), (F1, 1.80)]
            nd = ob.data.materials[0].node_tree.nodes.get("strength")
            if nd is not None:
                for f, v in ((F0, 0.0), (615, 0.0), (632, 5.0), (645, 10.0), (F1, 14.0)):
                    nd.inputs[1].default_value = v
                    nd.inputs[1].keyframe_insert("default_value", frame=f)''')

# ---------- custom sheets become faint fill only ----------
for a, b in [
    ('(1.0, 0.26, 0.04), 4.2, seed=2.1, streak=8.0)', '(1.0, 0.26, 0.04), 0.45, seed=2.1, streak=8.0)'),
    ('(1.0, 0.26, 0.04), 3.9, seed=6.7, streak=8.5)', '(1.0, 0.26, 0.04), 0.40, seed=6.7, streak=8.5)'),
    ('(1.0, 0.62, 0.32), 3.6, seed=4.4, streak=11.0)', '(1.0, 0.62, 0.32), 0.55, seed=4.4, streak=11.0)'),
    ('(1.0, 0.62, 0.32), 3.4, seed=8.2, streak=11.0)', '(1.0, 0.62, 0.32), 0.50, seed=8.2, streak=11.0)'),
    ('(1.0, 0.34, 0.06), 0.0, seed=14.6, streak=9.0)', '(1.0, 0.34, 0.06), 0.0, seed=14.6, streak=9.0)'),
    ('_key_strength(merge, [(F0, 0.0), (615, 0.0), (632, 1.6), (645, 3.6), (F1, 5.4)])',
     '_key_strength(merge, [(F0, 0.0), (615, 0.0), (632, 0.8), (645, 1.4), (F1, 2.0)])'),
    ('_key_strength(merge_core, [(F0, 0.0), (615, 0.0), (632, 1.8), (645, 3.8), (F1, 5.4)])',
     '_key_strength(merge_core, [(F0, 0.0), (615, 0.0), (632, 0.6), (645, 1.2), (F1, 1.8)])')]:
    rep(a, b)
# halos whisper
rep('13.5, (1.0, 0.42, 0.14), 0.05, y_soft=0.60, seed=1.0)',
    '13.5, (1.0, 0.42, 0.14), 0.03, y_soft=0.60, seed=1.0)')
rep('10.5, (1.0, 0.44, 0.16), 0.04, y_soft=0.9, seed=2.0)',
    '10.5, (1.0, 0.44, 0.16), 0.02, y_soft=0.9, seed=2.0)')
rep('9.4, (1.0, 0.42, 0.14), 0.03, y_soft=0.9, seed=3.0)',
    '9.4, (1.0, 0.42, 0.14), 0.02, y_soft=0.9, seed=3.0)')
rep('10.6, (1.0, 0.60, 0.30), 0.30, y_soft=1.1, seed=4.0)',
    '10.6, (1.0, 0.60, 0.30), 0.15, y_soft=1.1, seed=4.0)')
rep('9.5, (1.0, 0.58, 0.28), 0.26, y_soft=1.1, seed=5.0)',
    '9.5, (1.0, 0.58, 0.28), 0.13, y_soft=1.1, seed=5.0)')

open(p, 'w', encoding='utf-8').write(s)
print('done')
