p = 'shots/x02_cargo_gate/build.py'
s = open(p, encoding='utf-8').read()
rep = [
    # hide asset number strips, they read light-on-dark in the film
    ('    for n in ("cargo_plates_py", "plate_markings_py"):',
     '    for n in ("cargo_plates_py", "plate_markings_py", "number_strips_py"):'),
    # gate / interior tones
    ('M["gate"] = sr.mat.paint("x02_gate", (0.078, 0.086, 0.078), rough=0.62, wear=0.38)',
     'M["gate"] = sr.mat.paint("x02_gate", (0.060, 0.066, 0.060), rough=0.62, wear=0.38)'),
    ('M["cargo_dark"] = sr.mat.paint("x02_cargo_dark", (0.038, 0.027, 0.018), rough=0.95)',
     'M["cargo_dark"] = sr.mat.paint("x02_cargo_dark", (0.060, 0.038, 0.022), rough=0.95)'),
    # dark band under the gate bevel is wider
    ('sr.geo.box("gate_band", (14.4, 0.03, 0.42), loc=(0, GATE_Y1 + 0.01, -0.32), mat=M["gate_dark"])',
     'sr.geo.box("gate_band", (14.4, 0.03, 0.62), loc=(0, GATE_Y1 + 0.01, -0.42), mat=M["gate_dark"])\n    sr.geo.box("gate_band2", (14.4, 0.02, 0.18), loc=(0, GATE_Y1 + 0.01, -0.95), mat=M["gate_dark"])'),
    # lifts darker
    ('            parts.append(sr.geo.box(f"{name}_mast{sx}", (0.14, 0.14, 1.55),\n                                    loc=(sx * 0.62, 0, 0.95), mat=M["rail_pale"]))',
     '            parts.append(sr.geo.box(f"{name}_mast{sx}", (0.14, 0.14, 1.55),\n                                    loc=(sx * 0.62, 0, 0.95), mat=M["rail"]))'),
    ('        parts.append(sr.geo.box(f"{name}_topbar", (1.5, 0.14, 0.12), loc=(0, 0, 1.7),\n                                mat=M["rail_pale"]))',
     '        parts.append(sr.geo.box(f"{name}_topbar", (1.5, 0.14, 0.12), loc=(0, 0, 1.7),\n                                mat=M["rail"]))'),
]
for a, b in rep:
    if a not in s:
        raise SystemExit('MISS: ' + a[:80])
    s = s.replace(a, b)

# build custom number strips inside build_cargo_bay (called after the asset is loaded)
marker = '''    # dark mech boxes at the bottom corners'''
add = '''    # number strips at the cargo-band sides: dark plate, pale numerals (as in the film)
    for sx in (1, -1):
        sr.geo.box(f"numstrip_{sx}", (1.05, 0.22, 5.15), loc=(sx * 7.78, 15.11, 2.12),
                   mat=M["gate_dark"])
        for j, t in enumerate(("2", "3", "5", "7")):
            zz = (3.55, 2.95, 2.35, 0.7)[j]
            sr.geo.label(t, 0.34, loc=(sx * 7.78, 15.24, zz), rot=(90, 0, 180),
                         mat=M["step_edge"], font=r"C:\\Windows\\Fonts\\arialbd.ttf")
    # dark mech boxes at the bottom corners'''
if marker not in s:
    raise SystemExit('marker missing')
s = s.replace(marker, add)
open(p, 'w', encoding='utf-8').write(s)
print('ok')
