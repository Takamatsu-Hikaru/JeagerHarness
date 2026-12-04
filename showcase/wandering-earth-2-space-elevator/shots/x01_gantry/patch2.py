"""One-off patch of build.py (pass 2)."""
p = r"D:\Craft\projects\shot-replica\shots\x01_gantry\build.py"
s = open(p, encoding='utf-8').read()
rep = [
 ('MAT["boom"] = sr.mat.paint("boom_bluegrey", (0.030, 0.040, 0.046), rough=0.42, wear=0.6)',
  'MAT["boom"] = sr.mat.paint("boom_bluegrey", (0.010, 0.014, 0.017), rough=0.44, wear=0.6)'),
 ('MAT["boom2"] = sr.mat.paint("boom_bluegrey2", (0.042, 0.055, 0.060), rough=0.45, wear=0.55)',
  'MAT["boom2"] = sr.mat.paint("boom_bluegrey2", (0.016, 0.022, 0.025), rough=0.46, wear=0.55)'),
 ('MAT["brace"] = sr.mat.paint("boom_brace", (0.105, 0.118, 0.118), rough=0.42, wear=0.45)',
  'MAT["brace"] = sr.mat.paint("boom_brace", (0.030, 0.037, 0.038), rough=0.44, wear=0.45)'),
 ('MAT["glass"] = sr.mat.paint("bridge_glass", (0.048, 0.068, 0.060), rough=0.28, wear=0.1)',
  'MAT["glass"] = sr.mat.paint("bridge_glass", (0.026, 0.042, 0.036), rough=0.36, wear=0.1)'),
 ('MAT["bridge_frame"] = sr.mat.paint("bridge_frame", (0.175, 0.19, 0.175), rough=0.6, wear=0.4)',
  'MAT["bridge_frame"] = sr.mat.paint("bridge_frame", (0.115, 0.128, 0.118), rough=0.6, wear=0.4)'),
 ('MAT["bridge_top"] = sr.mat.paint("bridge_top", (0.30, 0.32, 0.29), rough=0.55, wear=0.35)',
  'MAT["bridge_top"] = sr.mat.paint("bridge_top", (0.22, 0.235, 0.21), rough=0.55, wear=0.35)'),
 ('MAT["module"] = sr.mat.paint("module_grey", (0.55, 0.57, 0.52), rough=0.6, wear=0.25)',
  'MAT["module"] = sr.mat.paint("module_grey", (0.48, 0.50, 0.46), rough=0.6, wear=0.25)'),
 ('MAT["crate_white"] = sr.mat.paint("crate_white", (0.24, 0.25, 0.215), rough=0.75, wear=0.45)',
  'MAT["crate_white"] = sr.mat.paint("crate_white", (0.16, 0.175, 0.150), rough=0.78, wear=0.5)'),
 ('MAT["crate_cream"] = sr.mat.paint("crate_cream", (0.35, 0.35, 0.30), rough=0.7, wear=0.4)',
  'MAT["crate_cream"] = sr.mat.paint("crate_cream", (0.24, 0.245, 0.21), rough=0.72, wear=0.45)'),
 ('MAT["rail_lt"] = sr.mat.paint("rail_light", (0.24, 0.25, 0.235), rough=0.6, wear=0.35)',
  'MAT["rail_lt"] = sr.mat.paint("rail_light", (0.14, 0.15, 0.142), rough=0.62, wear=0.4)'),
 ('MAT["suit"] = sr.mat.paint("crew_suit", (0.135, 0.135, 0.110), rough=0.85, wear=0.6)',
  'MAT["suit"] = sr.mat.paint("crew_suit", (0.085, 0.088, 0.072), rough=0.88, wear=0.6)'),
 ('''for i in range(9):
    z = 0.9 + i * 2.35
    beam(f"pylon_xa{i}", (pyl_x0 + 0.18, 26.70, z), (pyl_x1 - 0.18, 26.70, z + 2.25),
         0.13, 0.20, M["brace"])
    beam(f"pylon_xb{i}", (pyl_x1 - 0.18, 26.70, z), (pyl_x0 + 0.18, 26.70, z + 2.25),
         0.13, 0.20, M["brace"])
    sr.geo.box(f"pylon_strut{i}", (pyl_x1 - pyl_x0 - 0.2, 0.16, 0.13),
               loc=((pyl_x0 + pyl_x1) / 2, 26.72, z), mat=M["brace"])''',
  '''for i in range(6):
    z = 7.6 + i * 2.35
    beam(f"pylon_xa{i}", (pyl_x0 + 0.18, 26.70, z), (pyl_x1 - 0.18, 26.70, z + 2.25),
         0.10, 0.17, M["brace"])
    beam(f"pylon_xb{i}", (pyl_x1 - 0.18, 26.70, z), (pyl_x0 + 0.18, 26.70, z + 2.25),
         0.10, 0.17, M["brace"])
    sr.geo.box(f"pylon_strut{i}", (pyl_x1 - pyl_x0 - 0.2, 0.14, 0.11),
               loc=((pyl_x0 + pyl_x1) / 2, 26.72, z), mat=M["brace"])'''),
 ('''d0 = 7.5
p0 = world_at(470, -30, d0)
p1 = world_at(128, 305, d0)
beam("fg_diagonal", p0, p1, 0.34, 0.46, M["fg_dark"], bevel=0.02).visible_shadow = False
p2 = world_at(520, -55, 7.0)
p3 = world_at(300, 20, 7.0)
beam("fg_diag2", p2, p3, 0.55, 0.5, M["fg_dark"]).visible_shadow = False
p4 = world_at(-20, 8, 8.5)
p5 = world_at(690, 30, 8.5)
beam("fg_top", p4, p5, 0.55, 0.34, M["fg_dark"]).visible_shadow = False
# a second dark member entering top-right of centre (ref shows a blurred arm above the bridge)
p6 = world_at(760, -40, 11.0)
p7 = world_at(900, 30, 11.0)
beam("fg_top2", p6, p7, 0.55, 0.5, M["fg_dark"]).visible_shadow = False
sr.geo.cyl("fg_cyl", 0.30, 3.0, loc=(-3.3, 8.0, 6.4), rot=(0, 78, 0), verts=14,
           mat=M["fg_dark"])''',
  '''d0 = 6.0
p0 = world_at(505, -90, d0)
p1 = world_at(95, 350, d0)
beam("fg_diagonal", p0, p1, 0.17, 0.26, M["fg_dark"]).visible_shadow = False
p2 = world_at(470, -40, 5.6)
p3 = world_at(250, 60, 5.6)
beam("fg_diag2", p2, p3, 0.30, 0.24, M["fg_dark"]).visible_shadow = False
p4 = world_at(-30, 10, 7.5)
p5 = world_at(660, 22, 7.5)
beam("fg_top", p4, p5, 0.42, 0.26, M["fg_dark"]).visible_shadow = False
# a second dark member entering top-centre-right (ref shows a blurred arm above the bridge)
p6 = world_at(700, -30, 9.0)
p7 = world_at(860, 26, 9.0)
beam("fg_top2", p6, p7, 0.40, 0.34, M["fg_dark"]).visible_shadow = False'''),
 ('rail_y = 19.0', 'rail_y = 13.6'),
 ('sr.geo.box("deckrail_top", (33.5, 0.07, 0.055), loc=(15.0, rail_y, 1.14), mat=M["rail_lt"])',
  'sr.geo.box("deckrail_top", (33.5, 0.07, 0.055), loc=(15.0, rail_y, 1.32), mat=M["rail_lt"])'),
 ('sr.geo.box("deckrail_mid", (33.5, 0.05, 0.04), loc=(15.0, rail_y, 0.72), mat=M["rail"])',
  'sr.geo.box("deckrail_mid", (33.5, 0.05, 0.04), loc=(15.0, rail_y, 0.82), mat=M["rail"])'),
 ('    sr.geo.box(f"deckrail_post{i}", (0.06, 0.06, 1.15), loc=(x, rail_y, 0.58),',
  '    sr.geo.box(f"deckrail_post{i}", (0.06, 0.06, 1.34), loc=(x, rail_y, 0.67),'),
 ('    ("steam_bank_a", 300, 405, 23.0, (13, 9, 9), 0.85, 0.72, (1.5, 0.15, 0.55), 3),',
  '    ("steam_bank_a", 300, 405, 23.0, (13, 9, 9), 1.15, 0.72, (1.5, 0.15, 0.55), 3),'),
 ('    ("steam_bank_b", 470, 430, 26.0, (10, 8, 8), 0.80, 0.80, (1.4, 0.10, 0.50), 6),',
  '    ("steam_bank_b", 470, 430, 26.0, (10, 8, 8), 1.05, 0.80, (1.4, 0.10, 0.50), 6),'),
 ('    ("steam_bank_c", 150, 450, 19.0, (9, 7, 7), 0.85, 0.75, (1.3, 0.20, 0.55), 8),',
  '    ("steam_bank_c", 150, 450, 19.0, (9, 7, 7), 1.10, 0.75, (1.3, 0.20, 0.55), 8),'),
 ('noise_scale=ns, rgb=(0.985, 0.99, 0.965), ms=2.2)',
  'noise_scale=ns, rgb=(0.985, 0.99, 0.965), ms=0.9)'),
 ('(0.97, 0.98, 0.95), 1.8, 2)', '(0.97, 0.98, 0.95), 0.7, 2)'),
 ('(0.98, 0.99, 0.96), 1.8, 4)', '(0.98, 0.99, 0.96), 0.7, 4)'),
 ('(0.98, 0.99, 0.97), 1.6, 9)', '(0.98, 0.99, 0.97), 0.6, 9)'),
 ('(0.98, 0.99, 0.97), 1.4, 12)', '(0.98, 0.99, 0.97), 0.5, 12)'),
 ('(0.97, 0.99, 0.97), 1.4, 11)', '(0.97, 0.99, 0.97), 0.5, 11)'),
 ('(0.98, 0.99, 0.97), 1.2, 7)', '(0.98, 0.99, 0.97), 0.45, 7)'),
 ('_sun("steam_sun", (-0.30, -0.70, -0.62), 7.5, (1.0, 0.965, 0.90), 8.0,\n     volume=14.0, diffuse=0.18, spec=0.20)',
  '_sun("steam_sun", (-0.30, -0.70, -0.62), 9.0, (1.0, 0.965, 0.90), 14.0,\n     volume=9.0, diffuse=0.10, spec=0.15)'),
 ('_sun("front_fill", (0.10, 0.90, -0.34), 1.15, (1.0, 0.985, 0.95), 22.0,\n     volume=0.15, diffuse=1.0, spec=0.5, shadow=False)',
  '_sun("front_fill", (0.10, 0.90, -0.34), 0.85, (1.0, 0.985, 0.95), 22.0,\n     volume=0.10, diffuse=1.0, spec=0.4, shadow=False)'),
]
for a, b in rep:
    if a not in s:
        print("MISS:", a[:80])
    s = s.replace(a, b)
open(p, 'w', encoding='utf-8').write(s)
print("patched", len(rep))
