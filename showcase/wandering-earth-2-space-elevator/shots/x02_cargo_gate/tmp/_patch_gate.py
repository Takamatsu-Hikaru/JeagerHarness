p = 'shots/x02_cargo_gate/build.py'
s = open(p, encoding='utf-8').read()
rep = [
    ('M["crate"] = sr.mat.paint("x02_crate", (0.24, 0.21, 0.145), rough=0.85, wear=0.25)',
     'M["crate"] = sr.mat.paint("x02_crate", (0.115, 0.10, 0.068), rough=0.85, wear=0.25)'),
    ('M["crate2"] = sr.mat.paint("x02_crate2", (0.22, 0.21, 0.16), rough=0.85)',
     'M["crate2"] = sr.mat.paint("x02_crate2", (0.085, 0.08, 0.06), rough=0.85)'),
    ('M["lamp"] = sr.mat.emit("x02_lamp", (1.0, 0.82, 0.55), 30.0)',
     'M["lamp"] = sr.mat.emit("x02_lamp", (1.0, 0.78, 0.5), 10.0)'),
    ('sr.geo.cyl("gate_emblem_disc", 0.78, 0.03, loc=(0, y, -1.33), rot=(90, 0, 0),',
     'sr.geo.cyl("gate_emblem_disc", 1.05, 0.03, loc=(0, y, -1.33), rot=(90, 0, 0),'),
    ('sr.geo.ring("gate_emblem_ring", 0.62, 0.045, loc=(0, y + 0.02, -1.33),',
     'sr.geo.ring("gate_emblem_ring", 0.86, 0.055, loc=(0, y + 0.02, -1.33),'),
    ('sr.geo.box(f"gate_emblem_blade{i}", (0.10, 0.02, 0.56),',
     'sr.geo.box(f"gate_emblem_blade{i}", (0.13, 0.02, 0.78),'),
    ('Vector((0, 0, -0.36))', 'Vector((0, 0, -0.50))'),
    ('loc=(-6.2, y + 0.02, -1.75)', 'loc=(-5.8, y + 0.02, -1.62)'),
    ('sr.geo.label("02", 0.85,', 'sr.geo.label("02", 1.05,'),
    ('sr.geo.box("left_room", (7.0, 4.0, 3.6), loc=(12.0, 30.0, 6.0), mat=M["tower"])',
     'sr.geo.box("left_room", (6.0, 4.0, 3.6), loc=(13.0, 30.0, 6.0), mat=M["tower"])'),
    ('sr.geo.box("left_room_face", (6.6, 0.2, 0.9), loc=(12.0, 32.1, 7.05), mat=M["frame_pale"])',
     'sr.geo.box("left_room_face", (5.6, 0.2, 0.9), loc=(13.0, 32.1, 7.05), mat=M["frame_pale"])'),
    ('sr.geo.box("left_room_glass", (5.6, 0.08, 1.3), loc=(12.0, 32.12, 6.15), mat=M["glass"])',
     'sr.geo.box("left_room_glass", (4.8, 0.08, 1.3), loc=(13.0, 32.12, 6.15), mat=M["glass"])'),
    ('sr.geo.box("left_room_sill", (5.8, 0.12, 0.45), loc=(12.0, 32.15, 5.5), mat=M["wall_pale"])',
     'sr.geo.box("left_room_sill", (5.0, 0.12, 0.45), loc=(13.0, 32.15, 5.5), mat=M["wall_pale"])'),
    ('sr.geo.box("left_room_band", (5.8, 0.12, 0.20), loc=(12.0, 32.15, 6.82), mat=M["frame_pale"])',
     'sr.geo.box("left_room_band", (5.0, 0.12, 0.20), loc=(13.0, 32.15, 6.82), mat=M["frame_pale"])'),
    ('loc=(9.5 + i * 1.15, 32.18, 6.15),', 'loc=(10.6 + i * 1.0, 32.18, 6.15),'),
]
for a, b in rep:
    if a not in s:
        raise SystemExit('MISS: ' + a[:80])
    s = s.replace(a, b)
open(p, 'w', encoding='utf-8').write(s)
print('ok')
