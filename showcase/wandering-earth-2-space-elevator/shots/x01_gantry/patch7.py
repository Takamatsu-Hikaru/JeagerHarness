"""Pass 7: bridge chords/glass, fog, wall lift, steam bank rebuilt as smaller overlapping lobes."""
p = r"D:\Craft\projects\shot-replica\shots\x01_gantry\build.py"
s = open(p, encoding='utf-8').read()

rep = [
 ('LOOK = dict(key=6.8, haze=0.85, sky_strength=2.05, fog=0.0028,',
  'LOOK = dict(key=6.8, haze=0.85, sky_strength=2.05, fog=0.0018,'),
 ('MAT["glass"] = sr.mat.paint("bridge_glass", (0.0045, 0.0085, 0.0070), rough=0.55, wear=0.1)',
  'MAT["glass"] = sr.mat.paint("bridge_glass", (0.008, 0.020, 0.016), rough=0.50, wear=0.1)'),
 ('MAT["br_steel"] = sr.mat.paint("br_steel", (0.008, 0.012, 0.011), rough=0.55, wear=0.3)',
  'MAT["br_steel"] = sr.mat.paint("br_steel", (0.0025, 0.0040, 0.0038), rough=0.6, wear=0.3)'),
 ('matte(M["glass"], spec=0.14, rough=0.55)', 'matte(M["glass"], spec=0.22, rough=0.50)'),
 # thicker pale chords (ref: thick top chord, thick bottom fascia)
 ('br_box("br_top_chord", (blen, 1.9, 0.52), (bx, BR_Y, BR_Z1 - 0.26), mat=M["bridge_top"])',
  'br_box("br_top_chord", (blen, 1.9, 1.00), (bx, BR_Y, BR_Z1 - 0.50), mat=M["bridge_top"])'),
 ('br_box("br_deck", (blen, 2.2, 0.80), (bx, BR_Y, BR_Z0 + 0.40), mat=M["bridge_frame"])',
  'br_box("br_deck", (blen, 2.2, 0.95), (bx, BR_Y, BR_Z0 + 0.48), mat=M["bridge_top"])'),
 ('br_box("br_deck_lip", (blen, 2.7, 0.22), (bx, BR_Y - 0.2, BR_Z0 - 0.02), mat=M["steel_dark"])',
  'br_box("br_deck_lip", (blen, 2.7, 0.26), (bx, BR_Y - 0.2, BR_Z0 - 0.02), mat=M["bridge_frame"])'),
 ('br_box("br_glass_ref", (blen, 0.05, 0.34), (bx, glass_y - 0.06, 12.05), mat=M["sign"])',
  'br_box("br_glass_ref", (blen, 0.05, 0.15), (bx, glass_y - 0.06, 11.95), mat=M["bridge_top"])'),
 # wall lift: a whisper of emission on the hull paint so the sunlit wall reads like the hazy ref
 ('''matte(M["steel"], spec=0.22, rough=0.55)''',
  '''matte(M["steel"], spec=0.22, rough=0.55)
for _n in M["hull"].node_tree.nodes:
    if _n.bl_idname == 'ShaderNodeBsdfPrincipled':
        _n.inputs["Emission Color"].default_value = (1.0, 1.0, 0.96, 1.0)
        _n.inputs["Emission Strength"].default_value = 0.045'''),
 # gate posts dark like the ref goalposts
 ('                   loc=(gp.x + sgn * half, gp.y, gh / 2), mat=M["rail"])',
  '                   loc=(gp.x + sgn * half, gp.y, gh / 2), mat=M["steel_dark"])'),
 ('    sr.geo.box(f"gate_beam{gi}", (2 * half + 0.2, 0.22, 0.24),\n               loc=(gp.x, gp.y, gh - 0.12), mat=M["rail_lt"])',
  '    sr.geo.box(f"gate_beam{gi}", (2 * half + 0.2, 0.22, 0.24),\n               loc=(gp.x, gp.y, gh - 0.12), mat=M["steel_dark"])'),
 ('    sr.geo.box(f"gate_beam2{gi}", (2 * half, 0.12, 0.08),\n               loc=(gp.x, gp.y, gh - 0.55), mat=M["steel_dark"])',
  '    sr.geo.box(f"gate_beam2{gi}", (2 * half, 0.10, 0.07),\n               loc=(gp.x, gp.y, gh - 0.55), mat=M["rail_lt"])'),
]
for a, b in rep:
    if a not in s:
        print("MISS:", a[:90].replace("\n", " | "))
    s = s.replace(a, b)

