"""Pass 12: final tonal calibration (exposure/wall/sky), observer contrast, steam top lobes."""
p = r"D:\Craft\projects\shot-replica\shots\x01_gantry\build.py"
s = open(p, encoding='utf-8').read()
rep = [
 ('exposure=0.14,', 'exposure=0.00,'),
 ('_n.inputs["Emission Strength"].default_value = 0.10',
  '_n.inputs["Emission Strength"].default_value = 0.05'),
 ('MAT["far_pale"] = sr.mat.paint("far_pale", (0.30, 0.325, 0.30), rough=0.85, wear=0.25)',
  'MAT["far_pale"] = sr.mat.paint("far_pale", (0.245, 0.265, 0.245), rough=0.85, wear=0.25)'),
 ('MAT["brace"] = sr.mat.paint("boom_brace", (0.030, 0.036, 0.036), rough=0.44, wear=0.45)',
  'MAT["brace"] = sr.mat.paint("boom_brace", (0.023, 0.028, 0.028), rough=0.44, wear=0.45)'),
 ('matte(M["glass"], spec=0.22, rough=0.50)', 'matte(M["glass"], spec=0.09, rough=0.55)'),
 ('MAT["glass"] = sr.mat.paint("bridge_glass", (0.008, 0.020, 0.016), rough=0.50, wear=0.1)',
  'MAT["glass"] = sr.mat.paint("bridge_glass", (0.006, 0.015, 0.012), rough=0.55, wear=0.1)'),
 ('MAT["suit_lt"] = sr.mat.paint("crew_suit_light", (0.155, 0.150, 0.125), rough=0.82, wear=0.5)',
  'MAT["suit_lt"] = sr.mat.paint("crew_suit_light", (0.050, 0.048, 0.040), rough=0.84, wear=0.5)'),
 ('MAT["helmet"] = sr.mat.paint("crew_helmet", (0.44, 0.45, 0.41), rough=0.45, wear=0.25)',
  'MAT["helmet"] = sr.mat.paint("crew_helmet", (0.36, 0.37, 0.34), rough=0.45, wear=0.25)'),
 # foreground beam: soft blurred grey-green, ends above the observer
 ('p1 = world_at(132, 318, d0)', 'p1 = world_at(120, 282, d0)'),
 ('q1 = world_at(155, 312, d1)', 'q1 = world_at(142, 276, d1)'),
 ('MAT["fg_dark"] = sr.mat.paint("fg_dark", (0.009, 0.011, 0.011), rough=0.72, wear=0.3)',
  'MAT["fg_dark"] = sr.mat.paint("fg_dark", (0.014, 0.017, 0.017), rough=0.75, wear=0.3)'),
 # observer faces more toward the lens so the helmet/rifle silhouette reads
 ("obs = mannequin(\"observer\", (obs_x, obs_d, obs_z), yaw_deg=-78.0, height=1.95, rifle=True,\n                pale=True)",
  "obs = mannequin(\"observer\", (obs_x, obs_d, obs_z), yaw_deg=-63.0, height=1.95, rifle=True,\n                pale=True)"),
 # two more crowns on the bank top
 ('    # soft mist between the lobes so the bank reads as one mass',
  '    ("steam_s21", 475, 255, 38.0, (7.0, 6.0, 6.0), 1.30, 0.68, (1.1, 0.10, 0.6), 0.05, 61),\n    ("steam_s22", 545, 285, 40.0, (6.5, 5.5, 5.5), 1.20, 0.70, (1.1, 0.05, 0.6), 0.05, 62),\n    # soft mist between the lobes so the bank reads as one mass'),
]
for a, b in rep:
    if a not in s:
        print("MISS:", a[:90].replace("\n", " | "))
    s = s.replace(a, b)
open(p, 'w', encoding='utf-8').write(s)
print("patched")
