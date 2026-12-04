"""Ignition light, photographic response, and participating smoke for frames 587–659."""
import bpy
import sr

FIRST = 587
LAST = 659
EXPOSURE = 0.0
GLOW = .42
GRAIN = .0026
# Angles in Blender world coordinates. The broad daylight grazes the left shoulder.
SUN_ROT = (144, -24, -34)
# Approximate incident illumination at the bells versus time, read from the pod return.
LIGHT_LEVELS = [(587, .17), (599, .22), (607, .25), (610, .41),
                (614, .54), (625, .58), (633, .76), (639, 1.0), (659, .94)]


def position(cam, x, y, depth):
    return sr.proj.unproject(cam, FIRST, (1280*x, 564*y), depth)


def animate_socket(socket, keys):
    for frame, value in keys:
        socket.default_value = value
        socket.keyframe_insert("default_value", frame=frame)


def lighting(scene, cam):
    nt = sr.look.day(scene, SUN_ROT, key=.65, haze=.65, sky_strength=.09,
                     fog=0, grade_strength=.12, glow=GLOW, vignette=.13,
                     grain=GRAIN, exposure=EXPOSURE)
    scene.view_settings.look = 'AgX - Base Contrast'
    scene.render.dither_intensity = .31
    # Restrict froxel depths to the set, including the foreground veil.
    scene.eevee.use_volume_custom_range = True
    scene.eevee.volumetric_start = .9
    scene.eevee.volumetric_end = 40
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = 10.3
    cam.data.dof.aperture_fstop = .25
    p = lambda x,y,d: position(cam,x,y,d)
    sr.light.area("Open hangar daylight", p(-.24,-.38,7.8), p(.18,.10,12),
                  6, 2050, (.88,.98,.85))
    for name, x, y, depth, power in (("Far spill",.506,.27,9.2,2400),
                                      ("Near spill",.396,.43,8.6,1950),
                                      ("Reflected fire on deck",.47,.98,5.8,2680)):
        light = sr.light.point(name, p(x,y,depth), 0, (1,.29,.068), radius=1.05)
        light.data.volume_factor = .27
        for frame, factor in LIGHT_LEVELS:
            light.data.energy = power * factor
            light.data.keyframe_insert('energy', frame=frame)
    # Soft beam glint and the gentle scattering from the launch bay opening.
    sr.light.area("Sky on bank",p(1.15,-.15,12),p(.83,.56,15),7,2100,(.83,.94,.92))
    # Diffusion filter scatters the late exhaust before the lens produces its normal fog glow.
    glare = nt.nodes.get("glow")
    glare.inputs["Size"].default_value = .84
    glare.inputs["Threshold"].default_value = .81
    cb = nt.nodes['grade_neutral']
    cb.inputs['Color Gain'].default_value = (1.011,1.012,.995,1)
    cb.inputs['Color Gamma'].default_value = (1.008,1.012,1.001,1)
    nt.nodes['saturation'].inputs['Saturation'].default_value = 1.018
    peripheral_diffusion(nt)
    hot_air(nt)
    diffusion(nt)
    lens_reflections(nt)
    projection_gate(nt)
    return nt


