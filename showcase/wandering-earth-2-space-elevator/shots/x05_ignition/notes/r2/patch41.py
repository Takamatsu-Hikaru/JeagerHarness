p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()


def rep(a, b, n=1):
    global s
    if a not in s:
        print('MISS:', a[:110])
        return
    s = s.replace(a, b, n)


# ---------- bells: no solid throat discs; the flame fills the mouth ----------
rep('''    # hot throat dish inside the lip band, then a hotter small core
    objs.append(_disc_at(f"noz_throat_{nm}", R * 0.60, M0 - axis * 0.070, axis,
                         M["throat_grad"], 48))
    objs.append(_disc_at(f"noz_core_{nm}", R * 0.26, M0 - axis * 0.085, axis, M["hot_core"], 40))''',
'''    # a small dim hot dish deep inside the bell, mostly covered by the flame
    objs.append(_disc_at(f"noz_throat_{nm}", R * 0.42, M0 - axis * 0.10, axis,
                         M["throat_grad"], 40))''')

# ---------- fire: orange body more present, merge less overwhelming ----------
rep('(1.0, 0.30, 0.05), 0.9, seed=2.1, streak=8.0)', '(1.0, 0.28, 0.04), 1.7, seed=2.1, streak=8.0)')
rep('(1.0, 0.30, 0.05), 0.85, seed=6.7, streak=8.5)', '(1.0, 0.28, 0.04), 1.6, seed=6.7, streak=8.5)')
rep('[(0.345 * W, 0.240 * H), (0.615 * W, 0.240 * H),\n                         (0.690 * W, 1.06 * H), (0.245 * W, 1.06 * H)]',
    '[(0.360 * W, 0.300 * H), (0.600 * W, 0.300 * H),\n                         (0.680 * W, 1.06 * H), (0.252 * W, 1.06 * H)]')
rep('_key_strength(merge, [(F0, 0.0), (615, 0.0), (632, 0.9), (645, 1.6), (F1, 2.4)])',
    '_key_strength(merge, [(F0, 0.0), (615, 0.0), (632, 0.7), (645, 1.3), (F1, 2.0)])')
rep('_key_strength(merge_core, [(F0, 0.0), (615, 0.0), (632, 0.7), (645, 1.4), (F1, 2.0)])',
    '_key_strength(merge_core, [(F0, 0.0), (615, 0.0), (632, 0.7), (645, 1.3), (F1, 1.8)])')

# ---------- drop the big sky card; strengthen the backdrop teal instead ----------
start = s.index('def build_cloud_cards():')
end = s.index('# ---------------------------------------------------------------------------------------------\n# smoke / haze volumes')
s = s[:start] + '''def build_cloud_cards():
    return []


''' + s[end:]
rep('tealcol.outputs[0].default_value = (0.19, 0.40, 0.35, 1)',
    'tealcol.outputs[0].default_value = (0.10, 0.40, 0.34, 1)')
rep('''    for f, col in ((F0, (0.19, 0.40, 0.35, 1)), (618, (0.24, 0.39, 0.33, 1)),
                   (640, (0.38, 0.34, 0.26, 1)), (F1, (0.44, 0.38, 0.28, 1))):''',
'''    for f, col in ((F0, (0.10, 0.40, 0.34, 1)), (618, (0.16, 0.38, 0.31, 1)),
                   (640, (0.34, 0.31, 0.23, 1)), (F1, (0.42, 0.36, 0.26, 1))):''')
rep('    tealmask = mnode(\'MULTIPLY\', tx, ty, (-950, -260))',
    '    tealmask = mnode(\'MULTIPLY\', mnode(\'MULTIPLY\', tx, ty), 1.35, (-950, -260))')
# move the right-mid smoke down so the sky stays clear
rep('    vol("smoke_right_mid", (0.92, 0.38), 22.0, (8.5, 6, 5.5), 0.22, (0.70, 0.70, 0.67),',
    '    vol("smoke_right_mid", (0.94, 0.46), 22.0, (8.5, 6, 5.5), 0.20, (0.70, 0.70, 0.67),')

open(p, 'w', encoding='utf-8').write(s)
print('done')
