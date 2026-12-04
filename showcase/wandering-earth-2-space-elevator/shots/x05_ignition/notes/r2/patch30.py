p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()


def rep(a, b, n=1):
    global s
    if a not in s:
        print('MISS:', a[:110])
        return
    s = s.replace(a, b, n)


# ---------- fire: narrower cores, more orange body ----------
rep('(0.489 * W, 0.190 * H), (0.521 * W, 0.190 * H),\n                            (0.505 * W, 1.06 * H), (0.452 * W, 1.06 * H)]',
    '(0.487 * W, 0.190 * H), (0.517 * W, 0.190 * H),\n                            (0.486 * W, 1.06 * H), (0.452 * W, 1.06 * H)]')
rep('(0.375 * W, 0.352 * H), (0.411 * W, 0.352 * H),\n                             (0.395 * W, 1.06 * H), (0.345 * W, 1.06 * H)]',
    '(0.378 * W, 0.352 * H), (0.408 * W, 0.352 * H),\n                             (0.384 * W, 1.06 * H), (0.352 * W, 1.06 * H)]')
rep('(1.0, 0.66, 0.34), 2.6, seed=4.4, streak=11.0)', '(1.0, 0.60, 0.26), 2.2, seed=4.4, streak=11.0)')
rep('(1.0, 0.66, 0.34), 2.4, seed=8.2, streak=11.0)', '(1.0, 0.60, 0.26), 2.1, seed=8.2, streak=11.0)')
rep('(1.0, 0.28, 0.05), 2.3, seed=2.1, streak=8.0)', '(1.0, 0.30, 0.055), 2.8, seed=2.1, streak=8.0)')
rep('(1.0, 0.28, 0.05), 2.1, seed=6.7, streak=8.5)', '(1.0, 0.30, 0.055), 2.6, seed=6.7, streak=8.5)')
rep('("far", Mw, FLAME_DIR_FAR, 0.46, FLAME_LEN + 1.0, 3.0),',
    '("far", Mw, FLAME_DIR_FAR, 0.38, FLAME_LEN + 1.0, 2.2),')
rep('("near", Mn, FLAME_DIR_NEAR, 0.42, FLAME_LEN, 2.7),',
    '("near", Mn, FLAME_DIR_NEAR, 0.35, FLAME_LEN, 2.0),')
# mouth halos: mushroom-shaped, less pale
rep('''    cards.append(glow_card("halo_mouth_far", [(0.448 * W, 0.150 * H), (0.556 * W, 0.150 * H),
                                             (0.566 * W, 0.275 * H), (0.438 * W, 0.275 * H)],
                           10.6, (1.0, 0.60, 0.30), 0.35, y_soft=1.0, seed=4.0))
    cards.append(glow_card("halo_mouth_near", [(0.344 * W, 0.315 * H), (0.444 * W, 0.315 * H),
                                              (0.452 * W, 0.425 * H), (0.336 * W, 0.425 * H)],
                           9.5, (1.0, 0.58, 0.28), 0.28, y_soft=1.0, seed=5.0))''',
'''    cards.append(glow_card("halo_mouth_far", [(0.450 * W, 0.148 * H), (0.554 * W, 0.148 * H),
                                             (0.562 * W, 0.320 * H), (0.442 * W, 0.320 * H)],
                           10.6, (1.0, 0.56, 0.26), 0.24, y_soft=1.1, seed=4.0))
    cards.append(glow_card("halo_mouth_near", [(0.346 * W, 0.310 * H), (0.440 * W, 0.310 * H),
                                              (0.448 * W, 0.470 * H), (0.338 * W, 0.470 * H)],
                           9.5, (1.0, 0.54, 0.24), 0.20, y_soft=1.1, seed=5.0))''')
# merge wall: less blown white
rep('(1.0, 0.80, 0.56), 0.0, seed=16.2, streak=12.0)',
    '(1.0, 0.72, 0.44), 0.0, seed=16.2, streak=12.0)')
rep('_key_strength(merge_core, [(F0, 0.0), (615, 0.0), (632, 1.8), (645, 4.0), (F1, 6.0)])',
    '_key_strength(merge_core, [(F0, 0.0), (615, 0.0), (632, 1.6), (645, 3.4), (F1, 4.6)])')

# ---------- bells: drop the box petals (cog look), keep the wavy lip ----------
old_petals = '''    # ten shallow cream tabs behind the lip give the scalloped silhouette
    for i in range(10):
        a = 2 * math.pi * i / 10 + 0.32
        radial = e1 * math.cos(a) + e2 * math.sin(a)
        pos = M0 + radial * (R * 1.10) - axis * 0.010
        tang = -e1 * math.sin(a) + e2 * math.cos(a)
        rot = Matrix((radial, tang, axis)).transposed().to_4x4()
        me = bpy.data.meshes.new(f"noz_petal_{nm}_{i}")
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(R * 0.20, R * 0.17, R * 0.055), verts=bm.verts)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(M["rim"])
        ob = bpy.data.objects.new(f"noz_petal_{nm}_{i}", me)
        ob.matrix_world = Matrix.Translation(pos) @ rot
        bpy.context.collection.objects.link(ob)
        objs.append(ob)'''
