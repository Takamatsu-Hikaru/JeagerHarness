"""Pass 11: move steam behind the boom/arm (depth x1.5, size x1.5), no cast shadows, observer suit."""
p = r"D:\Craft\projects\shot-replica\shots\x01_gantry\build.py"
s = open(p, encoding='utf-8').read()

start = s.index("STEAM_BILLOWS = [")
end = s.index("# --------------------------------------------------------------------------- save")
new = '''STEAM_BILLOWS = [
    # name, screen px, py, depth, size, density, noise, drift, ms, seed
    # dense mass along the reference bank silhouette (placed behind the boom structure)
    ("steam_s1", 300, 330, 31.5, (16.5, 12.0, 12.0), 1.40, 0.70, (1.4, 0.15, 0.55), 0.05, 41),
    ("steam_s2", 160, 362, 27.0, (13.5, 10.5, 10.5), 1.35, 0.72, (1.3, 0.20, 0.55), 0.05, 42),
    ("steam_s3", 425, 350, 36.0, (13.5, 10.5, 10.5), 1.30, 0.70, (1.3, 0.10, 0.55), 0.05, 43),
    ("steam_s4", 245, 430, 28.5, (16.5, 12.0, 10.5), 1.35, 0.70, (1.4, 0.15, 0.50), 0.05, 44),
    ("steam_s5", 380, 442, 33.0, (13.5, 10.5, 9.0), 1.25, 0.72, (1.3, 0.10, 0.50), 0.05, 45),
    ("steam_s6", 110, 452, 24.0, (12.0, 9.0, 7.5), 1.15, 0.72, (1.2, 0.20, 0.50), 0.05, 46),
    ("steam_s7", 505, 432, 37.5, (10.5, 9.0, 7.5), 1.10, 0.72, (1.2, 0.10, 0.50), 0.05, 47),
    ("steam_s8", 300, 500, 27.0, (15.0, 10.5, 7.5), 1.05, 0.80, (1.5, 0.10, 0.45), 0.05, 48),
    # cauliflower crowns on the top edge / left and right flanks
    ("steam_s9", 250, 285, 30.0, (9.0, 7.5, 7.5), 1.20, 0.65, (1.2, 0.15, 0.6), 0.05, 49),
    ("steam_s10", 345, 255, 33.0, (8.3, 6.8, 6.8), 1.20, 0.65, (1.2, 0.15, 0.6), 0.05, 50),
    ("steam_s11", 430, 292, 36.0, (9.0, 7.5, 7.5), 1.15, 0.68, (1.2, 0.10, 0.6), 0.05, 51),
    ("steam_s12", 520, 322, 39.0, (7.5, 6.0, 6.0), 1.00, 0.70, (1.1, 0.05, 0.55), 0.05, 52),
    ("steam_s13", 90, 385, 24.0, (9.0, 7.5, 7.5), 1.10, 0.70, (1.1, 0.20, 0.55), 0.05, 53),
    ("steam_s14", 395, 228, 37.5, (6.8, 6.0, 6.0), 1.10, 0.65, (1.1, 0.10, 0.6), 0.05, 54),
    ("steam_s15", 175, 285, 28.5, (7.5, 6.0, 6.8), 1.10, 0.68, (1.1, 0.20, 0.6), 0.05, 55),
    ("steam_s16", 40, 470, 22.5, (10.5, 7.5, 6.8), 1.00, 0.75, (1.1, 0.20, 0.45), 0.05, 56),
    ("steam_s17", 70, 400, 23.0, (9.0, 7.5, 7.5), 1.00, 0.72, (1.1, 0.20, 0.5), 0.05, 57),
    # soft mist between the lobes so the bank reads as one mass
    ("steam_under", 290, 430, 28.5, (21.0, 12.0, 9.0), 0.30, 0.95, (1.4, 0.1, 0.35), 0.02, 2),
    # plumes above / behind the boom and bridge
    ("steam_rise", 590, 300, 38.0, (6.0, 5.3, 6.0), 0.60, 0.72, (1.2, 0.1, 0.6), 0.05, 9),
    ("steam_top", 700, 95, 46.0, (10.0, 8.0, 8.0), 0.45, 0.80, (1.4, 0.0, 0.5), 0.06, 12),
    ("steam_far_r", 870, 65, 66.0, (12.0, 9.0, 9.0), 0.30, 0.85, (1.2, 0.0, 0.4), 0.05, 11),
    ("steam_waft", 620, 250, 34.0, (8.0, 6.0, 6.0), 0.30, 0.85, (1.0, 0.1, 0.5), 0.04, 7),
]
for name, px, py, dep, size, den, ns, drift, ms, seed in STEAM_BILLOWS:
    p = world_at(px, py, dep)
    _sv = sr.fx.smoke_volume(name, (p.x, p.y, p.z), size, den, rgb=(0.985, 0.99, 0.965),
                             noise_scale=ns, drift=drift, kind="smoke", seed=seed, ms=ms)
    _sv.visible_shadow = False

'''
s = s[:start] + new + s[end:]
rep = [
 ('MAT["suit_lt"] = sr.mat.paint("crew_suit_light", (0.105, 0.102, 0.085), rough=0.82, wear=0.5)',
  'MAT["suit_lt"] = sr.mat.paint("crew_suit_light", (0.155, 0.150, 0.125), rough=0.82, wear=0.5)'),
]
for a, b in rep:
    if a not in s:
        print("MISS:", a[:90])
    s = s.replace(a, b)
open(p, 'w', encoding='utf-8').write(s)
print("patched")
