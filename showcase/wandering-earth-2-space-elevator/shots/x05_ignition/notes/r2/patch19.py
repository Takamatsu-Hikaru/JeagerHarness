p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()
orig = s

def rep(a, b):
    global s
    if a not in s:
        print('MISS:', a.splitlines()[0][:90])
        return
    s = s.replace(a, b, 1)

# left machine/arm less blown
rep('M["machine"] = sr.mat.paint("x05_machine", (0.48, 0.50, 0.48), rough=0.5, wear=0.3)',
    'M["machine"] = sr.mat.paint("x05_machine", (0.36, 0.375, 0.36), rough=0.5, wear=0.3)')
rep('''    L = sr.light.area("left_cool", world((0.02, 0.04, 10.0)),
                      world((0.15, 0.28, 12.5)), size=9.0, power=3400.0,
                      rgb=(0.72, 0.80, 0.84))''',
'''    L = sr.light.area("left_cool", world((0.02, 0.04, 10.0)),
                      world((0.15, 0.28, 12.5)), size=9.0, power=1700.0,
                      rgb=(0.72, 0.80, 0.84))''')
rep('world((0.16, 0.22, 8.5)), 1900.0,\n                       (1.0, 0.76, 0.60), radius=3.2)',
    'world((0.16, 0.22, 8.5)), 1400.0,\n                       (1.0, 0.76, 0.60), radius=3.2)')

# softer sky bottom fade
rep('    ramp.color_ramp.elements[1].position = 0.78',
    '    ramp.color_ramp.elements[1].position = 0.96')

# strut: brighter top edge, slightly wider
rep('objs.append(beam("pod_strut", (0.600, 0.165, 11.20), (0.447, 0.558, 8.55),\n                     0.07, 0.12, M["rim2"]))',
    'objs.append(beam("pod_strut", (0.600, 0.165, 11.20), (0.447, 0.558, 8.55),\n                     0.10, 0.16, M["rim2"]))')

open(p, 'w', encoding='utf-8').write(s)
print('patched19, changed:', s != orig)