# ---- replace the whole steam block
start = s.index("# billow field: many overlapping medium puffs")
end = s.index("# --------------------------------------------------------------------------- save")
new_steam = '''# Steam bank: small overlapping billows placed on the reference silhouette (cauliflower lobes),
# plus soft plumes rising above the boom and behind the bridge.
STEAM_BILLOWS = [
    # name, screen px, py, depth, size, density, noise, drift, ms, seed
    ("steam_a01", 340, 205, 25.0, (2.6, 2.2, 2.4), 1.90, 0.50, (1.1, 0.15, 0.55), 0.05, 41),
    ("steam_a02", 415, 215, 26.0, (2.4, 2.1, 2.3), 1.80, 0.52, (1.1, 0.10, 0.55), 0.05, 42),
    ("steam_b01", 265, 262, 22.0, (3.0, 2.4, 2.6), 1.85, 0.50, (1.2, 0.15, 0.55), 0.05, 43),
    ("steam_b02", 345, 255, 23.5, (3.2, 2.5, 2.7), 1.85, 0.50, (1.2, 0.15, 0.55), 0.05, 44),
    ("steam_b03", 425, 262, 25.0, (3.0, 2.4, 2.6), 1.80, 0.52, (1.2, 0.10, 0.55), 0.05, 45),
    ("steam_b04", 505, 278, 26.5, (2.6, 2.2, 2.4), 1.70, 0.52, (1.2, 0.10, 0.55), 0.05, 46),
    ("steam_c01", 175, 315, 19.5, (3.2, 2.5, 2.7), 1.85, 0.50, (1.2, 0.20, 0.55), 0.05, 47),
    ("steam_c02", 255, 305, 21.0, (3.4, 2.6, 2.8), 1.85, 0.50, (1.2, 0.15, 0.55), 0.05, 48),
    ("steam_c03", 340, 305, 22.5, (3.4, 2.6, 2.8), 1.85, 0.50, (1.3, 0.15, 0.55), 0.05, 49),
    ("steam_c04", 425, 312, 24.0, (3.0, 2.4, 2.6), 1.80, 0.52, (1.2, 0.10, 0.55), 0.05, 50),
    ("steam_c05", 505, 325, 26.0, (2.8, 2.2, 2.4), 1.70, 0.52, (1.2, 0.10, 0.55), 0.05, 51),
    ("steam_c06", 570, 345, 27.0, (2.4, 2.0, 2.2), 1.55, 0.55, (1.1, 0.05, 0.55), 0.05, 52),
    ("steam_d01", 105, 380, 17.5, (3.4, 2.6, 2.7), 1.80, 0.50, (1.2, 0.20, 0.55), 0.05, 53),
    ("steam_d02", 195, 375, 19.0, (3.6, 2.8, 2.9), 1.85, 0.50, (1.2, 0.20, 0.55), 0.05, 54),
    ("steam_d03", 290, 378, 21.0, (3.6, 2.8, 2.9), 1.85, 0.50, (1.3, 0.15, 0.55), 0.05, 55),
    ("steam_d04", 385, 382, 23.0, (3.2, 2.5, 2.7), 1.80, 0.52, (1.2, 0.10, 0.55), 0.05, 56),
    ("steam_d05", 475, 392, 25.0, (3.0, 2.4, 2.5), 1.70, 0.52, (1.2, 0.10, 0.55), 0.05, 57),
    ("steam_e01", 55, 450, 16.0, (3.2, 2.5, 2.4), 1.70, 0.55, (1.1, 0.20, 0.50), 0.05, 58),
    ("steam_e02", 145, 448, 18.0, (3.8, 2.8, 2.7), 1.80, 0.52, (1.2, 0.20, 0.50), 0.05, 59),
    ("steam_e03", 245, 452, 20.0, (3.8, 2.8, 2.7), 1.80, 0.52, (1.3, 0.15, 0.50), 0.05, 60),
    ("steam_e04", 345, 455, 22.0, (3.4, 2.6, 2.5), 1.75, 0.52, (1.2, 0.10, 0.50), 0.05, 61),
    ("steam_e05", 440, 462, 24.0, (3.0, 2.4, 2.3), 1.65, 0.55, (1.2, 0.10, 0.50), 0.05, 62),
    ("steam_f01", 120, 508, 16.5, (4.0, 3.0, 2.4), 1.55, 0.60, (1.2, 0.20, 0.45), 0.05, 63),
    ("steam_f02", 230, 505, 19.0, (4.2, 3.2, 2.5), 1.60, 0.58, (1.3, 0.15, 0.45), 0.05, 64),
    ("steam_f03", 350, 505, 21.5, (3.6, 2.8, 2.3), 1.55, 0.60, (1.2, 0.10, 0.45), 0.05, 65),
    # soft underlay / mist between the lobes so the bank reads as one mass
    ("steam_under", 300, 430, 20.0, (12.0, 7.0, 5.0), 0.42, 0.95, (1.4, 0.1, 0.35), 0.03, 2),
    # plumes above / behind the boom and bridge
    ("steam_rise", 590, 300, 29.0, (4.5, 4.0, 4.5), 0.85, 0.70, (1.2, 0.1, 0.6), 0.08, 9),
    ("steam_top", 700, 95, 46.0, (9.0, 7.0, 7.0), 0.55, 0.80, (1.4, 0.0, 0.5), 0.08, 12),
    ("steam_far_r", 870, 65, 66.0, (11.0, 8.0, 8.0), 0.38, 0.85, (1.2, 0.0, 0.4), 0.06, 11),
    ("steam_waft", 620, 250, 34.0, (7.0, 5.0, 5.0), 0.40, 0.85, (1.0, 0.1, 0.5), 0.05, 7),
]
for name, px, py, dep, size, den, ns, drift, ms, seed in STEAM_BILLOWS:
    p = world_at(px, py, dep)
    _sv = sr.fx.smoke_volume(name, (p.x, p.y, p.z), size, den, rgb=(0.985, 0.99, 0.965),
                             noise_scale=ns, drift=drift, kind="smoke", seed=seed, ms=ms)
    _sv.visible_shadow = False

'''
s = s[:start] + new_steam + s[end:]
open(p, 'w', encoding='utf-8').write(s)
print("patched")
