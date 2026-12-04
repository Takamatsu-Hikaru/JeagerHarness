"""Pass 4: fix office block depth, simplify pylon lattice, bridge band, steam lobes, warmth."""
p = r"D:\Craft\projects\shot-replica\shots\x01_gantry\build.py"
s = open(p, encoding='utf-8').read()
rep = [
 # pylon: calmer lattice
 ('MAT["brace"] = sr.mat.paint("boom_brace", (0.060, 0.070, 0.070), rough=0.40, wear=0.45)',
  'MAT["brace"] = sr.mat.paint("boom_brace", (0.044, 0.052, 0.052), rough=0.42, wear=0.45)'),
 ('''for i in range(8):
    z = 3.6 + i * 2.15
    beam(f"pylon_xa{i}", (pyl_x0 + 0.18, 26.66, z), (pyl_x1 - 0.18, 26.66, z + 2.05),
         0.13, 0.20, M["brace"])
    beam(f"pylon_xb{i}", (pyl_x1 - 0.18, 26.66, z), (pyl_x0 + 0.18, 26.66, z + 2.05),
         0.13, 0.20, M["brace"])
    sr.geo.box(f"pylon_strut{i}", (pyl_x1 - pyl_x0 - 0.2, 0.15, 0.12),
               loc=((pyl_x0 + pyl_x1) / 2, 26.68, z), mat=M["brace"])
# two wide diagonal side plates lower down (big triangular faces in the reference)
beam("pylon_bigdiag1", (pyl_x0 + 0.15, 26.60, 1.2), (pyl_x1 - 0.15, 26.60, 8.6), 0.62, 0.12,
     M["boom2"])
beam("pylon_bigdiag2", (pyl_x1 - 0.15, 26.58, 1.6), (pyl_x0 + 0.15, 26.58, 7.8), 0.50, 0.10,
     M["brace"])''',
  '''for i in range(5):
    z = 8.0 + i * 2.6
    beam(f"pylon_xa{i}", (pyl_x0 + 0.18, 26.66, z), (pyl_x1 - 0.18, 26.66, z + 2.5),
         0.14, 0.22, M["brace"])
    beam(f"pylon_xb{i}", (pyl_x1 - 0.18, 26.66, z), (pyl_x0 + 0.18, 26.66, z + 2.5),
         0.14, 0.22, M["brace"])
    sr.geo.box(f"pylon_strut{i}", (pyl_x1 - pyl_x0 - 0.2, 0.16, 0.13),
               loc=((pyl_x0 + pyl_x1) / 2, 26.68, z), mat=M["brace"])
# one wide diagonal side plate low on the frame (big triangular face in the reference)
beam("pylon_bigdiag1", (pyl_x0 + 0.15, 26.62, 1.2), (pyl_x1 - 0.15, 26.62, 8.4), 0.55, 0.12,
     M["boom2"])'''),
 # office block: farther away (behind the boom arm), dark window band, not blocking the elbow
 ('''_ob, _od = ground_at(872, 505)
sr.geo.box("office_white", (2.3, 3.0, 6.0), loc=(_ob.x, _ob.y, 3.0), bevel=0.03,
           mat=M["crate_cream"])
sr.geo.box("office_white_top", (2.4, 3.1, 0.16), loc=(_ob.x, _ob.y, 6.05), mat=M["steel_dark"])
for i in range(6):
    sr.geo.box(f"office_rib{i}", (0.06, 0.07, 5.4), loc=(_ob.x - 0.9 + i * 0.36, _ob.y - 1.52, 3.0),
               mat=M["steel_dark"])
sr.geo.box("office_band", (2.34, 0.08, 0.55), loc=(_ob.x, _ob.y - 1.54, 4.6),
           mat=M["sign_blue"])''',
  '''_od = 32.0
_ob = world_at(830, 360, _od)
sr.geo.box("office_white", (3.0, 3.4, 6.2), loc=(_ob.x, _ob.y, 3.1), bevel=0.03,
           mat=M["crate_cream"])
sr.geo.box("office_white_top", (3.1, 3.5, 0.16), loc=(_ob.x, _ob.y, 6.28), mat=M["steel_dark"])
for i in range(7):
    sr.geo.box(f"office_rib{i}", (0.06, 0.07, 5.6), loc=(_ob.x - 1.2 + i * 0.4, _ob.y - 1.72, 3.1),
               mat=M["steel_dark"])
sr.geo.box("office_band", (3.04, 0.08, 0.45), loc=(_ob.x, _ob.y - 1.74, 4.9),
           mat=M["steel_dark"])'''),
 # bridge glazing taller
 ('br_box("br_glass", (blen, 0.10, 3.45), (bx, glass_y, 11.15), mat=M["glass"])',
  'br_box("br_glass", (blen, 0.10, 4.05), (bx, glass_y, 11.05), mat=M["glass"])'),
 ('br_box("br_glass_shadow", (blen, 0.06, 0.30), (bx, glass_y - 0.08, 12.55), mat=M["fg_dark"])',
  'br_box("br_glass_shadow", (blen, 0.06, 0.34), (bx, glass_y - 0.08, 12.75), mat=M["fg_dark"])'),
 # warmth in the grade
 ('_cb.inputs["Color Gain"].default_value = (0.985 * 1.02, 1.0, 0.985 * 0.95, 1.0)',
  '_cb.inputs["Color Gain"].default_value = (1.012, 1.0, 0.925, 1.0)'),
 ('_cb.inputs["Color Lift"].default_value = (0.985 * 1.01, 0.998, 0.985 * 0.965, 1.0)',
  '_cb.inputs["Color Lift"].default_value = (1.005, 0.999, 0.955, 1.0)'),
 # steam: replace clusters with many medium billows forming the bank
 ('''STEAM_CLOUDS = [
    # name, screen px, py, depth, size, density, noise, drift, seed
    ("steam_bank_a", 300, 405, 23.0, (13, 9, 9), 1.15, 0.72, (1.5, 0.15, 0.55), 3),
    ("steam_bank_b", 470, 430, 26.0, (10, 8, 8), 1.05, 0.80, (1.4, 0.10, 0.50), 6),
    ("steam_bank_c", 150, 450, 19.0, (9, 7, 7), 1.10, 0.75, (1.3, 0.20, 0.55), 8),
]
for name, px, py, dep, size, den, ns, drift, seed in STEAM_CLOUDS:
    p = world_at(px, py, dep)
    sr.fx.clouds(name, (p.x, p.y, p.z), size, density=den, seed=seed, drift=drift,
                 noise_scale=ns, rgb=(0.985, 0.99, 0.965), ms=0.9)

STEAM_BILLOWS = [
    # name, px, py, depth, size, density, noise, drift, rgb, ms, seed
    ("steam_base", 300, 500, 20.0, (15, 8, 4.5), 0.70, 0.95, (1.6, 0.1, 0.35),
     (0.97, 0.98, 0.95), 0.7, 2),
    ("steam_left", 70, 470, 17.0, (7, 6, 5), 0.65, 0.85, (1.2, 0.2, 0.5),
     (0.98, 0.99, 0.96), 0.7, 4),
    ("steam_rise", 560, 330, 28.0, (7, 6, 6), 0.45, 0.9, (1.2, 0.1, 0.6),
     (0.98, 0.99, 0.97), 0.6, 9),
    ("steam_top", 700, 95, 46.0, (11, 8, 8), 0.40, 0.85, (1.4, 0.0, 0.5),
     (0.98, 0.99, 0.97), 0.5, 12),
    ("steam_far_r", 870, 65, 66.0, (13, 9, 9), 0.28, 0.9, (1.2, 0.0, 0.4),
     (0.97, 0.99, 0.97), 0.5, 11),
    ("steam_waft", 620, 250, 34.0, (9, 6, 6), 0.30, 0.9, (1.0, 0.1, 0.5),
     (0.98, 0.99, 0.97), 0.45, 7),
]
for name, px, py, dep, size, den, ns, drift, rgb, ms, seed in STEAM_BILLOWS:
    p = world_at(px, py, dep)
    _sv = sr.fx.smoke_volume(name, (p.x, p.y, p.z), size, den, rgb=rgb, noise_scale=ns,
                             drift=drift, kind="smoke", seed=seed, ms=ms)
    _sv.visible_shadow = False''',
  '''# billow field: many overlapping medium puffs make a cauliflower bank (screens as reference)
STEAM_BILLOWS = [
    # name, screen px, py, depth, size, density, noise, drift, rgb, ms, seed
    ("steam_l01", 120, 455, 17.0, (6.0, 5.0, 5.0), 1.35, 0.62, (1.2, 0.2, 0.5),
     (0.98, 0.99, 0.97), 0.35, 21),
    ("steam_l02", 195, 420, 19.0, (6.5, 5.0, 5.5), 1.30, 0.58, (1.3, 0.2, 0.5),
     (0.985, 0.99, 0.97), 0.35, 22),
    ("steam_l03", 275, 395, 21.0, (7.0, 5.5, 6.0), 1.25, 0.60, (1.4, 0.15, 0.55),
     (0.99, 0.995, 0.975), 0.35, 23),
    ("steam_l04", 355, 400, 22.0, (7.0, 5.5, 6.0), 1.25, 0.62, (1.4, 0.15, 0.55),
     (0.99, 0.995, 0.975), 0.35, 24),
    ("steam_l05", 435, 418, 23.0, (6.5, 5.0, 5.5), 1.25, 0.60, (1.3, 0.15, 0.55),
     (0.985, 0.99, 0.97), 0.35, 25),
    ("steam_l06", 505, 442, 24.0, (6.0, 5.0, 5.0), 1.20, 0.62, (1.3, 0.1, 0.55),
     (0.985, 0.99, 0.97), 0.35, 26),
    ("steam_l07", 160, 500, 18.0, (7.0, 5.0, 4.5), 1.20, 0.65, (1.3, 0.2, 0.45),
     (0.975, 0.985, 0.96), 0.35, 27),
    ("steam_l08", 245, 492, 20.0, (7.0, 5.0, 4.5), 1.20, 0.65, (1.4, 0.15, 0.45),
     (0.975, 0.985, 0.96), 0.35, 28),
    ("steam_l09", 335, 485, 21.0, (7.0, 5.0, 4.5), 1.20, 0.65, (1.4, 0.15, 0.45),
     (0.975, 0.985, 0.96), 0.35, 29),
    ("steam_l10", 425, 492, 23.0, (6.0, 4.5, 4.0), 1.15, 0.65, (1.3, 0.1, 0.45),
     (0.975, 0.985, 0.96), 0.35, 30),
    ("steam_l11", 300, 352, 22.0, (5.0, 4.0, 4.5), 1.10, 0.60, (1.2, 0.15, 0.6),
     (0.99, 0.995, 0.98), 0.35, 31),
    ("steam_l12", 560, 395, 27.0, (5.0, 4.0, 4.0), 1.00, 0.65, (1.2, 0.1, 0.55),
     (0.985, 0.99, 0.97), 0.35, 32),
    ("steam_l13", 245, 365, 20.0, (5.0, 4.0, 4.0), 1.10, 0.60, (1.2, 0.2, 0.55),
     (0.99, 0.995, 0.98), 0.35, 33),
    # soft underlay so the bank reads as one mass
    ("steam_base", 300, 500, 20.0, (15, 8, 4.5), 0.55, 0.95, (1.6, 0.1, 0.35),
     (0.97, 0.98, 0.95), 0.30, 2),
    # plumes above / behind the boom and bridge
    ("steam_rise", 585, 300, 29.0, (6, 5, 5), 0.55, 0.85, (1.2, 0.1, 0.6),
     (0.98, 0.99, 0.97), 0.35, 9),
    ("steam_top", 700, 95, 46.0, (11, 8, 8), 0.45, 0.85, (1.4, 0.0, 0.5),
     (0.98, 0.99, 0.97), 0.35, 12),
    ("steam_far_r", 870, 65, 66.0, (13, 9, 9), 0.30, 0.9, (1.2, 0.0, 0.4),
     (0.97, 0.99, 0.97), 0.30, 11),
    ("steam_waft", 620, 250, 34.0, (9, 6, 6), 0.30, 0.9, (1.0, 0.1, 0.5),
     (0.98, 0.99, 0.97), 0.30, 7),
]
for name, px, py, dep, size, den, ns, drift, rgb, ms, seed in STEAM_BILLOWS:
    p = world_at(px, py, dep)
    _sv = sr.fx.smoke_volume(name, (p.x, p.y, p.z), size, den, rgb=rgb, noise_scale=ns,
                             drift=drift, kind="smoke", seed=seed, ms=ms)
    _sv.visible_shadow = False'''),
]
for a, b in rep:
    if a not in s:
        print("MISS:", a[:90].replace("\n", " | "))
    s = s.replace(a, b)
open(p, 'w', encoding='utf-8').write(s)
print("patched")
