p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()


def rep(a, b, n=1):
    global s
    if a not in s:
        print('MISS:', a[:110])
        return
    s = s.replace(a, b, n)


# far core narrower (formatted line was different)
rep('(0.487 * W, 0.190 * H), (0.521 * W, 0.190 * H)', '(0.487 * W, 0.190 * H), (0.517 * W, 0.190 * H)')
rep('(0.505 * W, 1.06 * H), (0.452 * W, 1.06 * H)', '(0.486 * W, 1.06 * H), (0.452 * W, 1.06 * H)')

# merge wall wider and stronger (reference end frame is a broad bright wall)
rep('[(0.360 * W, 0.240 * H), (0.600 * W, 0.240 * H),\n                         (0.668 * W, 1.06 * H), (0.262 * W, 1.06 * H)]',
    '[(0.345 * W, 0.240 * H), (0.615 * W, 0.240 * H),\n                         (0.690 * W, 1.06 * H), (0.245 * W, 1.06 * H)]')
rep('[(0.430 * W, 0.230 * H), (0.562 * W, 0.230 * H),\n                              (0.600 * W, 1.06 * H), (0.392 * W, 1.06 * H)]',
    '[(0.425 * W, 0.230 * H), (0.570 * W, 0.230 * H),\n                              (0.625 * W, 1.06 * H), (0.360 * W, 1.06 * H)]')
rep('_key_strength(merge, [(F0, 0.0), (615, 0.0), (632, 1.0), (645, 2.2), (F1, 3.4)])',
    '_key_strength(merge, [(F0, 0.0), (615, 0.0), (632, 1.2), (645, 2.8), (F1, 4.2)])')
rep('_key_strength(merge_core, [(F0, 0.0), (615, 0.0), (632, 1.6), (645, 3.4), (F1, 4.6)])',
    '_key_strength(merge_core, [(F0, 0.0), (615, 0.0), (632, 1.8), (645, 3.8), (F1, 5.4)])')

# grade: warmer, more saturated, plus a light warm shadow lift in the compositor
rep('SATURATION = 1.12', 'SATURATION = 1.22')
rep('''            node.inputs["Color Lift"].default_value = (1.080, 1.070, 1.075, 1.0)
            node.inputs["Color Gamma"].default_value = (1.020, 1.000, 0.985, 1.0)
            node.inputs["Color Gain"].default_value = (1.055, 1.000, 0.920, 1.0)''',
'''            node.inputs["Color Lift"].default_value = (1.090, 1.070, 1.050, 1.0)
            node.inputs["Color Gamma"].default_value = (1.030, 1.000, 0.965, 1.0)
            node.inputs["Color Gain"].default_value = (1.080, 1.000, 0.885, 1.0)''')
rep('''def build_comp(sc):
    nt = sr.comp.setup(sc, glow=GLOW, grade="neutral", vignette=VIGNETTE, grain=GRAIN,
                       exposure=EXPOSURE, saturation=SATURATION)''',
'''def build_comp(sc):
    nt = sr.comp.setup(sc, glow=GLOW, grade="neutral", vignette=VIGNETTE, grain=GRAIN,
                       exposure=EXPOSURE, saturation=SATURATION)
    # warm atmospheric lift in the shadows: constant haze added before the composite
    comp = next((n for n in nt.nodes if n.type == 'COMPOSITE'), None)
    if comp is not None and comp.inputs["Image"].links:
        src = comp.inputs["Image"].links[0].from_socket
        fog = nt.nodes.new("ShaderNodeMixRGB"); fog.blend_type = 'ADD'
        fog.inputs["Fac"].default_value = 1.0
        fog.inputs["Color2"].default_value = (0.040, 0.026, 0.013, 1.0)
        fog.inputs["Color1"].default_value = (0.0, 0.0, 0.0, 1.0)
        fog.location = (comp.location.x - 250, comp.location.y + 120)
        nt.links.new(src, fog.inputs[1])
        nt.links.new(fog.outputs[0], comp.inputs["Image"])''')

# cloud cards a little less pale where they flatten the frame
rep('c("cl_right_mid", (0.70 * Wp, 0.20 * Hp, 1.02 * Wp, 0.62 * Hp), 26.0,\n      (0.68, 0.67, 0.63), 0.66, 2.2, 3.0, (0.5, 0.5), warm=(0.60, 0.52, 0.42))',
    'c("cl_right_mid", (0.70 * Wp, 0.20 * Hp, 1.02 * Wp, 0.62 * Hp), 26.0,\n      (0.66, 0.64, 0.59), 0.60, 2.2, 3.0, (0.5, 0.5), warm=(0.58, 0.50, 0.40))')

open(p, 'w', encoding='utf-8').write(s)
print('done')