def backdrop(cam):
    """Distant suspended dust under skylight. Rolling banks periodically obscure the sky."""
    # Sky and dust behind the pod occupy a deep, world-fixed bank. Its front
    # edge lies behind the hardware; the foreground aerosol catches the spill.
    dust = sr.geo.box("Suspended launch bay dust", (43,25,13), position(cam,.5,.5,26))
    dust.rotation_euler = cam.matrix_world.to_euler()
    mat = bpy.data.materials.new("Distant lit aerosol")
    dust.data.materials.append(mat)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    def node(kind, label):
        n = nt.nodes.new(kind)
        n.label = label
        return n
    def feed(value,socket):
        if isinstance(value,bpy.types.NodeSocket):
            nt.links.new(value,socket)
        else:
            socket.default_value = value
    def op(kind,a,b):
        n = node('ShaderNodeMath',kind)
        n.operation = kind
        feed(a,n.inputs[0])
        feed(b,n.inputs[1])
        return n.outputs[0]
    def mix(f,a,b):
        n = node('ShaderNodeMixRGB','Scattered light')
        for v,s in zip((f,a,b),n.inputs):
            feed(v,s)
        return n.outputs[0]
    def varying(label, early, late):
        n = node('ShaderNodeRGB',label)
        keys = [(FIRST,(*early,1)),(607,tuple(.56*a+.44*b for a,b in zip(early,late))+(1,)),
                (626,(*late,1)),(LAST,(*late,1))]
        animate_socket(n.outputs[0],keys)
        return n.outputs[0]
    def ramp(f,a,b):
        n = node('ShaderNodeMapRange','Soft bank edge')
        n.interpolation_type = 'SMOOTHERSTEP'
        n.inputs['From Min'].default_value = a
        n.inputs['From Max'].default_value = b
        feed(f,n.inputs['Value'])
        return n.outputs[0]
    uv = node('ShaderNodeTexCoord','Cloud field in three dimensions').outputs['Generated']
    sep = node('ShaderNodeSeparateXYZ','Sky elevation')
    feed(uv,sep.inputs[0])
    x = sep.outputs['X']
    y = op('SUBTRACT',1,sep.outputs['Y'])
    y = op('ADD',op('MULTIPLY',y,1.69),-.35)
    x = op('ADD',op('MULTIPLY',x,1.28),-.14)
    mapping = node('ShaderNodeMapping','Expanding hot gas')
    feed(uv,mapping.inputs[0])
    mapping.inputs['Scale'].default_value = (2.35,1,1)
    animate_socket(mapping.inputs['Location'],[(587,(0,0,0)),(607,(-.18,-.20,0)),(628,(-.38,-.33,0)),(659,(-.67,-.49,0))])
    turbulence = node('ShaderNodeTexNoise','Rolling edges and smaller curls')
    feed(mapping.outputs[0],turbulence.inputs['Vector'])
    turbulence.inputs['Scale'].default_value = 2.8
    turbulence.inputs['Detail'].default_value = 4.6
    turbulence.inputs['Roughness'].default_value = .57
    turbulence.inputs['Distortion'].default_value = .47
    turbulence.noise_dimensions = '4D'
    animate_socket(turbulence.inputs['W'],[(587,2.2),(659,3.1)])
    noise = turbulence.outputs['Fac']
    sky = varying('Sky above clamp',(.048,.175,.153),(.103,.177,.147))
    left = varying('Soot in shadow',(.123,.091,.056),(.244,.064,.015))
    warm = varying('Dust near exhaust',(.49,.164,.032),(.96,.359,.121))
    steam = varying('White steam',(.74,.63,.44),(.75,.36,.164))
    shadow = varying('Shadow in steam',(.205,.226,.173),(.205,.072,.020))
    cloud = mix(ramp(noise,.32,.68),shadow,steam)
    cloud = mix(ramp(x,.43,.97),warm,cloud)
    # Lift the cloud tops from the left and right exhaust wells into the cool opening.
    field = op('ADD',y,op('MULTIPLY',op('SUBTRACT',noise,.49),.92))
    bank = mix(ramp(field,.10,.50),sky,cloud)
    bank = mix(ramp(x,.49,.74),warm,bank)
    left = mix(op('MULTIPLY',ramp(noise,.30,.70),.17),left,warm)
    result = mix(ramp(x,.20,.54),left,bank)
    volume = node('ShaderNodeVolumePrincipled','Suspended dust, per metre')
    volume.inputs['Density Attribute'].default_value = ''
    volume.inputs['Density'].default_value = .009
    volume.inputs['Color'].default_value = (.69,.62,.45,1)
    volume.inputs['Emission Strength'].default_value = .090
    feed(result,volume.inputs['Emission Color'])
    out = node('ShaderNodeOutputMaterial','Volume')
    feed(volume.outputs[0],out.inputs['Volume'])


