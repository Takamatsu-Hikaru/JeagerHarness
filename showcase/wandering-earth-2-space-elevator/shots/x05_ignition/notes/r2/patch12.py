p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()
orig = s

def rep(a, b):
    global s
    if a not in s:
        print('MISS:', a.splitlines()[0][:90])
        return
    s = s.replace(a, b, 1)

# ---- flame sheets: dense, fine streaks, brighter ----
rep('    nramp.color_ramp.elements[0].position = 0.32\n    nramp.color_ramp.elements[0].color = (0.18, 0.18, 0.18, 1)\n    nramp.color_ramp.elements[1].position = 0.72\n    nramp.color_ramp.elements[1].color = (1, 1, 1, 1)',
    '    nramp.color_ramp.elements[0].position = 0.15\n    nramp.color_ramp.elements[0].color = (0.55, 0.55, 0.55, 1)\n    nramp.color_ramp.elements[1].position = 0.85\n    nramp.color_ramp.elements[1].color = (1, 1, 1, 1)')
rep('    mapn.inputs["Scale"].default_value = (streak, 1.6, 1.0)',
    '    mapn.inputs["Scale"].default_value = (streak, 3.0, 1.0)')
# stronger strengths
rep('11.7, (1.0, 0.38, 0.11), 4.2, 0.075, 0.36, seed=2.1))',
    '11.7, (1.0, 0.38, 0.11), 6.0, 0.075, 0.36, seed=2.1))')
rep('11.3, (1.0, 0.55, 0.28), 2.4, 0.045, 0.20, seed=4.4))',
    '11.3, (1.0, 0.55, 0.28), 3.4, 0.045, 0.20, seed=4.4))')
rep('10.1, (1.0, 0.38, 0.11), 3.8, 0.070, 0.33, seed=6.7))',
    '10.1, (1.0, 0.38, 0.11), 5.4, 0.070, 0.33, seed=6.7))')
rep('9.8, (1.0, 0.55, 0.28), 2.2, 0.042, 0.18, seed=8.2))',
    '9.8, (1.0, 0.55, 0.28), 3.1, 0.042, 0.18, seed=8.2))')
rep('11.9, (1.0, 0.31, 0.07), 1.5, 0.11, 0.46, seed=11.3))',
    '11.9, (1.0, 0.31, 0.07), 2.4, 0.11, 0.46, seed=11.3))')
rep('10.3, (1.0, 0.31, 0.07), 1.4, 0.10, 0.44, seed=12.9))',
    '10.3, (1.0, 0.31, 0.07), 2.2, 0.10, 0.44, seed=12.9))')

# ---- halos much lower ----
rep('13.0, (1.0, 0.33, 0.08), 0.22, y_soft=0.55, seed=1.0))',
    '13.0, (1.0, 0.33, 0.08), 0.12, y_soft=0.55, seed=1.0))')
rep('5.2, (1.0, 0.55, 0.28), 0.08, y_soft=0.95, seed=4.0))',
    '5.2, (1.0, 0.55, 0.28), 0.03, y_soft=0.95, seed=4.0))')

# ---- smoky veils thinner, background glow lower ----
rep('vol("smoke_front_1", (0.40, 0.52), 6.2, (5, 4, 5), 0.05, (1.0, 0.72, 0.52),',
    'vol("smoke_front_1", (0.40, 0.52), 6.2, (4, 3, 4), 0.025, (1.0, 0.72, 0.52),')
rep('vol("smoke_front_2", (0.55, 0.75), 6.8, (6, 4, 4), 0.06, (1.0, 0.66, 0.44),',
    'vol("smoke_front_2", (0.55, 0.75), 6.8, (5, 3, 3), 0.030, (1.0, 0.66, 0.44),')
rep('vol("smoke_back_glow", (0.48, 0.40), 25.0, (16, 12, 12), 0.11, (1.0, 0.66, 0.44),',
    'vol("smoke_back_glow", (0.48, 0.40), 25.0, (16, 12, 12), 0.07, (1.0, 0.66, 0.44),')

# ---- left structure darker / less white ----
rep('M["machine"] = sr.mat.paint("x05_machine", (0.58, 0.55, 0.50), rough=0.5, wear=0.3)',
    'M["machine"] = sr.mat.paint("x05_machine", (0.44, 0.43, 0.39), rough=0.5, wear=0.3)')
rep('M["wall"] = sr.mat.paint("x05_wall", (0.30, 0.225, 0.16), rough=0.55, wear=0.35)',
    'M["wall"] = sr.mat.paint("x05_wall", (0.22, 0.165, 0.115), rough=0.55, wear=0.35)')
rep('world((0.27, 0.46, 7.5)), 2600.0,', 'world((0.27, 0.46, 7.5)), 1900.0,')
rep('world((0.16, 0.22, 8.5)), 3000.0,', 'world((0.16, 0.22, 8.5)), 2200.0,')
rep('world((0.10, 0.06, 13.5)), size=5.0, power=1800.0,', 'world((0.10, 0.06, 13.5)), size=5.0, power=1200.0,')

# ---- backdrop: darker lower half ----
rep('    mid.color = (0.52, 0.33, 0.19, 1)', '    mid.color = (0.42, 0.26, 0.15, 1)')
rep('ramp.color_ramp.elements[1].position = 0.95', 'ramp.color_ramp.elements[1].position = 0.88')

open(p, 'w', encoding='utf-8').write(s)
print('patched12, changed:', s != orig)
