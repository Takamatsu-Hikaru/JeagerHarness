p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()
orig = s

def rep(a, b):
    global s
    if a not in s:
        print('MISS:', a.splitlines()[0][:90])
        return
    s = s.replace(a, b, 1)

# ---- backdrop: vertical pale-top -> dark-bottom gradient ----
start = s.index('def build_backdrop(cam):')
end = s.index('# ---------------------------------------------------------------------------------------------\n# smoke / haze volumes')
new = '''def build_backdrop(cam):
    ob = sr.proj.quad_at("backdrop", cam, F0,
                         [(0, 0), (1280, 0), (1280, 564), (0, 564)], 46.0)
    m = bpy.data.materials.new("x05_backdrop")
    m.use_nodes = True
    m.use_backface_culling = False
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (700, 0)
    em = nt.nodes.new("ShaderNodeEmission"); em.location = (450, 0)
    em.inputs["Strength"].default_value = 0.60
    tc = nt.nodes.new("ShaderNodeTexCoord"); tc.location = (-800, 0)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); sep.location = (-620, 0)
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    # sky gradient: pale warm grey above, deep amber smoke below
    ramp = nt.nodes.new("ShaderNodeValToRGB"); ramp.location = (-400, 0)
    ramp.color_ramp.interpolation = 'EASE'
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.60, 0.58, 0.53, 1)
    ramp.color_ramp.elements[1].position = 0.95
    ramp.color_ramp.elements[1].color = (0.030, 0.019, 0.011, 1)
    mid = ramp.color_ramp.elements.new(0.52)
    mid.color = (0.52, 0.33, 0.19, 1)
    nt.links.new(sep.outputs["Y"], ramp.inputs["Fac"])
    for f_, top in ((F0, (0.60, 0.58, 0.53, 1)), (F1, (0.63, 0.53, 0.42, 1))):
        ramp.color_ramp.elements[0].color = top
        ramp.color_ramp.elements[0].keyframe_insert("color", frame=f_)
    # soft drifting billow texture over the pale upper haze
    noi = nt.nodes.new("ShaderNodeTexNoise"); noi.location = (-400, -300)
    noi.noise_dimensions = '4D'
    noi.inputs["Scale"].default_value = 2.6
    noi.inputs["Detail"].default_value = 4.0
    noi.inputs["Roughness"].default_value = 0.65
    noimap = nt.nodes.new("ShaderNodeMapping"); noimap.location = (-600, -300)
    noimap.inputs["Scale"].default_value = (1.8, 1.0, 1.0)
    nt.links.new(tc.outputs["Generated"], noimap.inputs["Vector"])
    nt.links.new(noimap.outputs["Vector"], noi.inputs["Vector"])
    noi.inputs["W"].default_value = 0.0
    nramp = nt.nodes.new("ShaderNodeValToRGB"); nramp.location = (-200, -300)
    nramp.color_ramp.elements[0].position = 0.38
    nramp.color_ramp.elements[0].color = (0.55, 0.55, 0.55, 1)
    nramp.color_ramp.elements[1].position = 0.70
    nramp.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(noi.outputs["Fac"], nramp.inputs["Fac"])
    mul = nt.nodes.new("ShaderNodeMixRGB"); mul.location = (200, 0)
    mul.blend_type = 'MULTIPLY'
    mul.inputs["Fac"].default_value = 0.55
    nt.links.new(ramp.outputs["Color"], mul.inputs["Color1"])
    nt.links.new(nramp.outputs["Color"], mul.inputs["Color2"])
    nt.links.new(mul.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    ob.data.materials.append(m)
    ob.visible_shadow = False
    return ob


'''
s = s[:start] + new + s[end:]

# ---- sky patch: warms instead of vanishing ----
rep('''    em.inputs["Color"].default_value = (0.50, 0.62, 0.59, 1.0)
    em.inputs["Strength"].default_value = 2.2''',
'''    em.inputs["Color"].default_value = (0.50, 0.62, 0.59, 1.0)
    em.inputs["Color"].keyframe_insert("color", frame=F0)
    em.inputs["Strength"].default_value = 2.2''')
rep('''    em.inputs["Strength"].default_value = 0.0
    em.inputs["Strength"].keyframe_insert("default_value", frame=632)''',
'''    em.inputs["Strength"].default_value = 1.15
    em.inputs["Strength"].keyframe_insert("default_value", frame=632)
    em.inputs["Color"].default_value = (0.62, 0.58, 0.50, 1.0)
    em.inputs["Color"].keyframe_insert("color", frame=632)''')