def volumes(cam):
    p = lambda x,y,d: position(cam,x,y,d)
    distant_deck(cam)
    # Actual foreground extinction in front of the pod and clamp, illuminated by the jets.
    veil = sr.geo.box("Hot haze between camera and machinery", (17,12,4), p(.49,.52,5))
    veil.rotation_euler = cam.matrix_world.to_euler()
    haze = bpy.data.materials.new("Hot suspended dust")
    g = sr.fx._Graph(haze)
    nt = g.tree
    v = g.node('ShaderNodeVolumePrincipled')
    v.inputs['Color'].default_value = (.81,.54,.32,1)
    v.inputs['Density Attribute'].default_value = ''
    v.inputs['Color Attribute'].default_value = ''
    v.inputs['Anisotropy'].default_value = .23
    coords = g.node('ShaderNodeTexCoord').outputs['Object']
    eddies = g.noise(g.drift(coords,(-.035,.014,.025)),.61,1.8,.008,1.25)['Fac']
    density = g.node('ShaderNodeValue','Foreground aerosol per metre').outputs[0]
    animate_socket(density,[(587,.023),(607,.027),(618,.035),(639,.043),(659,.037)])
    g.put(g.op('MULTIPLY',density,g.op('ADD',.24,g.op('MULTIPLY',1.52,eddies))),v.inputs['Density'])
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(v.outputs[0],out.inputs['Volume'])
    veil.data.materials.append(haze)
    jet_lit_mist(cam)
    drifting_steam(cam)
    # Advecting steam masses pass behind the undercarriage and in front of the clamp.
    for name, start, end, extent, density, tint, drift, phase in (
        ('Cool steam at right',(.90,.73,12.0),(1.23,1.34,14),(9,6,5.5),.27,(.85,.75,.54),(1.5,-.25,.65),18),
        ('Steam lifting across wall',(-.02,.88,9.4),(-.35,.57,10),(6.2,3.4,4.6),.13,(.36,.32,.23),(-.9,-.23,.9),16),
        ('Blowback under near nozzle',(.59,1.14,8.9),(.81,1.01,9.6),(4.4,3.2,2.4),.38,(.80,.58,.34),(.54,-.13,.49),4)):
        bank = sr.fx.smoke_volume(name,p(*start),extent,density,tint,1.25,drift,ms=.18,kind='bank',seed=phase)
        for frame, fac in ((587,0.),(604,.12),(624,.72),(659,1.)):
            bank.location = p(*start).lerp(p(*end),fac)
            bank.keyframe_insert('location',frame=frame)


def lens_reflections(nt):
    # The burning cells generate a local amber halo and two faint internal reflections.
    dst = nt.nodes.get("grade_neutral").inputs["Image"]
    src = dst.links[0].from_socket
    for label,x,y,w,h,blur,tint in (
        ("Long reflection above hinge",.125,.838,.053,.006,4,(.047,.026,.14)),
        ("Round exhaust reflection",.306,.381,.036,.038,8,(.46,.21,.134))):
        mask = nt.nodes.new("CompositorNodeEllipseMask")
        mask.label = label
        mask.inputs['Position'].default_value = (x,y)
        mask.inputs['Size'].default_value = (w,h*.44)
        soft = nt.nodes.new('CompositorNodeBlur')
        soft.filter_type = 'FAST_GAUSS'
        soft.inputs['Size'].default_value = (blur*1.3,blur*1.3)
        nt.links.new(mask.outputs[0],soft.inputs[0])
        add = nt.nodes.new('CompositorNodeMixRGB')
        add.blend_type = 'ADD'
        nt.links.new(soft.outputs[0],add.inputs[0])
        nt.links.new(src,add.inputs[1])
        animate_socket(add.inputs[2],[(f,tuple(t*a for t in tint)+(1,)) for f,a in
                                       ((587,0),(607,0),(615,.22),(631,.18),(639,1),(659,.91))])
        src = add.outputs[0]
    nt.links.new(src,dst)


