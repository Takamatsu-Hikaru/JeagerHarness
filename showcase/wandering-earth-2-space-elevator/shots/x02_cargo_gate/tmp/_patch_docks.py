p = 'shots/x02_cargo_gate/build.py'
s = open(p, encoding='utf-8').read()
start = s.index('def build_dock_left():')
end = s.index('# ---------------------------------------------------------------- foreground props')
new = '''def build_dock_left():
    """Raised loading platform (fence, covered gangway, control room) on the left of frame."""
    deck_z = 1.30
    x0, x1 = 8.0, 21.0
    # platform slab (mid tone) and pale edge
    sr.geo.box("left_platform", (x1 - x0, 7.0, deck_z - APRON_Z),
               loc=((x0 + x1) / 2, 30.5, (deck_z + APRON_Z) / 2), mat=M["step"])
    sr.geo.box("left_platform_edge", (x1 - x0 + 0.2, 0.20, 0.20),
               loc=((x0 + x1) / 2, 27.05, deck_z + 0.02), mat=M["step_edge"])
    sr.geo.box("left_platform_face", (x1 - x0, 0.10, 1.4),
               loc=((x0 + x1) / 2, 27.0, 0.05), mat=M["concrete"])
    # fence: square posts + two rails, dark
    for i in range(15):
        x = x0 + i * (x1 - x0) / 14
        sr.geo.box(f"left_fence_post{i}", (0.07, 0.07, 1.05), loc=(x, 26.92, deck_z + 0.62),
                   mat=M["rail"])
    for z in (deck_z + 1.12, deck_z + 0.65):
        sr.geo.box(f"left_fence_rail{int(z*10)}", (x1 - x0 + 0.2, 0.05, 0.05),
                   loc=((x0 + x1) / 2, 26.92, z), mat=M["rail"])
    # covered gangway above (screen y ~235..265)
    gz = 3.95
    sr.geo.box("left_gang_deck", (8.5, 3.0, 0.22), loc=(12.0, 25.9, gz), mat=M["tower"])
    sr.geo.box("left_gang_fascia", (8.7, 0.12, 0.30), loc=(12.0, 24.34, gz - 0.08), mat=M["frame_pale"])
    sr.geo.box("left_gang_roof", (8.7, 3.2, 0.16), loc=(12.0, 26.0, gz + 2.0), mat=M["tower_dark"])
    sr.geo.box("left_gang_roof_edge", (8.7, 0.14, 0.22), loc=(12.0, 24.5, gz + 2.0), mat=M["frame_pale"])
    # railings on the gangway
    for sx in (1, -1):
        yy = 25.9 + sx * 1.5
        sr.geo.box(f"left_gang_wall{sx}", (8.6, 0.09, 0.95), loc=(12.0, yy, gz + 0.65),
                   mat=M["frame_pale"])
        for i in range(5):
            xx = 8.0 + i * 2.0
            sr.geo.tube(f"left_gang_post{sx}{i}", (xx, yy, gz + 0.15), (xx, yy, gz + 1.95), 0.05,
                        verts=6, mat=M["rail_pale"])
    # support columns platform -> gangway
    for x in (8.9, 12.0, 15.1, 18.2):
        sr.geo.box(f"left_col{int(x*10)}", (0.30, 0.30, gz - deck_z),
                   loc=(x, 27.3, (gz + deck_z) / 2), mat=M["rail"])
    # control room behind / above the gangway, with dark glazing band
    sr.geo.box("left_room", (9.0, 6.0, 4.2), loc=(12.5, 31.5, 6.4), mat=M["frame_pale"])
    sr.geo.box("left_room_glass", (7.6, 0.08, 1.5), loc=(12.5, 28.44, 6.5), mat=M["glass"])
    sr.geo.box("left_room_sill", (7.8, 0.12, 0.55), loc=(12.5, 28.4, 5.62), mat=M["wall_pale"])
    sr.geo.box("left_room_band", (7.8, 0.12, 0.22), loc=(12.5, 28.4, 7.35), mat=M["frame_pale"])
    for i in range(7):
        sr.geo.box(f"left_room_mull{i}", (0.09, 0.14, 1.6), loc=(9.1 + i * 1.15, 28.38, 6.5),
                   mat=M["frame_pale"])
    # dark containers beside the car (screen x 200..330)
    sr.geo.box("left_containers", (6.6, 2.6, 2.3), loc=(6.6, 22.6, 0.55), mat=M["tower"])
    sr.geo.box("left_cont_top", (6.8, 2.8, 0.14), loc=(6.6, 22.6, 1.76), mat=M["frame_pale"])
    sr.geo.box("left_cont_sign", (2.2, 0.08, 0.65), loc=(6.6, 21.24, 1.0), mat=M["gate_edge"])
    for i in range(5):
        sr.geo.box(f"left_cont_rib{i}", (0.06, 0.04, 2.1), loc=(4.0 + i * 1.3, 21.28, 0.5),
                   mat=M["tower_dark"])


def build_dock_right():
    """Concrete dock wall + walkway + glazed control cabin, right side of frame."""
    x0, x1 = -5.4, -21.0
    wall_top = 3.10
    sr.geo.box("right_wall", (abs(x1 - x0), 1.4, wall_top - APRON_Z),
               loc=((x0 + x1) / 2, 28.0, (wall_top + APRON_Z) / 2), mat=M["wall_pale"])
    # vertical seams + horizontal joint + darker base
    for i in range(8):
        x = -6.3 - i * 1.85
        sr.geo.box(f"right_wall_seam{i}", (0.06, 0.04, wall_top - APRON_Z - 0.35),
                   loc=(x, 27.28, (wall_top + APRON_Z) / 2 + 0.15), mat=M["frame_pale"])
    sr.geo.box("right_wall_joint", (abs(x1 - x0), 0.05, 0.08), loc=((x0 + x1) / 2, 27.27, 1.2),
               mat=M["frame_pale"])
    sr.geo.box("right_wall_base", (abs(x1 - x0), 0.10, 0.55), loc=((x0 + x1) / 2, 27.26, -0.85),
               mat=M["concrete"])
    sr.geo.box("right_wall_edge", (abs(x1 - x0), 0.18, 0.16), loc=((x0 + x1) / 2, 27.3, wall_top),
               mat=M["frame_pale"])
    # low fence at the wall base along the apron
    for i in range(10):
        x = -5.9 - i * 1.6
        sr.geo.tube(f"right_base_post{i}", (x, 26.6, APRON_Z), (x, 26.6, APRON_Z + 1.0), 0.035,
                    verts=6, mat=M["rail"])
    sr.geo.tube("right_base_rail", (-5.9, 26.6, APRON_Z + 1.0), (-21.0, 26.6, APRON_Z + 1.0), 0.04,
                verts=6, mat=M["rail"])
    # walkway deck above the wall
    deck_z = 3.28
    sr.geo.box("right_deck", (16.0, 2.4, 0.26), loc=(-13.0, 28.8, deck_z), mat=M["tower"])
    sr.geo.box("right_deck_edge", (16.0, 0.14, 0.34), loc=(-13.0, 27.62, deck_z + 0.18),
               mat=M["frame_pale"])
    for i in range(12):
        x = -5.6 - i * 1.4
        sr.geo.tube(f"right_rail_post{i}", (x, 27.68, deck_z + 0.30), (x, 27.68, deck_z + 1.35), 0.04,
                    verts=6, mat=M["frame_pale"])
    for z in (deck_z + 1.35, deck_z + 0.80):
        sr.geo.tube(f"right_rail_{int(z*10)}", (-5.4, 27.68, z), (-21.0, 27.68, z), 0.05,
                    verts=8, mat=M["frame_pale"])
    # awning beam over the walkway
    sr.geo.box("right_awning", (15.4, 1.7, 0.30), loc=(-13.3, 27.3, 4.70), mat=M["frame_pale"])
    sr.geo.box("right_awning_lip", (15.4, 0.12, 0.12), loc=(-13.3, 26.44, 4.58), mat=M["wall_pale"])
    # under-deck vertical braces
    for i in range(8):
        x = -6.2 - i * 1.95
        sr.geo.box(f"right_brace{i}", (0.14, 0.4, 1.0), loc=(x, 27.75, deck_z - 0.55), mat=M["rail"])
    # glazed control cabin above right: white frame grid + dark glass
    sr.geo.box("right_cabin_body", (12.4, 5.0, 3.2), loc=(-13.5, 31.8, 6.15), mat=M["frame_pale"])
    sr.geo.box("right_cabin_glass", (11.4, 0.10, 1.75), loc=(-13.5, 29.24, 6.05), mat=M["glass"])
    sr.geo.box("right_cabin_sill", (11.6, 0.18, 0.34), loc=(-13.5, 29.2, 5.10), mat=M["wall_pale"])
    sr.geo.box("right_cabin_top", (11.6, 0.18, 0.28), loc=(-13.5, 29.2, 7.00), mat=M["frame_pale"])
    for i in range(10):
        x = -19.2 + i * 1.25
        sr.geo.box(f"right_mull{i}", (0.08, 0.16, 1.95), loc=(x, 29.18, 6.05), mat=M["frame_pale"])
    for i in range(3):
        bx = -8.6 - i * 2.2
        sr.geo.box(f"right_brace_diag{i}", (2.4, 0.12, 0.12), loc=(bx, 29.10, 5.6),
                   rot=(0, radians(42), 0), mat=M["frame_pale"])
    sr.geo.box("right_cabin_roof", (12.8, 5.2, 0.25), loc=(-13.5, 31.8, 7.85), mat=M["frame_pale"])
    sr.geo.box("right_roof_edge", (12.8, 0.16, 0.28), loc=(-13.5, 29.25, 7.85), mat=M["wall_pale"])
    # stair tower at far right: white posts + diagonal flight (mostly at frame edge)
    for i in range(4):
        x = -17.4 - i * 1.4
        sr.geo.box(f"right_stair_post{i}", (0.12, 0.12, 5.2), loc=(x, 28.6, 5.0), mat=M["frame_pale"])
    for i in range(10):
        sr.geo.box(f"right_stair{i}", (1.0, 1.0, 0.10),
                   loc=(-17.8 - i * 0.55, 28.5, 3.4 + i * 0.36), mat=M["frame_pale"])
    sr.geo.tube("right_stair_rail", (-17.2, 28.0, 4.6), (-23.2, 28.0, 7.4), 0.045, verts=6,
                mat=M["frame_pale"])
    # support columns
    for x in (-6.8, -10.4, -14.0, -17.6):
        sr.geo.box(f"right_col{int(-x*10)}", (0.35, 0.35, deck_z - APRON_Z),
                   loc=(x, 27.9, (deck_z + APRON_Z) / 2), mat=M["rail"])


'''
s = s[:start] + new + s[end:]
open(p, 'w', encoding='utf-8').write(s)
print('rewritten')
