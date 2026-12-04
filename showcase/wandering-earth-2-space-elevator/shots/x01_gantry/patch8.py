"""Pass 8: steam as a few large dense lobes, volume shadows on, platform darker, beam shifted."""
p = r"D:\Craft\projects\shot-replica\shots\x01_gantry\build.py"
s = open(p, encoding='utf-8').read()

# steam table replacement
start = s.index("STEAM_BILLOWS = [")
end = s.index("# --------------------------------------------------------------------------- save")
new_steam = '''STEAM_BILLOWS = [
    # name, screen px, py, depth, size, density, noise, drift, ms, seed
    # dense mass along the reference bank silhouette
    ("steam_s1", 300, 330, 21.0, (11.0, 8.0, 8.0), 2.4, 0.70, (1.4, 0.15, 0.55), 0.16, 41),
    ("steam_s2", 160, 362, 18.0, (9.0, 7.0, 7.0), 2.2, 0.72, (1.3, 0.20, 0.55), 0.16, 42),
    ("steam_s3", 425, 350, 24.0, (9.0, 7.0, 7.0), 2.1, 0.70, (1.3, 0.10, 0.55), 0.16, 43),
    ("steam_s4", 245, 430, 19.0, (11.0, 8.0, 7.0), 2.2, 0.70, (1.4, 0.15, 0.50), 0.16, 44),
    ("steam_s5", 380, 442, 22.0, (9.0, 7.0, 6.0), 2.0, 0.72, (1.3, 0.10, 0.50), 0.16, 45),
    ("steam_s6", 110, 452, 16.0, (8.0, 6.0, 5.0), 1.9, 0.72, (1.2, 0.20, 0.50), 0.14, 46),
    ("steam_s7", 505, 432, 25.0, (7.0, 6.0, 5.0), 1.8, 0.72, (1.2, 0.10, 0.50), 0.14, 47),
    ("steam_s8", 300, 500, 18.0, (10.0, 7.0, 5.0), 1.7, 0.80, (1.5, 0.10, 0.45), 0.12, 48),
    # cauliflower crowns on the top edge / left and right flanks
    ("steam_s9", 250, 285, 20.0, (6.0, 5.0, 5.0), 1.9, 0.65, (1.2, 0.15, 0.6), 0.16, 49),
    ("steam_s10", 345, 255, 22.0, (5.5, 4.5, 4.5), 1.9, 0.65, (1.2, 0.15, 0.6), 0.16, 50),
    ("steam_s11", 430, 292, 24.0, (6.0, 5.0, 5.0), 1.8, 0.68, (1.2, 0.10, 0.6), 0.14, 51),
    ("steam_s12", 520, 322, 26.0, (5.0, 4.0, 4.0), 1.6, 0.70, (1.1, 0.05, 0.55), 0.12, 52),
    ("steam_s13", 90, 385, 16.0, (6.0, 5.0, 5.0), 1.7, 0.70, (1.1, 0.20, 0.55), 0.12, 53),
    ("steam_s14", 395, 228, 25.0, (4.5, 4.0, 4.0), 1.7, 0.65, (1.1, 0.10, 0.6), 0.14, 54),
    ("steam_s15", 175, 285, 19.0, (5.0, 4.0, 4.5), 1.7, 0.68, (1.1, 0.20, 0.6), 0.12, 55),
    # soft mist between the lobes so the bank reads as one mass
    ("steam_under", 290, 430, 19.0, (14.0, 8.0, 6.0), 0.45, 0.95, (1.4, 0.1, 0.35), 0.03, 2),
    # plumes above / behind the boom and bridge
    ("steam_rise", 590, 300, 29.0, (4.5, 4.0, 4.5), 0.85, 0.72, (1.2, 0.1, 0.6), 0.08, 9),
    ("steam_top", 700, 95, 46.0, (9.0, 7.0, 7.0), 0.55, 0.80, (1.4, 0.0, 0.5), 0.08, 12),
    ("steam_far_r", 870, 65, 66.0, (11.0, 8.0, 8.0), 0.38, 0.85, (1.2, 0.0, 0.4), 0.06, 11),
    ("steam_waft", 620, 250, 34.0, (7.0, 5.0, 5.0), 0.40, 0.85, (1.0, 0.1, 0.5), 0.05, 7),
]
for name, px, py, dep, size, den, ns, drift, ms, seed in STEAM_BILLOWS:
    p = world_at(px, py, dep)
    sr.fx.smoke_volume(name, (p.x, p.y, p.z), size, den, rgb=(0.985, 0.99, 0.965),
                       noise_scale=ns, drift=drift, kind="smoke", seed=seed, ms=ms)

'''
s = s[:start] + new_steam + s[end:]

rep = [
 # platform rails darker metal
 ('    sr.geo.box(f"plat_post{i}", (0.055, 0.055, 1.20), loc=(px_, py_, plat_z + 0.70),\n               mat=M["rail_lt"])',
  '    sr.geo.box(f"plat_post{i}", (0.055, 0.055, 1.20), loc=(px_, py_, plat_z + 0.70),\n               mat=M["rail"])'),
 ('    sr.geo.ring(f"plat_rail{i}", plat_r - 0.05, minor, loc=(plat_x, plat_y, plat_z + dz),\n                segs=56, mat=M["rail_lt"])',
  '    sr.geo.ring(f"plat_rail{i}", plat_r - 0.05, minor, loc=(plat_x, plat_y, plat_z + dz),\n                segs=56, mat=M["rail"])'),
 # foreground crane shifted right so the SEV-02 stencil stays readable
 ('p0 = world_at(590, -70, d0)', 'p0 = world_at(648, -80, d0)'),
 ('p1 = world_at(175, 400, d0)', 'p1 = world_at(150, 430, d0)'),
 ('q0 = world_at(620, -70, d1)', 'q0 = world_at(680, -85, d1)'),
 ('q1 = world_at(205, 395, d1)', 'q1 = world_at(182, 425, d1)'),
 # steam sun more directional
 ('_sun("steam_sun", (-0.30, -0.70, -0.62), 8.0, (1.0, 0.965, 0.90), 14.0,\n     volume=6.0, diffuse=0.08, spec=0.12)',
  '_sun("steam_sun", (-0.30, -0.70, -0.62), 9.0, (1.0, 0.965, 0.90), 16.0,\n     volume=9.0, diffuse=0.06, spec=0.10)'),
]
for a, b in rep:
    if a not in s:
        print("MISS:", a[:90].replace("\n", " | "))
    s = s.replace(a, b)
open(p, 'w', encoding='utf-8').write(s)
print("patched")
