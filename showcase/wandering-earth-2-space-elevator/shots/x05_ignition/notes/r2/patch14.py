p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()
orig = s

def rep(a, b):
    global s
    if a not in s:
        print('MISS:', a.splitlines()[0][:90])
        return
    s = s.replace(a, b, 1)

# ---- grade: less orange cast, slightly less saturation ----
rep('''            node.inputs["Color Lift"].default_value = (0.91, 0.93, 0.97, 1.0)
            node.inputs["Color Gamma"].default_value = (1.02, 1.00, 0.96, 1.0)
            node.inputs["Color Gain"].default_value = (1.06, 1.00, 0.90, 1.0)''',
'''            node.inputs["Color Lift"].default_value = (0.93, 0.95, 0.98, 1.0)
            node.inputs["Color Gamma"].default_value = (1.01, 1.00, 0.98, 1.0)
            node.inputs["Color Gain"].default_value = (1.02, 1.00, 0.96, 1.0)''')
rep('SATURATION = 1.12', 'SATURATION = 1.0')

# ---- neutral wall / machine, less saturated lights ----
rep('M["wall"] = sr.mat.paint("x05_wall", (0.22, 0.165, 0.115), rough=0.55, wear=0.35)',
    'M["wall"] = sr.mat.paint("x05_wall", (0.24, 0.215, 0.18), rough=0.55, wear=0.35)')
rep('M["machine"] = sr.mat.paint("x05_machine", (0.44, 0.43, 0.39), rough=0.5, wear=0.3)',
    'M["machine"] = sr.mat.paint("x05_machine", (0.46, 0.47, 0.44), rough=0.5, wear=0.3)')
rep('world((0.27, 0.46, 7.5)), 1900.0,\n                       (1.0, 0.55, 0.30), radius=3.2)',
    'world((0.27, 0.46, 7.5)), 1600.0,\n                       (1.0, 0.72, 0.52), radius=3.2)')
rep('world((0.16, 0.22, 8.5)), 2200.0,\n                       (1.0, 0.62, 0.40), radius=3.2)',
    'world((0.16, 0.22, 8.5)), 1900.0,\n                       (1.0, 0.76, 0.60), radius=3.2)')
rep('''    # warm side light so the right smoke has lit/shadow sides
    L = sr.light.point("smoke_side", world((0.68, 0.42, 12.0)), 3600.0,
                       (1.0, 0.68, 0.48), radius=3.5)''',
'''    # cool grey fill on the left structure (keeps it from going orange)
    L = sr.light.area("left_cool", world((0.05, 0.10, 11.0)),
                      world((0.17, 0.30, 12.5)), size=8.0, power=1600.0,
                      rgb=(0.72, 0.80, 0.84))
    L.data.use_shadow = False
    lights.append(L)
    # warm side light so the right smoke has lit/shadow sides
    L = sr.light.point("smoke_side", world((0.68, 0.42, 12.0)), 2400.0,
                       (1.0, 0.78, 0.62), radius=3.5)''')

# ---- right smoke greyer, slightly darker ----
rep('vol("smoke_pale_right", (0.86, 0.55), 16.0, (8, 6, 4), 0.42, (0.80, 0.78, 0.72),\n        ns=1.15, ms=0.45, seed=11)',
    'vol("smoke_pale_right", (0.86, 0.55), 16.0, (8, 6, 4), 0.42, (0.72, 0.72, 0.70),\n        ns=1.15, ms=0.35, seed=11)')
rep('vol("smoke_pale_right2", (0.88, 0.44), 21.0, (7, 4, 2.5), 0.30, (0.76, 0.75, 0.70),\n        ns=1.25, ms=0.45, seed=12)',
    'vol("smoke_pale_right2", (0.88, 0.44), 21.0, (7, 4, 2.5), 0.30, (0.70, 0.71, 0.69),\n        ns=1.25, ms=0.35, seed=12)')

# ---- fire grows brighter toward the end ----
rep('''    sheets.append(merge)
    return sheets''',
'''    sheets.append(merge)
    # brightness growth through the shot
    for ob in sheets:
        if ob.name == "flame_merge_body":
            continue
        nd = ob.data.materials[0].node_tree.nodes.get("strength")
        if nd:
            base = nd.inputs[1].default_value
            for f_, mul in ((F0, 1.0), (630, 1.2), (645, 1.55), (F1, 1.9)):
                nd.inputs[1].default_value = base * mul
                nd.inputs[1].keyframe_insert("default_value", frame=f_)
    return sheets''')

# ---- merged white-pink core late in the shot ----
rep('''    sheets.append(merge)
    # brightness growth''',
'''    merge_core = flame_sheet("flame_merge_core",
                             [(0.455 * W, 0.30 * H), (0.545 * W, 0.30 * H),
                              (0.575 * W, 1.05 * H), (0.420 * W, 1.05 * H)],
                             10.9, (1.0, 0.62, 0.42), 1.0, 0.06, 0.20, seed=16.2)
    for f_, v in ((F0, 0.0), (615, 0.0), (632, 1.4), (645, 2.8), (F1, 3.8)):
        nd = merge_core.data.materials[0].node_tree.nodes.get("strength")
        if nd:
            nd.inputs[1].default_value = v
            nd.inputs[1].keyframe_insert("default_value", frame=f_)
    sheets.append(merge_core)
    sheets.append(merge)
    # brightness growth''')

# ---- plume width growth stronger late ----
rep('''        ramp = [(F0, base), (610, base + 0.15), (630, base + 0.45),
                (645, base + 0.85), (F1, base + 1.05)]
        if ob.name == "flame_merge":
            ramp = [(F0, base), (615, base), (632, 0.55), (645, 1.05), (F1, 1.35)]''',
'''        ramp = [(F0, base), (610, base + 0.15), (630, base + 0.55),
                (645, base + 1.15), (F1, base + 1.45)]
        if ob.name == "flame_merge":
            ramp = [(F0, base), (615, base), (632, 0.65), (645, 1.35), (F1, 2.0)]''')

open(p, 'w', encoding='utf-8').write(s)
print('patched14, changed:', s != orig)