rep(old_petals, '')
# lip ring darker/thinner; wavy lip thicker cream
rep('    objs.append(_ring_at(f"noz_lip_{nm}", R * 0.955, R * 0.040, M0, axis, M["rim"], 48))',
    '    objs.append(_ring_at(f"noz_lip_{nm}", R * 0.95, R * 0.028, M0, axis, M["rim"], 48))')
rep('    objs.append(curve_tube(f"noz_lipwave_{nm}", pts, R * 0.050, M["rim"], cyclic=True, res=4))',
    '    objs.append(curve_tube(f"noz_lipwave_{nm}", pts, R * 0.062, M["rim"], cyclic=True, res=4))')

# ---------- right clamp: thicker pipe, bigger tab; lower pipe hidden early ----------
rep('objs.append(_tube_obj("right_vpipe", A, B, 0.115, M["clamp"], 18))',
    'objs.append(_tube_obj("right_vpipe", A, B, 0.155, M["clamp"], 18))')
rep('objs.append(curve_tube("right_arm", [world(p) for p in arm_pts], 0.105, M["clamp"], res=5))',
    'objs.append(curve_tube("right_arm", [world(p) for p in arm_pts], 0.115, M["clamp"], res=5))')
rep('''    objs.append(screen_bar("right_tab", (0.868, 0.238, 13.60), (0.938, 0.190, 13.55),
                           74.0, 0.22, M["clamp_lit"]))''',
'''    objs.append(screen_bar("right_tab", (0.862, 0.242, 13.60), (0.944, 0.186, 13.55),
                           88.0, 0.24, M["clamp_lit"]))''')
# hide the big lower-right pipe until the smoke clears (it only reads from ~618)
old_pipe = '''    p0 = world((1.06, 0.545, 9.2))
    p1 = world((0.770, 1.03, 6.4))
    objs.append(_tube_obj("right_low_pipe", p0, p1, 0.27, M["pipe"], 22))
    objs.append(_tube_obj("right_low_pipe_hi", p0 + Vector((-0.12, -0.22, 0.08)),
                          p1 + Vector((-0.12, -0.22, 0.08)), 0.06, M["clamp_lit"], 12))
    for i, t in enumerate((0.32, 0.62)):
        c = p0.lerp(p1, t)
        objs.append(_disc_at(f"right_low_clamp_{i}", 0.31, c,
                             (p1 - p0).normalized(), M["clamp"], 18))
    objs.append(_tube_obj("right_low_pipe2", world((1.03, 0.60, 8.6)),
                          world((0.865, 1.02, 6.2)), 0.08, M["dark"], 12))'''
new_pipe = old_pipe + '''
    # the lower pipe is swallowed by smoke early in the shot and emerges after ~615
    for ob in objs:
        if ob.name.startswith("right_low"):
            for f, s in ((F0, 0.001), (605, 0.001), (625, 0.55), (F1, 1.0)):
                ob.scale = (s, s, s)
                ob.keyframe_insert("scale", frame=f)'''
rep(old_pipe, new_pipe)

# ---------- sky / clouds: teal more present, lower-right paler ----------
rep('tealcol.outputs[0].default_value = (0.22, 0.40, 0.35, 1)',
    'tealcol.outputs[0].default_value = (0.19, 0.40, 0.35, 1)')
rep('''    for f, col in ((F0, (0.22, 0.40, 0.35, 1)), (618, (0.26, 0.39, 0.33, 1)),
                   (640, (0.38, 0.34, 0.26, 1)), (F1, (0.44, 0.38, 0.28, 1))):''',
'''    for f, col in ((F0, (0.19, 0.40, 0.35, 1)), (618, (0.24, 0.39, 0.33, 1)),
                   (640, (0.38, 0.34, 0.26, 1)), (F1, (0.44, 0.38, 0.28, 1))):''')
rep('c("cl_sky_r", (0.72 * Wp, -0.04 * Hp, 1.02 * Wp, 0.30 * Hp), 42.0,\n      (0.55, 0.62, 0.60), 0.32, 2.8, 1.0, (0.5, 0.5))',
    'c("cl_sky_r", (0.72 * Wp, -0.04 * Hp, 1.02 * Wp, 0.30 * Hp), 42.0,\n      (0.50, 0.58, 0.56), 0.24, 2.8, 1.0, (0.5, 0.5))')
rep('c("cl_right_low2", (0.66 * Wp, 0.70 * Hp, 0.94 * Wp, 1.04 * Hp), 11.0,\n      (0.42, 0.36, 0.29), 0.66, 2.8, 6.0, (0.5, 0.5))',
    'c("cl_right_low2", (0.66 * Wp, 0.70 * Hp, 0.94 * Wp, 1.04 * Hp), 11.0,\n      (0.55, 0.50, 0.42), 0.70, 2.8, 6.0, (0.5, 0.5))')

# ---------- left: cooler machine fill, warmer wall ----------
rep('''    L = sr.light.area("left_cool", world((0.02, 0.04, 10.5)),
                      world((0.15, 0.28, 12.8)), size=9.0, power=650.0,
                      rgb=(0.72, 0.80, 0.84))''',
'''    L = sr.light.area("left_cool", world((0.02, 0.04, 10.5)),
                      world((0.15, 0.28, 12.8)), size=9.0, power=1100.0,
                      rgb=(0.70, 0.80, 0.90))''')

open(p, 'w', encoding='utf-8').write(s)
print('done')
