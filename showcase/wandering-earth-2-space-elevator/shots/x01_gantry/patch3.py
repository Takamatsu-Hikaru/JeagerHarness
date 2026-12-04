"""One-off patch of build.py (pass 3): pylon lattice, rams, bridge, wall texture, deck."""
p = r"D:\Craft\projects\shot-replica\shots\x01_gantry\build.py"
s = open(p, encoding='utf-8').read()
rep = [
 # ---- materials
 ('MAT["brace"] = sr.mat.paint("boom_brace", (0.030, 0.037, 0.038), rough=0.44, wear=0.45)',
  'MAT["brace"] = sr.mat.paint("boom_brace", (0.060, 0.070, 0.070), rough=0.40, wear=0.45)'),
 ('MAT["glass"] = sr.mat.paint("bridge_glass", (0.026, 0.042, 0.036), rough=0.36, wear=0.1)',
  'MAT["glass"] = sr.mat.paint("bridge_glass", (0.012, 0.021, 0.017), rough=0.40, wear=0.1)'),
 ('MAT["bridge_frame"] = sr.mat.paint("bridge_frame", (0.115, 0.128, 0.118), rough=0.6, wear=0.4)',
  'MAT["bridge_frame"] = sr.mat.paint("bridge_frame", (0.140, 0.152, 0.140), rough=0.6, wear=0.4)'),
 ('MAT["bridge_top"] = sr.mat.paint("bridge_top", (0.22, 0.235, 0.21), rough=0.55, wear=0.35)',
  'MAT["bridge_top"] = sr.mat.paint("bridge_top", (0.26, 0.275, 0.25), rough=0.55, wear=0.35)'),
 ('MAT["tan"] = sr.mat.paint("tan_plate", (0.30, 0.29, 0.21), rough=0.65, wear=0.55)',
  'MAT["tan"] = sr.mat.paint("tan_plate", (0.34, 0.31, 0.205), rough=0.68, wear=0.55)'),
 ('MAT["rail_lt"] = sr.mat.paint("rail_light", (0.14, 0.15, 0.142), rough=0.62, wear=0.4)',
  'MAT["rail_lt"] = sr.mat.paint("rail_light", (0.19, 0.20, 0.19), rough=0.62, wear=0.4)'),
 ('MAT["helmet"] = sr.mat.paint("crew_helmet", (0.50, 0.51, 0.47), rough=0.45, wear=0.25)',
  'MAT["helmet"] = sr.mat.paint("crew_helmet", (0.44, 0.45, 0.41), rough=0.45, wear=0.25)'),
 ('MAT["fg_dark"] = sr.mat.paint("fg_dark", (0.010, 0.013, 0.013), rough=0.62, wear=0.4)',
  'MAT["fg_dark"] = sr.mat.paint("fg_dark", (0.0035, 0.0045, 0.0045), rough=0.7, wear=0.3)'),
 ('MAT["sign"] = sr.mat.paint("sign_white", (0.46, 0.47, 0.42), rough=0.6, wear=0.3)',
  'MAT["sign"] = sr.mat.paint("sign_white", (0.46, 0.47, 0.42), rough=0.6, wear=0.3)'),
 ('MAT["screen"] = sr.mat.paint("screen_glass", (0.030, 0.052, 0.045), rough=0.14, wear=0.1)',
  'MAT["screen"] = sr.mat.paint("screen_glass", (0.042, 0.075, 0.062), rough=0.10, wear=0.1)'),
 # ---- wall seams denser
 ('''for i in range(20):
    z = 3.2 + i * 1.18
    sr.geo.box(f"sev_seam{i}", (27.0, 0.10, 0.045), loc=(-12.5, 48.86, z), mat=M["steel_dark"])
for i, x in enumerate((-24.0, -18.5, -13.5, -8.3, -3.2)):
    sr.geo.box(f"sev_vseam{i}", (0.05, 0.08, 24.0), loc=(x, 48.87, 14.5), mat=M["steel_dark"])''',
  '''for i in range(44):
    z = 3.0 + i * 0.54
    sr.geo.box(f"sev_seam{i}", (27.0, 0.10, 0.035), loc=(-12.5, 48.86, z), mat=M["steel_dark"])
for i in range(9):
    x = -25.0 + i * 3.1
    sr.geo.box(f"sev_vseam{i}", (0.04, 0.08, 24.0), loc=(x, 48.87, 14.5), mat=M["steel_dark"])'''),
 # thinner plate, same hull colour so it is only a subtle raised panel
 ('sr.geo.box("sev_plate", (8.4, 0.16, 4.6), loc=(plate_c.x, 48.85, plate_c.z), bevel=0.03,\n           mat=M["hull_pale"])',
  'sr.geo.box("sev_plate", (8.4, 0.16, 4.6), loc=(plate_c.x, 48.85, plate_c.z), bevel=0.03,\n           mat=M["hull"])'),
 # pipes shorter/darker, higher on the wall
 ('''for i, (z, r, x0, x1) in enumerate(((7.3, 0.30, -25.0, -13.0), (8.25, 0.22, -24.0, -14.0),
                                    (9.1, 0.16, -23.0, -15.0))):
    sr.geo.tube(f"wall_pipe{i}", (x0, 47.8, z), (x1, 47.8, z), r, verts=16, mat=M["steel"])''',
  '''for i, (z, r, x0, x1) in enumerate(((10.4, 0.26, -24.5, -17.5), (11.25, 0.20, -24.0, -18.0),
                                    (12.0, 0.14, -23.0, -18.5))):
    sr.geo.tube(f"wall_pipe{i}", (x0, 47.8, z), (x1, 47.8, z), r, verts=16, mat=M["steel_dark"])'''),
 # ---- pylon: open frame in front of a dark back wall
 ('sr.geo.box("boom_pylon", (pyl_x1 - pyl_x0, 4.0, 22.0),\n           loc=((pyl_x0 + pyl_x1) / 2, 29.0, 11.0), bevel=0.04, mat=M["boom"])',
  'sr.geo.box("boom_pylon", (pyl_x1 - pyl_x0, 2.2, 22.0),\n           loc=((pyl_x0 + pyl_x1) / 2, 31.0, 11.0), bevel=0.04, mat=M["boom"])'),
 ('sr.geo.box("pylon_panel", (3.3, 0.10, 19.0), loc=(-2.1, 26.94, 9.8), mat=M["boom2"])',
  'sr.geo.box("pylon_panel", (3.3, 0.10, 19.0), loc=(-2.1, 29.8, 9.8), mat=M["boom2"])'),
 ('''for i in range(6):
    z = 7.6 + i * 2.35
    beam(f"pylon_xa{i}", (pyl_x0 + 0.18, 26.70, z), (pyl_x1 - 0.18, 26.70, z + 2.25),
         0.10, 0.17, M["brace"])
    beam(f"pylon_xb{i}", (pyl_x1 - 0.18, 26.70, z), (pyl_x0 + 0.18, 26.70, z + 2.25),
         0.10, 0.17, M["brace"])
    sr.geo.box(f"pylon_strut{i}", (pyl_x1 - pyl_x0 - 0.2, 0.14, 0.11),
               loc=((pyl_x0 + pyl_x1) / 2, 26.72, z), mat=M["brace"])''',
  '''for i in range(8):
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
     M["brace"])'''),
 # ---- cylinders: lower elbow, four chrome rams with dark barrels
 ('''A1 = world_at(662, 98, 26.1)
A2 = world_at(686, 120, 25.7)
E1 = world_at(800, 280, 24.3)
E2 = world_at(822, 304, 23.9)
for i, (a, e) in enumerate(((A1, E1), (A2, E2))):
    sr.geo.box(f"cyl_clevis{i}", (0.55, 0.55, 0.62), loc=(a.x, a.y, a.z), rot=(0, 22, 0),
               mat=M["boom2"], bevel=0.04)
    sr.geo.cyl(f"cyl_pin{i}", 0.18, 0.9, loc=(a.x, a.y, a.z), rot=(90, 0, 0), verts=16,
               mat=M["steel_dark"])
    sr.geo.tube(f"rod{i}", a, e, 0.135, verts=18, mat=M["chrome"])
    # outer barrel: 55% of the way from the clevis
    b = a + (e - a) * 0.56
    sr.geo.tube(f"barrel{i}", a, b, 0.225, verts=18, mat=M["boom2"])
    sr.geo.box(f"cyl_end{i}", (0.62, 0.6, 0.55), loc=(e.x, e.y, e.z), rot=(0, -20, 0),
               mat=M["boom2"], bevel=0.04)''',
  '''A1 = world_at(662, 98, 26.1)
A2 = world_at(688, 122, 25.7)
E1 = world_at(800, 300, 24.3)
E2 = world_at(824, 324, 23.9)
for i, (a, e) in enumerate(((A1, E1), (A2, E2))):
    sr.geo.box(f"cyl_clevis{i}", (0.62, 0.58, 0.66), loc=(a.x, a.y, a.z), rot=(0, 22, 0),
               mat=M["boom2"], bevel=0.04)
    sr.geo.cyl(f"cyl_pin{i}", 0.19, 1.0, loc=(a.x, a.y, a.z), rot=(90, 0, 0), verts=16,
               mat=M["steel_dark"])
    for j, off in enumerate((0.0, 0.30)):
        aa = a + Vector((off, -0.12 * j, 0.02 * j))
        ee = e + Vector((off, -0.12 * j, 0.02 * j))
        sr.geo.tube(f"rod{i}{j}", aa, ee, 0.145, verts=18, mat=M["chrome"])
        b = aa + (ee - aa) * 0.52
        sr.geo.tube(f"barrel{i}{j}", aa, b, 0.235, verts=18, mat=M["boom2"])
        sr.geo.box(f"cyl_end{i}{j}", (0.64, 0.6, 0.56), loc=(ee.x, ee.y, ee.z), rot=(0, -20, 0),
                   mat=M["boom2"], bevel=0.04)'''),
 # smaller elbow
 ('sr.geo.box("arm_elbow", (2.1, 1.9, 1.8), loc=(e_mid.x, e_mid.y, e_mid.z), rot=(0, 16, 0),\n           bevel=0.09, mat=M["boom"])',
  'sr.geo.box("arm_elbow", (1.5, 1.4, 1.35), loc=(e_mid.x, e_mid.y, e_mid.z), rot=(0, 16, 0),\n           bevel=0.08, mat=M["boom"])'),
 ('sr.geo.cyl("elbow_pin", 0.46, 2.2, loc=(e_mid.x, e_mid.y - 0.65, e_mid.z), rot=(90, 0, 0),\n           verts=24, mat=M["steel"])',
  'sr.geo.cyl("elbow_pin", 0.37, 1.9, loc=(e_mid.x, e_mid.y - 0.55, e_mid.z), rot=(90, 0, 0),\n           verts=24, mat=M["steel"])'),
 ('sr.geo.ring("elbow_ring", 0.50, 0.07, loc=(e_mid.x, e_mid.y - 1.78, e_mid.z), rot=(90, 0, 0),\n            segs=24, mat=M["steel_dark"])',
  'sr.geo.ring("elbow_ring", 0.40, 0.06, loc=(e_mid.x, e_mid.y - 1.50, e_mid.z), rot=(90, 0, 0),\n            segs=24, mat=M["steel_dark"])'),
 # thinner arms, warm side plate
 ('beam("arm_upper", (UP.x, UP.y, UP.z), (e_mid.x, e_mid.y, e_mid.z), 1.7, 1.5, M["boom"],\n     bevel=0.05)',
  'beam("arm_upper", (UP.x, UP.y, UP.z), (e_mid.x, e_mid.y, e_mid.z), 1.35, 1.25, M["boom"],\n     bevel=0.05)'),
 ('beam("arm_lower", (e_mid.x, e_mid.y, e_mid.z - 0.2), (BASE.x, BASE.y, BASE.z + 0.75),\n     1.6, 1.7, M["boom"], bevel=0.05)',
  'beam("arm_lower", (e_mid.x, e_mid.y, e_mid.z - 0.2), (BASE.x, BASE.y, BASE.z + 0.75),\n     1.30, 1.45, M["boom"], bevel=0.05)'),
 # ---- bridge: dark glazing, thin dark mullions, dark shadow strip under the top chord
 ('br_box("br_glass_ref", (blen, 0.06, 0.16), (bx, glass_y - 0.06, 12.45), mat=M["bridge_top"])',
  'br_box("br_glass_shadow", (blen, 0.06, 0.30), (bx, glass_y - 0.08, 12.55), mat=M["fg_dark"])\nbr_box("br_glass_ref", (blen, 0.05, 0.07), (bx, glass_y - 0.06, 11.55), mat=M["bridge_top"])'),
 ('br_box("br_top_chord", (blen, 1.9, 0.72), (bx, BR_Y, BR_Z1 - 0.36), mat=M["bridge_top"])',
  'br_box("br_top_chord", (blen, 1.9, 0.52), (bx, BR_Y, BR_Z1 - 0.26), mat=M["bridge_top"])'),
 ('    br_box(f"br_mull{i}", (0.17, 0.22, 4.15), (x, glass_y - 0.08, 11.0), mat=M["bridge_top"])',
  '    br_box(f"br_mull{i}", (0.11, 0.18, 4.15), (x, glass_y - 0.10, 11.0), mat=M["boom2"])'),
 ('           rot=(0, math.degrees(math.atan2(3.15, 4.0)), 0), mat=M["boom2"])',
  '           rot=(0, math.degrees(math.atan2(3.15, 4.0)), 0), mat=M["boom2"])'),
 ('           rot=(0, -math.degrees(math.atan2(3.15, 4.0)), 0), mat=M["boom2"])',
  '           rot=(0, -math.degrees(math.atan2(3.15, 4.0)), 0), mat=M["boom2"])'),
 # ---- lamp thicker/darker
 ('sr.geo.cyl("lamp_post", 0.13, 9.4, loc=(lamp_x, lamp_y, 4.7), verts=12, mat=M["rail"])',
  'sr.geo.cyl("lamp_post", 0.17, 9.4, loc=(lamp_x, lamp_y, 4.7), verts=12, mat=M["steel_dark"])'),
 ('sr.geo.box("lamp_arm", (2.7, 0.12, 0.12), loc=(lamp_x, lamp_y, 9.3), mat=M["rail"])',
  'sr.geo.box("lamp_arm", (2.7, 0.15, 0.15), loc=(lamp_x, lamp_y, 9.3), mat=M["steel_dark"])'),
 # ---- foreground diagonal moved right / darker second member
 ('''d0 = 6.0
p0 = world_at(505, -90, d0)
p1 = world_at(95, 350, d0)
beam("fg_diagonal", p0, p1, 0.17, 0.26, M["fg_dark"]).visible_shadow = False''',
  '''d0 = 6.0
p0 = world_at(590, -70, d0)
p1 = world_at(150, 345, d0)
beam("fg_diagonal", p0, p1, 0.20, 0.30, M["fg_dark"]).visible_shadow = False
d1 = 6.4
q0 = world_at(620, -70, d1)
q1 = world_at(178, 340, d1)
beam("fg_diagonal2", q0, q1, 0.10, 0.16, M["fg_dark"]).visible_shadow = False'''),
 # ---- gates: wide blue panel at the top beam, no chunky middle beam
 ('    sr.geo.box(f"gate_beam2{gi}", (2 * half, 0.16, 0.12),\n               loc=(gp.x, gp.y, gh - 0.62), mat=M["rail"])',
  '    sr.geo.box(f"gate_beam2{gi}", (2 * half, 0.12, 0.08),\n               loc=(gp.x, gp.y, gh - 0.55), mat=M["steel_dark"])'),
 ('    sr.geo.box(f"gate_sign{gi}", (1.15, 0.10, 0.55),\n               loc=(gp.x - half * 0.25, gp.y - 0.14, gh - 0.85), mat=M["sign_blue"])',
  '    sr.geo.box(f"gate_sign{gi}", (2 * half - 0.35, 0.10, 0.52),\n               loc=(gp.x, gp.y - 0.14, gh - 0.62), mat=M["sign_blue"])'),
 ('    sr.geo.box(f"gate_sign_face{gi}", (0.95, 0.05, 0.02),\n               loc=(gp.x - half * 0.25, gp.y - 0.20, gh - 0.85), mat=M["sign"])',
  '    for si in range(3):\n        sr.geo.box(f"gate_sign_mark{gi}{si}", (0.28, 0.04, 0.045),\n                   loc=(gp.x - half * 0.55 + si * 0.55, gp.y - 0.20, gh - 0.62),\n                   mat=M["sign"])'),
 # ---- wind screens: reflective teal paint instead of near-black glass
 ('                   mat=M["glass_dark"])', '                   mat=M["screen"])'),
 # ---- deck rails thinner/lighter
 ('sr.geo.box("deckrail_top", (33.5, 0.07, 0.055), loc=(15.0, rail_y, 1.32), mat=M["rail_lt"])',
  'sr.geo.box("deckrail_top", (33.5, 0.06, 0.045), loc=(15.0, rail_y, 1.32), mat=M["rail_lt"])'),
 ('sr.geo.box("deckrail_mid", (33.5, 0.05, 0.04), loc=(15.0, rail_y, 0.82), mat=M["rail"])',
  'sr.geo.box("deckrail_mid", (33.5, 0.045, 0.035), loc=(15.0, rail_y, 0.82), mat=M["rail_lt"])'),
]
for a, b in rep:
    if a not in s:
        print("MISS:", a[:90].replace("\n", " | "))
    s = s.replace(a, b)