def drifting_steam(cam):
    """Thin turbulent skirts of the 3D steam bank. They clear the clamp from top to bottom."""
    for name,box,depth,drift in (
        ("Steam crossing clamp",(.345,-.065,1.17,1.1),11.1,(-.014,-.019,0)),
        ("Shadowed foreground eddies",(-.09,.18,.32,1.22),10.5,(.009,-.027,0))):
        x0,y0,x1,y1 = box
        corners = [(1280*x,564*y) for x,y in ((x0,y0),(x1,y0),(x1,y1),(x0,y1))]
        ob = sr.proj.quad_at(name,cam,FIRST,corners,depth)
        ob.visible_shadow = False
        mat = bpy.data.materials.new(name)
        mat.surface_render_method = 'BLENDED'
        ob.data.materials.append(mat)
        g = sr.fx._Graph(mat)
        uv = g.node('ShaderNodeTexCoord').outputs['UV']
        x,y,_ = g.components(uv)
        p = g.drift(g.vec('MULTIPLY',uv,(2.2,1.1,1)),drift)
        big = g.noise(p,2.45,4.0,.008,4.19,.43)['Fac']
        fine = g.noise(p,8.8,2.8,.015,2.78,.26)['Fac']
        turbulence = g.op('ADD',g.op('MULTIPLY',g.op('SUBTRACT',big,.5),1.0),
                          g.op('MULTIPLY',g.op('SUBTRACT',fine,.5),.18))
        height = g.node('ShaderNodeValue','Falling steam top').outputs[0]
        right = x0 > 0
        animate_socket(height,[(587,.15),(599,.17),(613,.20),(626,.37),(641,.70),(659,.83)]
                       if right else [(587,-.13),(605,-.11),(624,-.17),(659,-.19)])
        field = g.op('ADD',g.op('SUBTRACT',y,height),turbulence)
        fade = g.ramp(field,[(0,0),(.18,.42),(.37,.93),(.51,.98)],'Cloud density')
        a = g.ramp(x,[(.03,0),(.28,1)] if right else [(.71,1),(.98,0)],'Lateral falloff')
        visibility = g.node('ShaderNodeValue','Eddies dissipate').outputs[0]
        animate_socket(visibility,[(587,1.),(603,.94),(617,.96 if right else .77),(638,.57 if right else .74),(659,.35 if right else .70)])
        a = g.op('MULTIPLY',visibility,g.op('MULTIPLY',a,fade))
        shading = g.op('ADD',g.op('MULTIPLY',big,.79),g.op('MULTIPLY',fine,.21))
        illumination = g.node('ShaderNodeMixRGB','Ignition light on steam')
        early = [(.29,(.27,.272,.215)),(.48,(.63,.55,.42)),(.72,(.94,.84,.68))] if right else [(.29,(.065,.051,.036)),(.48,(.17,.154,.114)),(.72,(.315,.284,.215))]
        late = [(.29,(.285,.12,.045)),(.48,(.55,.275,.12)),(.72,(.94,.49,.23))] if right else [(.29,(.11,.05,.016)),(.48,(.25,.101,.033)),(.72,(.38,.164,.07))]
        g.put(g.ramp(shading,early,'Skylit folds'),illumination.inputs[1])
        g.put(g.ramp(shading,late,'Firelit folds'),illumination.inputs[2])
        animate_socket(illumination.inputs[0],[(587,.0),(604,.32),(616,.81),(637,1.)])
        mix = g.node('ShaderNodeMixShader')
        g.put(a,mix.inputs[0])
        g.put(g.node('ShaderNodeBsdfTransparent').outputs[0],mix.inputs[1])
        g.put(g.emission(illumination.outputs[0],1),mix.inputs[2])
        g.put(mix.outputs[0],g.node('ShaderNodeOutputMaterial').inputs['Surface'])

