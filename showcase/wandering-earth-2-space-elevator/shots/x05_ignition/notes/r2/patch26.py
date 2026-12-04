p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()


def rep(a, b, n=1):
    global s
    if a not in s:
        print('MISS:', a[:110])
        return
    s = s.replace(a, b, n)


# ---------------- fire: hot core dominates, orange body is the sheath ----------------
rep('(1.0, 0.26, 0.04), 3.0, seed=2.1, streak=8.0)', '(1.0, 0.30, 0.06), 1.6, seed=2.1, streak=8.0)')
rep('(1.0, 0.54, 0.22), 1.9, seed=4.4, streak=11.0)', '(1.0, 0.72, 0.44), 3.4, seed=4.4, streak=11.0)')
rep('(1.0, 0.26, 0.04), 2.8, seed=6.7, streak=8.5)', '(1.0, 0.30, 0.06), 1.5, seed=6.7, streak=8.5)')
rep('(1.0, 0.54, 0.22), 1.8, seed=8.2, streak=11.0)', '(1.0, 0.72, 0.44), 3.2, seed=8.2, streak=11.0)')
rep('(1.0, 0.26, 0.045), 0.7, 11.3, 6.0)', '(1.0, 0.30, 0.06), 0.5, 11.3, 6.0)')
rep('(1.0, 0.26, 0.045), 0.65, 12.9, 6.0))):', '(1.0, 0.30, 0.06), 0.45, 12.9, 6.0))):')
rep('(1.0, 0.36, 0.09), 0.0, seed=14.6, streak=9.0)', '(1.0, 0.44, 0.14), 0.0, seed=14.6, streak=9.0)')
rep('(1.0, 0.60, 0.28), 0.0, seed=16.2, streak=12.0)', '(1.0, 0.74, 0.48), 0.0, seed=16.2, streak=12.0)')
rep('_key_strength(merge, [(F0, 0.0), (615, 0.0), (632, 0.9), (645, 2.0), (F1, 3.2)])',
    '_key_strength(merge, [(F0, 0.0), (615, 0.0), (632, 1.0), (645, 2.2), (F1, 3.4)])')
rep('_key_strength(merge_core, [(F0, 0.0), (615, 0.0), (632, 1.3), (645, 3.0), (F1, 4.8)])',
    '_key_strength(merge_core, [(F0, 0.0), (615, 0.0), (632, 1.8), (645, 4.0), (F1, 6.0)])')
rep('("far", Mw, FLAME_DIR_FAR, 0.42, FLAME_LEN + 1.0, 3.2),',
    '("far", Mw, FLAME_DIR_FAR, 0.44, FLAME_LEN + 1.0, 3.6),')
rep('("near", Mn, FLAME_DIR_NEAR, 0.38, FLAME_LEN, 2.8),',
    '("near", Mn, FLAME_DIR_NEAR, 0.40, FLAME_LEN, 3.2),')

# ---------------- bells: soft hot throat (gradient emission) instead of a hard white disc ------
rep('''    # hot throat dish (radial white-hot), then a hotter small core
    objs.append(_disc_at(f"noz_throat_{nm}", R * 0.70, M0 - axis * 0.030, axis, glow_mat, 48))
    objs.append(_disc_at(f"noz_core_{nm}", R * 0.40, M0 - axis * 0.045, axis, M["hot_core"], 40))''',
'''    # hot throat dish (radial white-hot), then a hotter small core
    objs.append(_disc_at(f"noz_throat_{nm}", R * 0.72, M0 - axis * 0.030, axis,
                         M["throat_grad"], 48))
    objs.append(_disc_at(f"noz_core_{nm}", R * 0.38, M0 - axis * 0.045, axis, M["hot_core"], 40))''')
rep('''    M["hot"] = sr.mat.emit("x05_throat", (1.0, 0.62, 0.32), 7.0)''',
'''    M["hot"] = sr.mat.emit("x05_throat", (1.0, 0.62, 0.32), 7.0)
    M["throat_grad"] = build_throat_material()''')
# insert the material builder before build_pod
rep('''# ---------------------------------------------------------------------------------------------
# pod: dark underbody plate, cream trims, two flared bells

def build_pod(M):''',
'''# ---------------------------------------------------------------------------------------------
# pod: dark underbody plate, cream trims, two flared bells

def build_throat_material():
    m = bpy.data.materials.new("x05_throat_grad")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (600, 0)
    em = nt.nodes.new("ShaderNodeEmission"); em.location = (400, 0)
    tc = nt.nodes.new("ShaderNodeTexCoord"); tc.location = (-600, 0)
    gen = tc.outputs["Generated"]
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); sep.location = (-420, 0)
    nt.links.new(gen, sep.inputs[0])
    dx = nt.nodes.new("ShaderNodeMath"); dx.operation = 'SUBTRACT'; dx.location = (-240, 80)
    dx.inputs[1].default_value = 0.5
    nt.links.new(sep.outputs["X"], dx.inputs[0])
    dy = nt.nodes.new("ShaderNodeMath"); dy.operation = 'SUBTRACT'; dy.location = (-240, -80)
    dy.inputs[1].default_value = 0.5
    nt.links.new(sep.outputs["Y"], dy.inputs[0])
    e1 = nt.nodes.new("ShaderNodeMath"); e1.operation = 'MULTIPLY'; e1.location = (-60, 80)
    nt.links.new(dx.outputs[0], e1.inputs[0]); nt.links.new(dx.outputs[0], e1.inputs[1])
    e2 = nt.nodes.new("ShaderNodeMath"); e2.operation = 'MULTIPLY'; e2.location = (-60, -80)
    nt.links.new(dy.outputs[0], e2.inputs[0]); nt.links.new(dy.outputs[0], e2.inputs[1])
    add = nt.nodes.new("ShaderNodeMath"); add.operation = 'ADD'; add.location = (100, 0)
    nt.links.new(e1.outputs[0], add.inputs[0]); nt.links.new(e2.outputs[0], add.inputs[1])
    rad = nt.nodes.new("ShaderNodeMath"); rad.operation = 'POWER'; rad.location = (100, -160)
    nt.links.new(add.outputs[0], rad.inputs[0]); rad.inputs[1].default_value = 0.5
    rn = nt.nodes.new("ShaderNodeMath"); rn.operation = 'MULTIPLY'; rn.location = (240, -160)
    nt.links.new(rad.outputs[0], rn.inputs[0]); rn.inputs[1].default_value = 2.0
    ramp = nt.nodes.new("ShaderNodeValToRGB"); ramp.location = (300, 0)
    ramp.color_ramp.interpolation = 'EASE'
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (1.0, 0.96, 0.86, 1)
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (1.0, 0.38, 0.08, 1)
    ramp.color_ramp.elements.new(0.55).color = (1.0, 0.78, 0.45, 1)
    nt.links.new(rn.outputs[0], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
    em.inputs["Strength"].default_value = 9.0
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return m


def build_pod(M):''')

open(p, 'w', encoding='utf-8').write(s)
print('done')