# add the tall white office block behind the boom + a couple of low containers behind the gates
anchor = '# small pallets and crates near the walkway'
add = '''# tall white office/container block behind the boom's lower arm (ref: ribbed white wall)
_ob, _od = ground_at(872, 505)
sr.geo.box("office_white", (2.3, 3.0, 6.0), loc=(_ob.x, _ob.y, 3.0), bevel=0.03,
           mat=M["crate_cream"])
sr.geo.box("office_white_top", (2.4, 3.1, 0.16), loc=(_ob.x, _ob.y, 6.05), mat=M["steel_dark"])
for i in range(6):
    sr.geo.box(f"office_rib{i}", (0.06, 0.07, 5.4), loc=(_ob.x - 0.9 + i * 0.36, _ob.y - 1.52, 3.0),
               mat=M["steel_dark"])
sr.geo.box("office_band", (2.34, 0.08, 0.55), loc=(_ob.x, _ob.y - 1.54, 4.6),
           mat=M["sign_blue"])
# low dark container row behind the gates (adds depth under the bridge)
for i, (px, feet, wd, ht, mk) in enumerate(((920, 452, 45, 55, "crate_dark"),
                                            (980, 448, 55, 48, "crate_tan"),
                                            (1060, 450, 50, 60, "crate_dark"),
                                            (1140, 452, 55, 50, "crate_blue"))):
    _p, _d = ground_at(px, feet)
    sr.geo.box(f"back_row{i}", (wd * _d / FPX, 2.2, ht * _d / FPX),
               loc=(_p.x, _p.y, ht * _d / FPX / 2), bevel=0.02, mat=M[mk])
'''
s = s.replace(anchor, add + anchor)
open(p, 'w', encoding='utf-8').write(s)
print("patched")
