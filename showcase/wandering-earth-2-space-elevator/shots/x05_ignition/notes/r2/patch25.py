p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()


def rep(a, b, n=1):
    global s
    if a not in s:
        print('MISS:', a[:100])
        return
    s = s.replace(a, b, n)


# bells in front of the plate so the throat is never cut by it
rep('NOZ_FAR = dict(c=(0.501, 0.199), r=0.0455, depth=11.75, R=0.70)',
    'NOZ_FAR = dict(c=(0.501, 0.199), r=0.0455, depth=10.85, R=0.65)')
rep('NOZ_NEAR = dict(c=(0.392, 0.358), r=0.0370, depth=10.50, R=0.52)',
    'NOZ_NEAR = dict(c=(0.392, 0.358), r=0.0370, depth=9.75, R=0.48)')
rep('BELL_LEN = 0.55', 'BELL_LEN = 0.50')

# flame sheet tops follow the new mouth depths
rep('[11.7, 11.7, 3.2, 3.2], (1.0, 0.30, 0.055), 2.6, seed=2.1, streak=8.0)',
    '[10.85, 10.85, 3.2, 3.2], (1.0, 0.26, 0.04), 3.0, seed=2.1, streak=8.0)')
rep('[11.6, 11.6, 3.0, 3.0], (1.0, 0.58, 0.26), 2.0, seed=4.4, streak=11.0)',
    '[10.75, 10.75, 3.0, 3.0], (1.0, 0.54, 0.22), 1.9, seed=4.4, streak=11.0)')
rep('[10.5, 10.5, 2.8, 2.8], (1.0, 0.30, 0.055), 2.4, seed=6.7, streak=8.5)',
    '[9.75, 9.75, 2.8, 2.8], (1.0, 0.26, 0.04), 2.8, seed=6.7, streak=8.5)')
rep('[10.4, 10.4, 2.7, 2.7], (1.0, 0.58, 0.26), 1.9, seed=8.2, streak=11.0)',
    '[9.65, 9.65, 2.7, 2.7], (1.0, 0.54, 0.22), 1.8, seed=8.2, streak=11.0)')
rep('[11.9, 11.9, 3.6, 3.6], (1.0, 0.30, 0.06), 0.6, 11.3, 6.0)',
    '[11.1, 11.1, 3.6, 3.6], (1.0, 0.26, 0.045), 0.7, 11.3, 6.0)')
rep('[10.7, 10.7, 3.2, 3.2], (1.0, 0.30, 0.06), 0.55, 12.9, 6.0))):',
    '[9.9, 9.9, 3.2, 3.2], (1.0, 0.26, 0.045), 0.65, 12.9, 6.0))):')
rep('[11.3, 11.3, 2.9, 2.9], (1.0, 0.42, 0.13), 0.0, seed=14.6, streak=9.0)',
    '[10.8, 10.8, 2.9, 2.9], (1.0, 0.36, 0.09), 0.0, seed=14.6, streak=9.0)')
rep('[11.2, 11.2, 2.8, 2.8], (1.0, 0.66, 0.38), 0.0, seed=16.2, streak=12.0)',
    '[10.7, 10.7, 2.8, 2.8], (1.0, 0.60, 0.28), 0.0, seed=16.2, streak=12.0)')
# far column leans less to the left
rep('(0.540 * W, 1.06 * H), (0.398 * W, 1.06 * H)],\n                           [10.85',
    '(0.565 * W, 1.06 * H), (0.415 * W, 1.06 * H)],\n                           [10.85')
rep('(0.489 * W, 1.06 * H), (0.435 * W, 1.06 * H)],\n                           [10.75',
    '(0.505 * W, 1.06 * H), (0.452 * W, 1.06 * H)],\n                           [10.75')

# mouth halos at the new depths/sizes
rep('''    cards.append(glow_card("halo_mouth_far", [(0.448 * W, 0.150 * H), (0.556 * W, 0.150 * H),
                                             (0.566 * W, 0.275 * H), (0.438 * W, 0.275 * H)],
                           11.2, (1.0, 0.66, 0.36), 0.42, y_soft=1.0, seed=4.0))
    cards.append(glow_card("halo_mouth_near", [(0.344 * W, 0.315 * H), (0.444 * W, 0.315 * H),
                                              (0.452 * W, 0.425 * H), (0.336 * W, 0.425 * H)],
                           10.0, (1.0, 0.62, 0.32), 0.32, y_soft=1.0, seed=5.0))''',
'''    cards.append(glow_card("halo_mouth_far", [(0.448 * W, 0.150 * H), (0.556 * W, 0.150 * H),
                                             (0.566 * W, 0.275 * H), (0.438 * W, 0.275 * H)],
                           10.6, (1.0, 0.60, 0.30), 0.35, y_soft=1.0, seed=4.0))
    cards.append(glow_card("halo_mouth_near", [(0.344 * W, 0.315 * H), (0.444 * W, 0.315 * H),
                                              (0.452 * W, 0.425 * H), (0.336 * W, 0.425 * H)],
                           9.5, (1.0, 0.58, 0.28), 0.28, y_soft=1.0, seed=5.0))''')
# fire halo depths follow
rep('11.0, (1.0, 0.52, 0.22), 0.07, y_soft=0.9, seed=2.0)',
    '10.5, (1.0, 0.52, 0.22), 0.07, y_soft=0.9, seed=2.0)')
rep('9.8, (1.0, 0.50, 0.20), 0.06, y_soft=0.9, seed=3.0)',
    '9.4, (1.0, 0.50, 0.20), 0.06, y_soft=0.9, seed=3.0)')

# lights ride the new mouths
rep('p = world((spec["c"][0], spec["c"][1] + 0.04, spec["depth"] - 0.55))',
    'p = world((spec["c"][0], spec["c"][1] + 0.04, spec["depth"] - 0.35))')

# saturation a touch up, fire solid hotter
rep('SATURATION = 1.04', 'SATURATION = 1.12')
rep('M["hot"] = sr.mat.emit("x05_throat", (1.0, 0.72, 0.50), 8.0)',
    'M["hot"] = sr.mat.emit("x05_throat", (1.0, 0.62, 0.32), 7.0)')
rep('M["hot_core"] = sr.mat.emit("x05_throat_core", (1.0, 0.88, 0.74), 14.0)',
    'M["hot_core"] = sr.mat.emit("x05_throat_core", (1.0, 0.82, 0.60), 12.0)')

open(p, 'w', encoding='utf-8').write(s)
print('done')
