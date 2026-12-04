p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()
orig = s

def rep(a, b):
    global s
    if a not in s:
        print('MISS:', a.splitlines()[0][:90])
        return
    s = s.replace(a, b, 1)

# narrower horizontal profile + more streak contrast
rep('''    edge.color_ramp.elements[0].position = 0.25
    edge.color_ramp.elements[0].color = (1, 1, 1, 1)
    edge.color_ramp.elements[1].position = 1.0
    edge.color_ramp.elements[1].color = (0, 0, 0, 1)''',
'''    edge.color_ramp.elements[0].position = 0.0
    edge.color_ramp.elements[0].color = (1, 1, 1, 1)
    edge.color_ramp.elements[1].position = 1.0
    edge.color_ramp.elements[1].color = (0, 0, 0, 1)
    emid = edge.color_ramp.elements.new(0.45)
    emid.color = (0.62, 0.62, 0.62, 1)''')
rep('    nramp.color_ramp.elements[0].position = 0.15\n    nramp.color_ramp.elements[0].color = (0.55, 0.55, 0.55, 1)',
    '    nramp.color_ramp.elements[0].position = 0.18\n    nramp.color_ramp.elements[0].color = (0.35, 0.35, 0.35, 1)')

# strengths down / concentrated
rep('11.7, (1.0, 0.36, 0.10), 9.0, 0.22, 0.50, seed=2.1))',
    '11.7, (1.0, 0.34, 0.08), 4.0, 0.22, 0.50, seed=2.1))')
rep('11.3, (1.0, 0.52, 0.26), 5.0, 0.12, 0.26, seed=4.4))',
    '11.3, (1.0, 0.48, 0.22), 2.4, 0.12, 0.26, seed=4.4))')
rep('10.1, (1.0, 0.36, 0.10), 8.0, 0.20, 0.46, seed=6.7))',
    '10.1, (1.0, 0.34, 0.08), 3.6, 0.20, 0.46, seed=6.7))')
rep('9.8, (1.0, 0.52, 0.26), 4.5, 0.11, 0.24, seed=8.2))',
    '9.8, (1.0, 0.48, 0.22), 2.2, 0.11, 0.24, seed=8.2))')
rep('11.9, (1.0, 0.30, 0.07), 4.0, 0.30, 0.68, seed=11.3))',
    '11.9, (1.0, 0.30, 0.06), 1.4, 0.30, 0.68, seed=11.3))')
rep('10.3, (1.0, 0.30, 0.07), 3.6, 0.28, 0.64, seed=12.9))',
    '10.3, (1.0, 0.30, 0.06), 1.2, 0.28, 0.64, seed=12.9))')

# merge smaller/less white
rep('''    merge = flame_sheet("flame_merge_body",
                        [(0.330 * W, 0.30 * H), (0.615 * W, 0.30 * H),
                         (0.660 * W, 1.05 * H), (0.280 * W, 1.05 * H)],
                        10.6, (1.0, 0.36, 0.10), 1.0, 0.10, 0.50, seed=14.6)
    for f_, v in ((F0, 0.0), (615, 0.0), (632, 1.8), (645, 4.0), (F1, 6.0)):''',
'''    merge = flame_sheet("flame_merge_body",
                        [(0.330 * W, 0.30 * H), (0.615 * W, 0.30 * H),
                         (0.650 * W, 1.05 * H), (0.285 * W, 1.05 * H)],
                        10.6, (1.0, 0.33, 0.08), 1.0, 0.10, 0.48, seed=14.6)
    for f_, v in ((F0, 0.0), (615, 0.0), (632, 1.2), (645, 2.4), (F1, 3.6)):''')
rep('''    for f_, v in ((F0, 0.0), (615, 0.0), (632, 2.2), (645, 4.6), (F1, 7.0)):''',
    '''    for f_, v in ((F0, 0.0), (615, 0.0), (632, 1.6), (645, 3.2), (F1, 4.6)):''')
rep('[(0.440 * W, 0.30 * H), (0.555 * W, 0.30 * H),\n                              (0.595 * W, 1.05 * H), (0.400 * W, 1.05 * H)],',
    '[(0.445 * W, 0.30 * H), (0.548 * W, 0.30 * H),\n                              (0.582 * W, 1.05 * H), (0.410 * W, 1.05 * H)],')

# halos lower still
rep('11.4, (1.0, 0.45, 0.15), 0.30, y_soft=0.8, seed=2.0))',
    '11.4, (1.0, 0.42, 0.12), 0.16, y_soft=0.8, seed=2.0))')
rep('9.8, (1.0, 0.48, 0.18), 0.26, y_soft=0.8, seed=3.0))',
    '9.8, (1.0, 0.44, 0.14), 0.14, y_soft=0.8, seed=3.0))')

# grade saturation slightly up
rep('SATURATION = 1.0', 'SATURATION = 1.08')

open(p, 'w', encoding='utf-8').write(s)
print('patched17, changed:', s != orig)