# ---- fire sheets: warmer, less white core ----
rep('11.7, (1.0, 0.42, 0.15), 3.2, 0.17, 0.36, seed=2.1))',
    '11.7, (1.0, 0.38, 0.11), 3.6, 0.17, 0.36, seed=2.1))')
rep('11.3, (1.0, 0.60, 0.38), 2.6, 0.10, 0.20, seed=4.4))',
    '11.3, (1.0, 0.55, 0.28), 1.9, 0.10, 0.20, seed=4.4))')
rep('10.1, (1.0, 0.42, 0.15), 2.8, 0.15, 0.33, seed=6.7))',
    '10.1, (1.0, 0.38, 0.11), 3.2, 0.15, 0.33, seed=6.7))')
rep('9.8, (1.0, 0.60, 0.38), 2.2, 0.09, 0.18, seed=8.2))',
    '9.8, (1.0, 0.55, 0.28), 1.7, 0.09, 0.18, seed=8.2))')

# ---- lights: less orange on the left, cool fill right ----
rep('world((0.27, 0.46, 7.5)), 4200.0,', 'world((0.27, 0.46, 7.5)), 2600.0,')
rep('world((0.16, 0.22, 8.5)), 4200.0,', 'world((0.16, 0.22, 8.5)), 3000.0,')
rep('''    L = sr.light.area("sky_fill", world((0.95, 0.05, 22.0)),
                      world((0.75, 0.35, 12.0)), size=16.0, power=2200.0,
                      rgb=(0.68, 0.72, 0.72))''',
'''    L = sr.light.area("sky_fill", world((0.98, 0.02, 20.0)),
                      world((0.88, 0.42, 10.0)), size=20.0, power=6000.0,
                      rgb=(0.68, 0.78, 0.82))''')

# ---- smoke: paler right, darker left ----
rep('vol("smoke_pale_right", (0.86, 0.55), 16.0, (8, 6, 4), 0.30, (0.72, 0.70, 0.64),\n        ns=0.95, ms=0.75, seed=11)',
    'vol("smoke_pale_right", (0.86, 0.55), 16.0, (8, 6, 4), 0.34, (0.80, 0.78, 0.72),\n        ns=0.95, ms=0.85, seed=11)')
rep('vol("smoke_pale_right2", (0.88, 0.44), 21.0, (7, 4, 2.5), 0.20, (0.66, 0.65, 0.60),\n        ns=1.05, ms=0.70, seed=12)',
    'vol("smoke_pale_right2", (0.88, 0.44), 21.0, (7, 4, 2.5), 0.22, (0.76, 0.75, 0.70),\n        ns=1.05, ms=0.85, seed=12)')
rep('vol("smoke_right_low", (0.90, 0.70), 11.5, (6, 4, 4), 0.26, (0.45, 0.38, 0.32),\n        ns=1.2, ms=0.45, seed=13)',
    'vol("smoke_right_low", (0.90, 0.70), 11.5, (6, 4, 4), 0.28, (0.55, 0.50, 0.45),\n        ns=1.2, ms=0.55, seed=13)')
rep('vol("smoke_left_mid", (0.14, 0.52), 12.0, (6, 4, 4.5), 0.18, (0.72, 0.50, 0.36),',
    'vol("smoke_left_mid", (0.14, 0.52), 12.0, (6, 4, 4.5), 0.18, (0.55, 0.40, 0.30),')
rep('vol("smoke_bottom_left", (0.16, 0.95), 5.2, (7, 5, 4), 0.22, (0.36, 0.24, 0.16),',
    'vol("smoke_bottom_left", (0.16, 0.95), 5.2, (7, 5, 4), 0.28, (0.26, 0.18, 0.12),')

# ---- wall albedo slightly darker ----
rep('M["wall"] = sr.mat.paint("x05_wall", (0.36, 0.27, 0.19), rough=0.55, wear=0.35)',
    'M["wall"] = sr.mat.paint("x05_wall", (0.30, 0.225, 0.16), rough=0.55, wear=0.35)')

open(p, 'w', encoding='utf-8').write(s)
print('patched9, changed:', s != orig)