def hot_air(nt):
    # Air density fluctuations bend the wall edge and the cradle where the jets pass.
    exposure = nt.nodes['exposure']
    src = exposure.inputs['Image'].links[0].from_socket
    tex = bpy.data.textures.new("Small rising density waves",type='CLOUDS')
    tex.noise_scale = .085
    tex.noise_depth = 1
    n = nt.nodes.new('CompositorNodeTexture')
    n.texture = tex
    n.inputs['Scale'].default_value = (2.0,1.7,1)
    animate_socket(n.inputs['Offset'],[(587,(.6,.2,.1)),(659,(1.0,2.5,.9))])
    mask = nt.nodes.new('CompositorNodeEllipseMask')
    mask.inputs['Position'].default_value = (.451,.40)
    mask.inputs['Size'].default_value = (.295,.47)
    soft = nt.nodes.new('CompositorNodeBlur')
    soft.inputs['Size'].default_value = (35,22)
    nt.links.new(mask.outputs[0],soft.inputs[0])
    strength = nt.nodes.new('CompositorNodeMath')
    strength.operation = 'MULTIPLY'
    nt.links.new(soft.outputs[0],strength.inputs[0])
    animate_socket(strength.inputs[1],[(587,1.8),(607,2.2),(615,3.2),(638,4.0),(659,3.6)])
    d = nt.nodes.new('CompositorNodeDisplace')
    nt.links.new(src,d.inputs[0])
    nt.links.new(n.outputs['Value'],d.inputs['Vector'])
    nt.links.new(strength.outputs[0],d.inputs['X Scale'])
    d.inputs['Y Scale'].default_value = 0
    nt.links.new(d.outputs[0],exposure.inputs['Image'])


def diffusion(nt):
    # Long-range flare in the lens responds to the brightness and position of the actual flame.
    dst = nt.nodes['grade_neutral'].inputs['Image']
    src = dst.links[0].from_socket
    gl = nt.nodes.new('CompositorNodeGlare')
    gl.label = 'Broad flame halation'
    gl.glare_type = 'FOG_GLOW'
    gl.quality = 'HIGH'
    gl.inputs['Size'].default_value = .98
    gl.inputs['Threshold'].default_value = .95
    gl.inputs['Saturation'].default_value = 1
    gl.inputs['Tint'].default_value = (1,.24,.07,1)
    animate_socket(gl.inputs['Strength'],[(587,.16),(607,.26),(615,.37),(636,.38),(659,.36)])
    animate_socket(gl.inputs['Tint'],[(587,(1,.28,.043,1)),(607,(1,.25,.068,1)),
                                      (613,(1,.14,.17,1)),(632,(1,.18,.16,1)),(641,(1,.25,.08,1))])
    nt.links.new(src,gl.inputs[0])
    nt.links.new(gl.outputs['Image'],dst)

def peripheral_diffusion(nt):
    # The distant clamp is viewed through the denser side of the exhaust wash.
    dst = nt.nodes["exposure"].inputs["Image"]
    src = dst.links[0].from_socket
    coord = nt.nodes.new("CompositorNodeImageCoordinates")
    nt.links.new(src,coord.inputs["Image"])
    xy = nt.nodes.new("CompositorNodeSeparateXYZ")
    nt.links.new(coord.outputs["Normalized"],xy.inputs[0])
    edge = nt.nodes.new("CompositorNodeMapRange")
    edge.use_clamp = True
    edge.inputs[1].default_value = .65
    edge.inputs[2].default_value = .90
    nt.links.new(xy.outputs['X'],edge.inputs[0])
    blur = nt.nodes.new('CompositorNodeBlur')
    blur.filter_type = 'GAUSS'
    blur.inputs['Size'].default_value = (7,7)
    nt.links.new(src,blur.inputs[0])
    mix = nt.nodes.new('CompositorNodeMixRGB')
    nt.links.new(edge.outputs[0],mix.inputs[0])
    nt.links.new(src,mix.inputs[1])
    nt.links.new(blur.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],dst)


