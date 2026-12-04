p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()
orig = s

def rep(a, b):
    global s
    if a not in s:
        print('MISS:', a.splitlines()[0][:90])
        return
    s = s.replace(a, b, 1)

# name the strength multiplier so it can be keyframed
rep('    m3 = nt.nodes.new("ShaderNodeMath"); m3.operation = \'MULTIPLY\'; m3.location = (500, 60)',
    '    m3 = nt.nodes.new("ShaderNodeMath"); m3.label = "strength"; m3.operation = \'MULTIPLY\'; m3.location = (500, 60)')

# extra wide fill sheets + central merge sheet, added to build_fire_sheets
rep('''    return sheets


def build_fire_halos():''',
'''    # extra wide low-strength fills so the columns read dense rather than as thin strands
    sheets.append(flame_sheet("flame_fill_far",
                              [(0.430 * W, 0.15 * H), (0.585 * W, 0.15 * H),
                               (0.650 * W, 1.05 * H), (0.360 * W, 1.05 * H)],
                              11.9, (1.0, 0.31, 0.07), 1.5, 0.11, 0.46, seed=11.3))
    sheets.append(flame_sheet("flame_fill_near",
                              [(0.315 * W, 0.32 * H), (0.450 * W, 0.32 * H),
                               (0.500 * W, 1.05 * H), (0.255 * W, 1.05 * H)],
                              10.3, (1.0, 0.31, 0.07), 1.4, 0.10, 0.44, seed=12.9))
    # merged wall of fire late in the shot
    merge = flame_sheet("flame_merge_body",
                        [(0.345 * W, 0.30 * H), (0.600 * W, 0.30 * H),
                         (0.650 * W, 1.05 * H), (0.290 * W, 1.05 * H)],
                        10.6, (1.0, 0.38, 0.12), 1.0, 0.10, 0.46, seed=14.6)
    for f_, v in ((F0, 0.0), (615, 0.0), (632, 1.2), (645, 2.6), (F1, 3.4)):
        nd = merge.data.materials[0].node_tree.nodes.get("strength")
        if nd:
            nd.inputs[1].default_value = v
            nd.inputs[1].keyframe_insert("default_value", frame=f_)
    sheets.append(merge)
    return sheets


def build_fire_halos():''')

# plume narrower/less white
rep('("far", Mw, FLAME_DIR_FAR, 0.55, FLAME_LEN + 1.5, 14.0),',
    '("far", Mw, FLAME_DIR_FAR, 0.48, FLAME_LEN + 1.5, 11.0),')
rep('("near", Mn, FLAME_DIR_NEAR, 0.50, FLAME_LEN, 12.0),',
    '("near", Mn, FLAME_DIR_NEAR, 0.44, FLAME_LEN, 9.5),')

# ---- smoke: more structure, less self-glow, extra lobes ----
rep('vol("smoke_pale_right", (0.86, 0.55), 16.0, (8, 6, 4), 0.34, (0.80, 0.78, 0.72),\n        ns=0.95, ms=0.85, seed=11)',
    'vol("smoke_pale_right", (0.86, 0.55), 16.0, (8, 6, 4), 0.42, (0.80, 0.78, 0.72),\n        ns=1.15, ms=0.45, seed=11)')
rep('vol("smoke_pale_right2", (0.88, 0.44), 21.0, (7, 4, 2.5), 0.22, (0.76, 0.75, 0.70),\n        ns=1.05, ms=0.85, seed=12)',
    'vol("smoke_pale_right2", (0.88, 0.44), 21.0, (7, 4, 2.5), 0.30, (0.76, 0.75, 0.70),\n        ns=1.25, ms=0.45, seed=12)')
rep('''    vol("smoke_right_low", (0.90, 0.70), 11.5, (6, 4, 4), 0.28, (0.55, 0.50, 0.45),
        ns=1.2, ms=0.55, seed=13)''',
'''    vol("smoke_right_low", (0.90, 0.70), 11.5, (6, 4, 4), 0.28, (0.55, 0.50, 0.45),
        ns=1.4, ms=0.30, seed=13)
    vol("smoke_right_mid", (0.74, 0.28), 18.0, (5, 4, 3), 0.34, (0.82, 0.79, 0.72),
        ns=1.3, ms=0.40, seed=22)
    vol("smoke_right_lobe", (0.96, 0.52), 12.0, (4, 4, 4), 0.38, (0.66, 0.60, 0.53),
        ns=1.45, ms=0.35, seed=23)''')

# light to sculpt the right smoke
rep('''    # cool sky fill from the upper right''',
'''    # warm side light so the right smoke has lit/shadow sides
    L = sr.light.point("smoke_side", world((0.68, 0.42, 12.0)), 3600.0,
                       (1.0, 0.68, 0.48), radius=3.5)
    L.data.use_shadow = False
    lights.append(L)
    # cool sky fill from the upper right''')

open(p, 'w', encoding='utf-8').write(s)
print('patched11, changed:', s != orig)
