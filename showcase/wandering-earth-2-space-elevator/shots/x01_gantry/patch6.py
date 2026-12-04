"""Pass 6: bridge chord/glass, far band darker, steam left/up, pylon darker."""
p = r"D:\Craft\projects\shot-replica\shots\x01_gantry\build.py"
s = open(p, encoding='utf-8').read()
rep = [
 ('MAT["brace"] = sr.mat.paint("boom_brace", (0.044, 0.052, 0.052), rough=0.42, wear=0.45)',
  'MAT["brace"] = sr.mat.paint("boom_brace", (0.030, 0.036, 0.036), rough=0.44, wear=0.45)'),
 ('MAT["glass"] = sr.mat.paint("bridge_glass", (0.007, 0.013, 0.011), rough=0.50, wear=0.1)',
  'MAT["glass"] = sr.mat.paint("bridge_glass", (0.0045, 0.0085, 0.0070), rough=0.55, wear=0.1)'),
 ('matte(M["glass"], spec=0.30, rough=0.50)', 'matte(M["glass"], spec=0.14, rough=0.55)'),
 ('MAT["bridge_top"] = sr.mat.paint("bridge_top", (0.165, 0.176, 0.160), rough=0.6, wear=0.35)',
  'MAT["bridge_top"] = sr.mat.paint("bridge_top", (0.28, 0.295, 0.27), rough=0.60, wear=0.35)'),
 ('MAT["far_pale"] = sr.mat.paint("far_pale", (0.58, 0.61, 0.56), rough=0.8, wear=0.2)',
  'MAT["far_pale"] = sr.mat.paint("far_pale", (0.30, 0.325, 0.30), rough=0.85, wear=0.25)'),
 ('MAT["hull_pale"] = sr.mat.paint("hull_pale", (0.50, 0.52, 0.47), rough=0.7, wear=0.3)',
  'MAT["hull_pale"] = sr.mat.paint("hull_pale", (0.42, 0.44, 0.40), rough=0.72, wear=0.3)'),
 # office band: remove the dark window band (it read as a floating blue bar)
 ('sr.geo.box("office_band", (3.04, 0.08, 0.45), loc=(_ob.x, _ob.y - 1.74, 4.9),\n           mat=M["steel_dark"])',
  'sr.geo.box("office_band", (3.04, 0.06, 0.16), loc=(_ob.x, _ob.y - 1.74, 4.5),\n           mat=M["steel_dark"])'),
 # bright reflection band in the bridge glazing
 ('br_box("br_glass_ref", (blen, 0.05, 0.07), (bx, glass_y - 0.06, 11.55), mat=M["bridge_top"])',
  'br_box("br_glass_ref", (blen, 0.05, 0.34), (bx, glass_y - 0.06, 12.05), mat=M["sign"])'),
 # steam bank: extra lobes to the left and top-left; shift a little left
 ('    ("steam_l01", 85, 440, 16.0,',
  '    ("steam_l00", 30, 455, 15.0, (6.0, 5.0, 4.5), 1.30, 0.62, (1.1, 0.2, 0.5),\n     (0.98, 0.99, 0.97), 0.06, 20),\n    ("steam_l01", 85, 440, 16.0,'),
 ('    ("steam_l13", 220, 360, 19.0, (5.0, 4.0, 4.0), 1.25, 0.60, (1.2, 0.2, 0.55),\n     (0.99, 0.995, 0.98), 0.10, 33),',
  '    ("steam_l13", 220, 360, 19.0, (5.0, 4.0, 4.0), 1.25, 0.60, (1.2, 0.2, 0.55),\n     (0.99, 0.995, 0.98), 0.10, 33),\n    ("steam_l14", 150, 350, 17.0, (5.5, 4.5, 5.0), 1.20, 0.60, (1.1, 0.2, 0.55),\n     (0.99, 0.995, 0.98), 0.08, 34),\n    ("steam_l15", 250, 310, 20.0, (5.0, 4.0, 4.5), 1.10, 0.60, (1.2, 0.2, 0.6),\n     (0.99, 0.995, 0.98), 0.08, 35),'),
 # lower the self-emission on the remaining bank volumes
 ('(0.975, 0.985, 0.96), 0.10, 27)', '(0.975, 0.985, 0.96), 0.05, 27)'),
 ('(0.975, 0.985, 0.96), 0.10, 28)', '(0.975, 0.985, 0.96), 0.05, 28)'),
 ('(0.975, 0.985, 0.96), 0.10, 29)', '(0.975, 0.985, 0.96), 0.05, 29)'),
 ('(0.975, 0.985, 0.96), 0.10, 30)', '(0.975, 0.985, 0.96), 0.05, 30)'),
 ('(0.98, 0.99, 0.97), 0.08, 11)', '(0.98, 0.99, 0.97), 0.05, 11)'),
 ('(0.98, 0.99, 0.97), 0.10, 12)', '(0.98, 0.99, 0.97), 0.06, 12)'),
 # platform rails darker
 ('MAT["rail"] = sr.mat.paint("rail_metal", (0.055, 0.062, 0.058), rough=0.8, wear=0.45)',
  'MAT["rail"] = sr.mat.paint("rail_metal", (0.045, 0.050, 0.047), rough=0.82, wear=0.45)'),
 # fg beam a shade lighter so atmospheric glow lifts it, extend into the steam
 ('MAT["fg_dark"] = sr.mat.paint("fg_dark", (0.0035, 0.0045, 0.0045), rough=0.7, wear=0.3)',
  'MAT["fg_dark"] = sr.mat.paint("fg_dark", (0.009, 0.011, 0.011), rough=0.72, wear=0.3)'),
 ('p1 = world_at(150, 345, d0)', 'p1 = world_at(175, 400, d0)'),
 ('q1 = world_at(178, 340, d1)', 'q1 = world_at(205, 395, d1)'),
]
for a, b in rep:
    if a not in s:
        print("MISS:", a[:90].replace("\n", " | "))
    s = s.replace(a, b)
open(p, 'w', encoding='utf-8').write(s)
print("patched")