def distant_deck(cam):
    # Only the occluded top edges of the launch-deck service equipment resolve through the mist.
    mat = bpy.data.materials.new("Dust-obscured deck equipment")
    g = sr.fx._Graph(mat)
    mat.surface_render_method = 'DITHERED'
    mix = g.node('ShaderNodeMixShader')
    g.put(g.node('ShaderNodeBsdfTransparent').outputs[0],mix.inputs[1])
    paint = g.node('ShaderNodeBsdfPrincipled')
    paint.inputs['Base Color'].default_value = (.21,.081,.023,1)
    paint.inputs['Roughness'].default_value = .78
    g.put(paint.outputs[0],mix.inputs[2])
    g.put(mix.outputs[0],g.node('ShaderNodeOutputMaterial').inputs['Surface'])
    animate_socket(mix.inputs[0],[(587,.13),(615,.10),(632,.19),(641,.36),(659,.41)])
    for name,a,b,c,d in (
        ('Rear service combing',(695,525),(868,551),(907,590),(682,590)),
        ('Rear locking lug',(823,488),(838,495),(839,526),(815,523)),
        ('Far deck flange',(909,543),(1007,499),(1040,515),(968,558)),
        ('Deck support',(982,522),(996,516),(992,586),(979,586))):
        ob = sr.proj.quad_at(name,cam,FIRST,[a,b,c,d],28,mat)
        ob.visible_shadow = False

def projection_gate(nt):
    # The source has a 12-pixel pillar on both sides within its 1280-pixel raster.
    dst = nt.nodes['out'].inputs['Image']
    src = dst.links[0].from_socket
    coord = nt.nodes.new('CompositorNodeImageCoordinates')
    nt.links.new(src,coord.inputs['Image'])
    xy = nt.nodes.new('CompositorNodeSeparateXYZ')
    nt.links.new(coord.outputs['Normalized'],xy.inputs[0])
    near_edge = nt.nodes.new('CompositorNodeMath')
    near_edge.operation = 'PINGPONG'
    near_edge.inputs[1].default_value = .5
    nt.links.new(xy.outputs['X'],near_edge.inputs[0])
    gate = nt.nodes.new('CompositorNodeMath')
    gate.operation = 'GREATER_THAN'
    nt.links.new(near_edge.outputs[0],gate.inputs[0])
    gate.inputs[1].default_value = 12/1280
    mul = nt.nodes.new('CompositorNodeMixRGB')
    mul.blend_type = 'MULTIPLY'
    mul.inputs[0].default_value = 1
    nt.links.new(src,mul.inputs[1])
    nt.links.new(gate.outputs[0],mul.inputs[2])
    nt.links.new(mul.outputs[0],dst)

def jet_lit_mist(cam):
    # Dense entrained air initially hangs between the bells. It is swept away once
    # the two streams reach pressure. The outer scatter persists over the bank.
    ob = sr.geo.box("Entrained dust below the bell pair",(5.8,5.6,2.6),
                    position(cam,.485,.765,7.5))
    ob.rotation_euler = cam.matrix_world.to_euler()
    mat = bpy.data.materials.new("Dust heated by the two pilots")
    ob.data.materials.append(mat)
    g = sr.fx._Graph(mat)
    p = g.node('ShaderNodeTexCoord').outputs['Generated']
    centre = g.vec('SUBTRACT',g.vec('MULTIPLY',p,(2,2,2)),(1,1,1))
    field = g.ramp(g.vec('LENGTH',centre),[(0,1),(.28,.81),(.65,.26),(.97,0)],'Jet well')
    plume = g.noise(g.drift(centre,(-.012,-.019,.002)),2.9,3,.011,4.7,.35)['Fac']
    field = g.op('MULTIPLY',field,g.op('ADD',.45,g.op('MULTIPLY',plume,1.1)))
    v = g.node('ShaderNodeVolumePrincipled')
    v.inputs['Density Attribute'].default_value = ''
    v.inputs['Color Attribute'].default_value = ''
    v.inputs['Color'].default_value = (.72,.37,.13,1)
    g.put(g.op('MULTIPLY',.15,field),v.inputs['Density'])
    v.inputs['Emission Color'].default_value = (1,.217,.019,1)
    power = g.node('ShaderNodeValue','Entrained dust clears').outputs[0]
    animate_socket(power,[(587,.45),(593,.63),(602,.53),(609,.58),(615,.29),(631,.20),(641,.15),(659,.15)])
    g.put(g.op('MULTIPLY',power,field),v.inputs['Emission Strength'])
    g.put(v.outputs['Volume'],g.node('ShaderNodeOutputMaterial').inputs['Volume'])
