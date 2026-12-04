"""One-off: splice the improved build functions into build.py."""
p = r"D:\Craft\projects\shot-replica\shots\x03_platform\build.py"
s = open(p, encoding="utf-8").read()
start = s.index("def build_tower(side):")
end = s.index("# ---------------------------------------------------------------- build")
new = r'''def build_tower(side):
    """side=+1 -> left of image (+X), -1 -> right. Camera sees the +Y (near) face."""
    tag = "L" if side > 0 else "R"
    xi0, xi1 = side * TOWER_X, side * (TOWER_X + TOWER_THICK)
    x0, x1 = min(xi0, xi1), max(xi0, xi1)
    zc = (TOWER_Z0 + TOWER_Z1) / 2
    sz = TOWER_Z1 - TOWER_Z0
    yc = (TOWER_Y0 + TOWER_Y1) / 2
    sy = TOWER_Y1 - TOWER_Y0
    yn = TOWER_Y1
    # main body
    sr.geo.box(f"tower_{tag}_body", (x1 - x0, sy, sz), loc=((x0 + x1) / 2, yc, zc), mat=M["tower"])
    # ---- near (+Y) face: vertical ribs, frames, recessed panels
    nx = 9
    for i in range(nx + 1):
        x = x0 + 1.2 + i * (x1 - x0 - 2.4) / nx
        sr.geo.box(f"tower_{tag}_nrib{i}", (0.8, 0.9, sz - 2.0),
                   loc=(x, yn + 0.45, zc), mat=M["tower_rib"])
    for k, z in enumerate(range(-8, int(TOWER_Z1), 26)):
        sr.geo.box(f"tower_{tag}_nframe{k}", (x1 - x0 - 2.0, 1.0, 1.2),
                   loc=((x0 + x1) / 2, yn + 0.55, z), mat=M["tower_rib"])
        sr.geo.box(f"tower_{tag}_ngap{k}", (x1 - x0 - 4.0, 0.5, 1.1),
                   loc=((x0 + x1) / 2, yn + 0.4, z - 2.6), mat=M["tower_recess"])
    for k, z in enumerate((-3, 23, 49, 75, 101, 127)):
        sr.geo.box(f"tower_{tag}_npanel{k}", (x1 - x0 - 7.0, 0.45, 18.0),
                   loc=((x0 + x1) / 2, yn + 0.22, z), mat=M["tower_recess"])
    # pale concrete strip on the outer part of the near face (right edge of the frame)
    cw = 17.0
    cx = (x0 + cw / 2 + 1.0) if side < 0 else (x1 - cw / 2 - 1.0)
    sr.geo.box(f"tower_{tag}_concrete", (cw, 0.8, sz - 4), loc=(cx, yn + 0.62, zc - 3), mat=M["concrete"])
    for i in range(5):
        sx2 = cx - cw / 2 + (i + 1) * cw / 6
        sr.geo.box(f"tower_{tag}_seam{i}", (0.16, 1.0, sz - 6), loc=(sx2, yn + 0.85, zc - 3),
                   mat=M["tower_recess"])
    # bright vertical pipe at the inner-near corner
    sr.geo.cyl(f"tower_{tag}_corner_pipe", 0.55, sz, loc=(side * (TOWER_X + 1.1), yn + 0.9, zc),
               verts=12, mat=M["cabinet"])
    # ---- inner face ribs + frames
    n = int((TOWER_Y1 - TOWER_Y0) / 3.2)
    for i in range(n + 1):
        y = TOWER_Y0 + i * (TOWER_Y1 - TOWER_Y0) / n
        sr.geo.box(f"tower_{tag}_rib{i}", (0.9, 0.85, sz - 1.5),
                   loc=(side * (TOWER_X + 0.35), y, zc), mat=M["tower_rib"])
    for k, z in enumerate(range(-10, int(TOWER_Z1), 22)):
        sr.geo.box(f"tower_{tag}_frame{k}", (1.4, sy - 1.0, 1.0),
                   loc=(side * (TOWER_X + 0.6), yc, z), mat=M["tower_rib"])
        sr.geo.box(f"tower_{tag}_frameb{k}", (1.0, sy - 1.0, 0.5),
                   loc=(side * (TOWER_X + 0.6), yc, z - 2.2), mat=M["tower_recess"])
    # pipes running up the inner face
    for j, y in enumerate((-2.0, -30.0, -48.0)):
        sr.geo.tube(f"tower_{tag}_pipe{j}", (side * (TOWER_X + 0.8), y, TOWER_Z0),
                    (side * (TOWER_X + 0.8), y, TOWER_Z1), 0.42, verts=10, mat=M["tower_rib"])
    # recessed dark panels on the inner face
    for k, y in enumerate((-12.0, -26.0, -40.0)):
        sr.geo.box(f"tower_{tag}_panel{k}", (0.5, 9.0, 26.0),
                   loc=(side * (TOWER_X + 0.1), y, 12 + k * 5), mat=M["tower_recess"])
    # white equipment cabinet on the near face, high up
    cpx = (1162, 80) if side < 0 else (48, 92)
    cp = unproject_plane(cam, KEY_FRAME, cpx, 'y', TOWER_Y1 + 0.55)
    sr.geo.box(f"tower_{tag}_cabinet", (11.0, 1.4, 15.0), loc=cp, mat=M["cabinet"], bevel=0.25)
    sr.geo.cyl(f"tower_{tag}_emblem", 1.25, 0.4, loc=cp + Vector((0.8, 0.9, -2.6)),
               rot=(90, 0, 0), verts=24, mat=M["tower_rib"])
    sr.geo.box(f"tower_{tag}_cabbox1", (1.6, 1.2, 1.0), loc=cp + Vector((-3.4, 0.9, 4.6)),
               mat=M["cabinet"])
    sr.geo.box(f"tower_{tag}_cabbox2", (1.6, 1.2, 1.0), loc=cp + Vector((3.2, 0.9, -5.2)),
               mat=M["cabinet"])
    sr.geo.box(f"tower_{tag}_cabshadow", (11.2, 0.5, 1.2), loc=cp + Vector((0, 0.5, -8.0)),
               mat=M["tower_recess"])


def build_arm(side):
    tag = "L" if side > 0 else "R"
    Mx = unproject_plane(cam, KEY_FRAME, (205 if side > 0 else 1040, 150), 'x', side * TOWER_X)
    Ex = unproject_plane(cam, KEY_FRAME, (300 if side > 0 else 950, 215), 'x', side * 46.0)
    Cx = unproject_plane(cam, KEY_FRAME, (455 if side > 0 else 845, 304), 'z', 23.0)
    print(f"[x03] arm {tag}: M={tuple(round(v,1) for v in Mx)} E={tuple(round(v,1) for v in Ex)} "
          f"C={tuple(round(v,1) for v in Cx)}")
    d1 = (Ex - Mx).normalized()
    d2 = (Cx - Ex).normalized()
    # upper link: thick sleeve + bright rod
    sr.geo.tube(f"arm{tag}_upper", Mx, Ex, 1.7, verts=16, mat=M["arm"])
    sr.geo.tube(f"arm{tag}_upper_rod", Mx + (Ex - Mx) * 0.58, Ex - d1 * 0.4, 0.85, verts=12, mat=M["hydraulic"])
    # hydraulic ram alongside the upper link
    side_vec = d1.cross(Vector((0, 0, 1))).normalized()
    off = side_vec * 2.9 + Vector((0, 0, -0.6))
    sr.geo.tube(f"arm{tag}_ram_sleeve", Mx + off, Mx + off + (Ex - Mx) * 0.52, 1.0, verts=12, mat=M["arm"])
    sr.geo.tube(f"arm{tag}_ram", Mx + off + (Ex - Mx) * 0.42, Ex + off * 0.55, 0.6, verts=10, mat=M["hydraulic"])
    # lower link: long cylinder with rings
    sr.geo.tube(f"arm{tag}_lower", Ex, Cx, 1.45, verts=16, mat=M["arm"])
    sr.geo.tube(f"arm{tag}_lower_end", Ex + (Cx - Ex) * 0.55, Cx - d2 * 0.5, 0.95, verts=12, mat=M["arm_light"])
    for t in (0.14, 0.28, 0.42, 0.56, 0.70):
        p = Ex + (Cx - Ex) * t
        ring = sr.geo.cyl(f"arm{tag}_ring_{int(t*100)}", 1.62, 0.6, loc=p, verts=16, mat=M["arm"])
        ring.rotation_mode = 'QUATERNION'
        ring.rotation_quaternion = (Cx - Ex).to_track_quat('Z', 'Y')
    # elbow joint block
    el = sr.geo.cyl(f"arm{tag}_elbow", 2.3, 4.2, loc=Ex, verts=18, mat=M["arm"])
    el.rotation_mode = 'QUATERNION'
    el.rotation_quaternion = Vector((0, 1, 0)).to_track_quat('Z', 'Y')
    # clamp head + fingers at the car end
    sr.geo.box(f"arm{tag}_head", (4.4, 3.8, 3.2), loc=Cx + Vector((0, 0, -1.6)), mat=M["arm"])
    sr.geo.box(f"arm{tag}_finger_a", (1.5, 1.7, 4.2), loc=Cx + Vector((1.9, 0, -4.2)), mat=M["hose"])
    sr.geo.box(f"arm{tag}_finger_b", (1.5, 1.7, 4.2), loc=Cx + Vector((-1.9, 0, -4.2)), mat=M["hose"])
    sr.geo.cyl(f"arm{tag}_head_pin", 0.8, 5.0, loc=Cx + Vector((0, 0, -1.6)), rot=(0, 90, 0),
               verts=12, mat=M["hydraulic"])
    sr.geo.box(f"arm{tag}_pad", (3.4, 2.6, 0.9), loc=Cx + Vector((0, 0, -6.4)), mat=M["hose"])
    # hoses looping under the arm
    mid = Mx + (Ex - Mx) * 0.35
    hose(f"arm{tag}_hose", [Mx + Vector((0, 1.5, -5)), mid + Vector((0, 8, -20)),
                            Ex + Vector((0, 6, -14)), Ex + Vector((0, 2.2, -2.0))],
         0.30, M["hose"])
    hose(f"arm{tag}_hose2", [Ex + Vector((0, 0, -2.5)), Cx + Vector((0, 5, -9)),
                             Cx + Vector((0, 0, -2.5))], 0.24, M["hose"])
    # fixed carriage beam from the tower toward the car
    b0 = Vector((side * (TOWER_X - 2), -4.0, 3.0))
    b1 = Vector((side * 23.0, 2.0, 2.0))
    box_between(f"arm{tag}_rail", b0, b1, 3.0, 2.4, M["arm_light"])
    cyl = sr.geo.cyl(f"arm{tag}_rail_cyl", 1.0, (b1 - b0).length, loc=b0, verts=12,
                     mat=M["hydraulic"])
    cyl.rotation_mode = 'QUATERNION'
    cyl.rotation_quaternion = (b1 - b0).to_track_quat('Z', 'Y')
    sr.geo.box(f"arm{tag}_carriage", (4.0, 4.5, 3.0), loc=b1 - (b1 - b0).normalized() * 8,
               mat=M["tower_rib"])


def build_cables(guides):
    for k, p in guides.items():
        top = p + Vector((math.copysign(0.6, p.x), math.copysign(1.2, p.y), 0)) + Vector((0, 0, 235))
        sr.geo.tube(f"guide_{k}", p, top, 0.30, verts=8, mat=M["cable"])
    for i, px in enumerate((596, 616)):
        base = sr.proj.unproject(cam, KEY_FRAME, (px, 300), 420.0)
        top = base + Vector((0, 0, 260))
        sr.geo.tube(f"bg_cable_{i}", base, top, 0.18, verts=6, mat=M["cable_dark"])
    for side in (1, -1):
        tag = "L" if side > 0 else "R"
        for i, (y, ztop, ybot, zbot) in enumerate(((-20, 150, -6, 30), (-34, 150, -16, 18),
                                                  (-6, 150, 4, 44))):
            a = Vector((side * (TOWER_X + 1.0), y, ztop))
            b = Vector((side * (TOWER_X - 5.0), ybot, zbot))
            sr.geo.tube(f"stay_{tag}{i}", b, a, 0.16, verts=6, mat=M["cable"])
    sr.geo.tube("stay_cross_L", Vector((80, -30, 150)), Vector((30, 20, 70)), 0.14, verts=6, mat=M["cable"])
    sr.geo.tube("stay_cross_R", Vector((-80, -30, 150)), Vector((-30, 20, 80)), 0.14, verts=6, mat=M["cable"])


def build_background():
    texdir = ROOT + "\\shots\\x03_platform\\tex"
    far_mat = image_emit("x03_bg_far", texdir + "\\bg_far.png", 1.0)
    apron_mat = image_emit("x03_bg_apron", texdir + "\\bg_apron.png", 1.0)
    far = sr.proj.quad_at("bg_far", cam, KEY_FRAME,
                          [(-200, -150), (1480, -150), (1480, 300), (-200, 300)],
                          [BG_SEA_DEPTH[0]] * 2 + [BG_SEA_DEPTH[1]] * 2, mat=far_mat)
    far.visible_shadow = False
    apron = sr.proj.quad_at("bg_apron", cam, KEY_FRAME,
                            [(-200, 240), (1480, 240), (1480, 400), (-200, 400)],
                            [BG_APRON_DEPTH[0]] * 2 + [BG_APRON_DEPTH[1]] * 2, mat=apron_mat)
    apron.visible_shadow = False


def build_steam():
    if not STEAM:
        return
    specs = (("steam_L1", (60, 500), 150, 95, 1.0), ("steam_L2", (210, 465), 175, 65, 2.0),
             ("steam_R1", (1225, 495), 145, 100, 3.0), ("steam_R2", (1080, 455), 170, 70, 4.0),
             ("steam_base_L", (390, 525), 195, 60, 5.0), ("steam_base_R", (830, 520), 200, 62, 6.0),
             ("steam_mid", (640, 545), 240, 85, 7.0))
    for name, px, depth, size, seed in specs:
        p = sr.proj.unproject(cam, KEY_FRAME, px, depth)
        v = sr.fx.smoke_volume(name, p, (size, size * 0.75, size * 0.62), 0.30,
                               (0.95, 0.96, 0.96), noise_scale=0.85, drift=(1.5, 0, 2.5), seed=seed)
        v.visible_shadow = False
        v.scale = (0.9, 0.9, 0.9)
        v.keyframe_insert("scale", frame=F0)
        v.scale = (1.2, 1.2, 1.15)
        v.keyframe_insert("scale", frame=F1)


'''
s = s[:start] + new + s[end:]
open(p, "w", encoding="utf-8").write(s)
print("replaced ok")
