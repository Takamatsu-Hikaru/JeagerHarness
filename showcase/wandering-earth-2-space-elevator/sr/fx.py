"""Frame-driven EEVEE effects. Scene distances are metres, colours are linear RGB."""
import math
import random

import bpy
from mathutils import Vector

from . import geo, light, mat
from .util import add_frame_driver, die, link, vec3


class _Graph:
    """Small shader builder shared by the strip, volume and world recipes."""

    def __init__(self, owner):
        owner.use_nodes = True
        self.tree = owner.node_tree
        self.tree.nodes.clear()

    def node(self, kind, label=None):
        node = self.tree.nodes.new(kind)
        if label:
            node.label = label
        return node

    def put(self, value, socket):
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, socket)
        else:
            socket.default_value = value

    def op(self, operation, a, b=None):
        return mat._math(self.tree, operation, a, b)

    def vec(self, operation, a, b=None):
        return mat._vmath(self.tree, operation, a, b)

    def ramp(self, source, stops, label):
        node = self.node("ShaderNodeValToRGB", label)
        self.put(source, node.inputs[0])
        ramp = node.color_ramp
        ramp.interpolation = 'EASE'
        ramp.elements.remove(ramp.elements[1])
        for i, (pos, value) in enumerate(stops):
            stop = ramp.elements.new(pos) if i else ramp.elements[0]
            stop.position = pos
            rgb = (value,) * 3 if isinstance(value, (float, int)) else value
            stop.color = (*rgb, 1)
        return node.outputs[0]

    def noise(self, point, scale, detail, speed, phase, distortion=.12):
        node = self.node("ShaderNodeTexNoise")
        node.noise_dimensions = '4D'
        self.put(point, node.inputs["Vector"])
        node.inputs["Scale"].default_value = scale
        node.inputs["Detail"].default_value = detail
        node.inputs["Roughness"].default_value = .63
        node.inputs["Distortion"].default_value = distortion
        add_frame_driver(node.inputs["W"], None, f"{phase:.8f}+frame*{speed:.8f}")
        return node.outputs

    def drift(self, point, rates):
        offset = self.node("ShaderNodeCombineXYZ", "Advection per frame")
        for axis, rate in enumerate(rates):
            if rate:
                add_frame_driver(offset.inputs[axis], None, f"frame*{rate:.10f}")
        return self.vec("ADD", point, offset.outputs[0])

    def components(self, point):
        split = self.node("ShaderNodeSeparateXYZ")
        self.put(point, split.inputs[0])
        return split.outputs

    def emission(self, rgb, intensity):
        shader = self.node("ShaderNodeEmission")
        self.put(rgb, shader.inputs["Color"])
        self.put(intensity, shader.inputs["Strength"])
        return shader.outputs[0]


def _material(obj, kind):
    material = bpy.data.materials.new(f"{obj.name}_{kind}")
    material["sr_kind"] = kind
    obj.data.materials.append(material)
    return _Graph(material)


def _root(name, loc):
    obj = link(bpy.data.objects.new(name, None))
    obj.location = vec3(loc)
    obj.empty_display_type = 'PLAIN_AXES'
    return obj


def _sheet(name, loc, direction, length, width):
    # Tracking twists around +Z, preserving both nozzle position and engine axis.
    mesh = bpy.data.meshes.new(name + "_strip")
    mesh.from_pydata([(-width,0,0), (width,0,0), (width,0,length), (-width,0,length)],
                     [], [(0,1,2,3)])
    uv_layer = mesh.uv_layers.new()
    for loop, uv in zip(uv_layer.data, [(0,0), (1,0), (1,1), (0,1)]):
        loop.uv = uv
    strip = link(bpy.data.objects.new(mesh.name, mesh))
    strip.location = vec3(loc)
    strip.rotation_euler = direction.to_track_quat('Z', 'Y').to_euler()
    camera = bpy.context.scene.camera
    if camera:
        facing = strip.constraints.new('LOCKED_TRACK')
        facing.track_axis = 'TRACK_NEGATIVE_Y'
        facing.lock_axis = 'LOCK_Z'
        facing.target = camera
    else:
        # Build-before-camera callers still see a profile from either side.
        second = link(strip.copy())
        second.parent = strip
        second.location = (0,0,0)
        second.rotation_euler = (0,0,math.pi/2)
    return strip


def _flame(g, x, y, uv, rgb, strength, seed):
    flow = g.drift(g.vec('MULTIPLY', uv, (4.7,1.7,1)), (0,-.12,0))
    noise = g.noise(flow, 2, 4, .025, seed, .35)['Fac']
    radial = g.op('ABSOLUTE', g.op('SUBTRACT', g.op('MULTIPLY', 2, x), 1))
    width = g.op('ADD', .43, g.op('MULTIPLY', y, .34))
    jitter = g.op('MULTIPLY', g.op('SUBTRACT', noise, .5), .32)
    axis = g.op('DIVIDE', g.op('ADD', radial, jitter), width)
    cover = g.ramp(axis, [(0,1), (.30,.89), (.72,.43), (1,0)], "Soft sheath")
    reach = g.op('SUBTRACT', y, g.op('MULTIPLY', g.op('SUBTRACT', noise,.5), .49))
    fade = g.ramp(reach, [(0,1), (.47,.86), (.83,.12), (1,0)], "Fluttering tip")
    density = g.op('MULTIPLY', cover, fade)
    hot = g.op('MULTIPLY', density, g.ramp(noise, [(.31,.13),(.72,1)], "Core streaks"))
    hue = g.ramp(hot, [(0,(rgb[0],rgb[1]*.26,rgb[2]*.68)),
                        (.35,(rgb[0],rgb[1]*.55,rgb[2]*.90)),
                        (.77,(1,.65,.57)), (1,(1,.96,.88))], "Sheath to core")
    return g.emission(hue, g.op('MULTIPLY', strength, hot)), density


def _trail(g, x, y, uv, rgb, strength, seed):
    flow = g.drift(g.vec('MULTIPLY', uv, (3.3,7,1)), (0,-.105,0))
    streak = g.noise(flow, 1.6, 3, .018, seed)['Fac']
    broad = g.noise(flow, .56, 2, .009, seed + 7)['Fac']
    offset = g.op('MULTIPLY', g.op('SUBTRACT', broad,.5), .19)
    centre = g.op('ADD', g.op('SUBTRACT', g.op('MULTIPLY',2,x),1), offset)
    width = g.op('ADD', .15, g.op('MULTIPLY',.85,g.op('POWER',y,.74)))
    axis = g.op('DIVIDE', g.op('ABSOLUTE',centre), width)
    profile = g.ramp(axis, [(0,1),(.23,.96),(.52,.68),(.80,.18),(1,0)], "Widening wake")
    tip = g.ramp(y, [(0,1),(.64,.83),(1,0)], "Wake dissipation")
    grain = g.ramp(streak, [(.20,.37),(.78,1)], "Turbulent streaks")
    tail = g.op('MULTIPLY', profile, g.op('MULTIPLY',tip,grain))
    jitter = g.op('MULTIPLY',g.op('SUBTRACT',streak,.5),.061)
    cooling = g.op('ADD', y, jitter)
    hot = g.ramp(cooling, [(0,1),(.011,.63),(.031,.095),(.064,0)], "Nozzle ignition")
    hot_axis = g.ramp(axis, [(0,1),(.44,.72),(.78,0)], "Narrow core")
    core = g.op('MULTIPLY', hot, g.op('MULTIPLY',hot_axis,grain))
    add = g.node('ShaderNodeAddShader')
    g.put(g.emission((.44,.59,.56,1), g.op('MULTIPLY',tail,.82)), add.inputs[0])
    g.put(g.emission((*rgb,1), g.op('MULTIPLY',strength,core)), add.inputs[1])
    return add.outputs[0], g.op('MINIMUM',1,g.op('MULTIPLY',1.64,tail))


def plume(name, loc, direction, length, radius, rgb=(1.0,.55,.2), strength=40, seed=0,
          *, kind="flame"):
    """Axial exhaust with a local spill light. The returned object's +Z is the exhaust axis.
    kind='jet' returns sr.fx.jet (3D flame shell) with strength/12, so the same numbers give a
    similar brightness; use jet() directly for its extra controls."""
    if kind == 'jet':
        return jet(name, loc, direction, length, radius, rgb, strength / 12.0, seed)
    axis = vec3(direction, 'direction')
    if min(length, radius) <= 0 or axis.length < 1e-9 or kind not in ('flame','trail'):
        die("plume requires positive length/radius, a direction and kind='flame', 'trail' or 'jet'")
    strip = _sheet(name, loc, axis, length, radius * (2.15 if kind == 'flame' else 5))
    g = _material(strip, kind)
    uv = g.node('ShaderNodeTexCoord').outputs['UV']
    x, y, _ = g.components(uv)
    shader = _flame if kind == 'flame' else _trail
    fire, coverage = shader(g, x, y, uv, rgb, strength, seed)
    mix = g.node('ShaderNodeMixShader')
    g.put(coverage, mix.inputs[0])
    g.put(g.node('ShaderNodeBsdfTransparent').outputs[0], mix.inputs[1])
    g.put(fire, mix.inputs[2])
    g.put(mix.outputs[0], g.node('ShaderNodeOutputMaterial').inputs['Surface'])
    strip.data.materials[0].surface_render_method = 'BLENDED'
    if kind == 'flame':
        # The bore remains luminous when the camera looks along the sheet's axis.
        cap = geo.cyl(name+"_throat",radius*.84,radius*.028,(0,0,0),(0,0,0),verts=40)
        cap.parent = strip
        throat = _material(cap,"throat")
        p = throat.node('ShaderNodeTexCoord').outputs['Generated']
        xy = throat.vec('MULTIPLY',throat.vec('SUBTRACT',p,(.5,.5,0)),(2,2,0))
        r = throat.vec('LENGTH',xy)
        co = throat.ramp(r,[(0,(1,.90,.77)),(.63,(1,.73,.59)),(1,rgb)],"Hot throat")
        throat.put(throat.emission(co,strength*.63),throat.node('ShaderNodeOutputMaterial').inputs['Surface'])
    spill = light.point(name+"_glow", (0,0,radius*.65), 1, rgb, radius)
    spill.parent = strip
    if kind == 'trail':
        spill.data.use_shadow = False  # Small nozzle spill; the moving wake adds no shadow maps.
    watts = strength * radius**2 * (50 if kind == 'flame' else 16)
    add_frame_driver(spill.data, "energy", f"{watts:.8f}*(1+.085*sin(frame*1.31+{seed:.6f}))")
    return strip


def _billow(name, loc, size, density, rgb, noise_scale, drift, ms, kind, seed):
    size = vec3(size, "size")
    if min(size) <= 0 or density < 0 or noise_scale <= 0:
        die("volume requires positive extents/noise_scale and nonnegative density")
    obj = geo.box(name, size, loc)
    g = _material(obj, kind)
    tex = g.node('ShaderNodeTexCoord').outputs['Generated']
    p = g.vec('SUBTRACT', g.vec('MULTIPLY', tex, (2,2,2)), (1,1,1))
    fps = bpy.context.scene.render.fps / bpy.context.scene.render.fps_base
    adv = g.drift(p, tuple(-2*v/(s*fps) for v,s in zip(vec3(drift),size)))
    big = g.noise(adv, 1.65*noise_scale, 3, .008, seed)
    fine = g.noise(adv, 6*noise_scale, 3, .013, seed+2)['Fac']
    warp = g.vec('MULTIPLY', g.vec('SUBTRACT',big['Color'],(.5,.5,.5)), (1.25,1.25,1.25))
    envelope = g.ramp(g.vec('LENGTH',p), [(.76,1),(.99,0)], "Domain boundary")
    shaped = g.vec('ADD',p,warp)
    if kind == 'bank':
        # Crosswind offsets a rising cap relative to its foot.
        height = g.components(p)['Z']
        skew = g.node('ShaderNodeCombineXYZ', 'Crosswind on rising cap')
        g.put(g.op('MULTIPLY', height, -.31 if drift[0] >= 0 else .31), skew.inputs['X'])
        shaped = g.vec('ADD', shaped, skew.outputs[0])
    if kind == 'steam':
        # Narrow at the -X inlet; the object can be rotated to aim the jet.
        x = g.components(tex)['X']
        width = g.op('ADD', .25, g.op('MULTIPLY',1.05,x))
        yz = g.vec('MULTIPLY',shaped,(0,1,1))
        radius = g.op('DIVIDE',g.vec('LENGTH',yz),width)
    else:
        radius = g.vec('LENGTH',shaped)
    field = g.op('ADD', g.op('SUBTRACT', .81,radius), g.op('MULTIPLY',g.op('SUBTRACT',fine,.5),.75))
    body = g.ramp(field, [(0,0),(.055,.72),(.23,1)], "Rolling surface")
    if kind == 'clouds':
        detail = g.ramp(big['Fac'], [(.30,.25),(.61,1)], "Interior cloud breakup")
        body = g.op('MULTIPLY', body, detail)
        z = g.components(tex)['Z']
        base = g.ramp(z, [(.17,0),(.32,1)], "Flatter cloud base")
        body = g.op('MULTIPLY', body, base)
    d = g.op('MULTIPLY', density*(.58 if kind == 'steam' else 1), g.op('MULTIPLY',body,envelope))
    volume = g.node('ShaderNodeVolumePrincipled')
    g.put(d,volume.inputs['Density'])
    volume.inputs['Density Attribute'].default_value = ''
    volume.inputs['Color Attribute'].default_value = ''
    volume.inputs['Color'].default_value = (*rgb,1)
    volume.inputs['Anisotropy'].default_value = .10 if kind == 'steam' else .18
    if ms is None:
        scene = bpy.context.scene
        sun = sum(o.data.energy for o in scene.objects if o.type == 'LIGHT' and o.data.type == 'SUN')
        ms = .06 * sun + (.15 if scene.world and scene.world.get('sr_sky') else 0)
    if ms > 0:
        # A height/porosity term approximates the sky contribution in dense cores.
        # All direct and cast shadows still come from the scene lights.
        z = g.components(tex)['Z']
        top = g.ramp(z, [(.12,.24),(.58,.90),(.82,1.0)], "Sky fill from above")
        folds = g.ramp(big['Fac'], [(.32,.54),(.67,1)], "Occluded folds")
        fill = g.op('MULTIPLY', top, folds)
        volume.inputs['Emission Color'].default_value = (*rgb,1)
        if kind == 'bank':
            # Diffuse light penetrates sunward curls. Evaluate exposure on
            # the warped cap so the shadow rolls with the density pattern.
            sun = next((ob for ob in bpy.context.scene.objects if ob.type == 'LIGHT' and ob.data.type == 'SUN'), None)
            axis = sun.matrix_world.to_quaternion() @ Vector((0,0,1)) if sun else Vector((-.7,-.4,.5))
            direction = g.vec('DOT_PRODUCT', shaped, tuple(axis))
            exposure = g.op('ADD', .47, g.op('MULTIPLY',direction,.79))
            scatter = g.ramp(exposure,[(.12,.34),(.46,.52),(.86,1.0)],'Sunward multiple scattering')
            bright = g.op('MAXIMUM', 0, g.op('SUBTRACT',exposure,.56))
            scatter = g.op('ADD',scatter,g.op('MULTIPLY',bright,3.6))
            fill = g.op('MULTIPLY', fill, scatter)
            cool = tuple(c*t for c,t in zip(rgb,(.66,.85,1.04)))
            tint = g.ramp(exposure,[(.27,cool),(.86,rgb)],'Open sky to sunlit steam')
            g.put(tint, volume.inputs['Emission Color'])
        g.put(g.op('MULTIPLY',g.op('MULTIPLY',d,ms),fill), volume.inputs['Emission Strength'])
    obj.data.materials[0]['sr_ms'] = ms
    g.put(volume.outputs[0],g.node('ShaderNodeOutputMaterial').inputs['Volume'])
    return obj


def smoke_volume(name, loc, size, density, rgb=(.9,.9,.9), noise_scale=1.0, drift=(0,0,0),
                 ms=None, *, kind="smoke", seed=None, churn=1.0, lobe=None, grow=0.0, grow_frame=None):
    """Soft smoke, crosswind-sheared bank with directional fill, or local +X steam jet.
    v2 kinds: 'billow' (cauliflower bank: crisp lobes, shadowed creases, fast churn) and 'jet'
    (dense directional steam pouring along local +X at |drift| m/s). churn scales the boiling
    rate of the v2 kinds; lobe is their lobe size in metres (default from the box size).
    grow (any kind, default 0 = off): the volume swells by this fraction per second around its
    centre from grow_frame (default: scene start), via delta_scale, so keyed scale still works."""
    if kind not in ('smoke', 'steam', 'bank', 'billow', 'jet'):
        die("smoke_volume kind must be 'smoke', 'bank', 'steam', 'billow' or 'jet'")
    phase = random.Random(name).uniform(0,13) if seed is None else float(seed)
    if kind in ('billow', 'jet'):
        obj = _cauliflower(name, loc, size, density, rgb, noise_scale, drift, ms, kind, phase, churn, lobe)
    else:
        obj = _billow(name, loc, size, density, rgb, noise_scale, drift, ms, kind, phase)
    if grow:
        sc = bpy.context.scene
        f0 = sc.frame_start if grow_frame is None else grow_frame
        fps = sc.render.fps / sc.render.fps_base
        for i in range(3):
            fc = obj.driver_add("delta_scale", i)
            fc.driver.type = 'SCRIPTED'
            fc.driver.expression = f"max(.3, 1+{grow / fps:.6f}*(frame-{f0:.3f}))"
    return obj


def clouds(name, loc, size, density=.12, *, seed=0, drift=(.6,0,.08), noise_scale=1.1,
           rgb=(.95,.98,1), ms=None):
    """A finite sun-lit cumulus cluster with a broad base and raised cauliflower crowns."""
    size = vec3(size, "size")
    root = _root(name, loc)
    lobes = [((0,0,-.13),(.99,.92,.64)), ((-.24,.02,.025),(.49,.67,.81)),
             ((.01,.04,.12),(.53,.78,.76)), ((.25,-.05,-.04),(.43,.61,.62))]
    rng = random.Random(seed)
    for i,(centre, extent) in enumerate(lobes):
        pos = Vector(centre)
        pos.x += rng.uniform(-.042,.042)
        pos.z += rng.uniform(-.047,.047)
        puff = _billow(f"{name}_{i}", size*pos, size*Vector(extent), density,
                       rgb, noise_scale, drift, ms, 'clouds', rng.uniform(0,17))
        puff.parent = root
    return root


def _key(owner, prop, value, frame):
    setattr(owner, prop, value)
    owner.keyframe_insert(data_path=prop, frame=frame)


def sparks(name, loc, f0, duration, size=1.0, seed=0, *, count=32, direction=None, spread=.45):
    """Seeded radial or conical ejecta. Size is maximum travel in metres; duration is frames."""
    if duration <= 0 or size <= 0 or count < 0:
        die("sparks needs positive duration and size, and a nonnegative count")
    axis = vec3(direction) if direction is not None else None
    if axis is not None and axis.length < 1e-9:
        die("sparks direction must be nonzero")
    root = _root(name, loc)
    rng = random.Random(seed)
    mesh = bpy.data.meshes.new(name+"_shard")
    mesh.from_pydata([(0,0,-.6),(.7,0,0),(-.35,.6,0),(-.35,-.6,0),(0,0,.4)], [],
                     [(0,2,1),(0,3,2),(0,1,3),(4,1,2),(4,2,3),(4,3,1)])
    material = bpy.data.materials.new(name+"_ember")
    mesh.materials.append(material)
    graph = _Graph(material)
    variation = graph.node('ShaderNodeObjectInfo').outputs['Random']
    hue = graph.ramp(variation, [(0,(1,.21,.05)),(.7,(1,.50,.17)),(1,(1,.82,.45))], "Ember colour")
    radiance = graph.op('ADD',1.2,graph.op('MULTIPLY',variation,3.8))
    graph.put(graph.emission(hue,radiance),graph.node('ShaderNodeOutputMaterial').inputs['Surface'])
    fans = [Vector((rng.uniform(-1,1), rng.uniform(-.48,.48), rng.uniform(-1,1))).normalized()
            for _ in range(5)]
    for i in range(int(count)):
        particle = link(bpy.data.objects.new(f"{name}_{i:02}", mesh))
        particle.parent = root
        heading = axis.normalized() if axis is not None else rng.choice(fans)
        jitter = Vector([rng.gauss(0,spread) for _ in range(3)])
        velocity = (heading + jitter).normalized()
        particle.rotation_euler = velocity.to_track_quat('Z','Y').to_euler()
        birth = f0 + rng.uniform(0,.18)*duration
        life = f0 + duration - birth
        life *= rng.uniform(.52,1)
        reach = rng.uniform(.32,1)*size
        width = rng.uniform(.0013,.0034)*size
        scale = Vector((width,width,rng.uniform(.014,.059)*size))
        for t, distance, glow in [(0,0,0),(.10,.15,1),(.66,.75,.69),(1,1,0)]:
            frame = birth + life*t
            _key(particle,'location',velocity*(reach*distance),frame)
            _key(particle,'scale',scale*glow,frame)
    return root


def explosion(name, loc, f0, duration, size, seed=0):
    """Short expanding fire pockets, light and ejecta; the last third fades to dark smoke."""
    if duration <= 0 or size <= 0:
        die("explosion requires positive duration and size")
    root = _root(name, loc)
    rng = random.Random(seed)
    for i,(offset,factor,delay) in enumerate([((0,0,0),1,0),((-.33,-.17,.09),.68,.07),
                                              ((.38,-.21,.25),.49,.12)]):
        puff = geo.box(f"{name}_pocket{i}", (2,2,2), Vector(offset)*size)
        puff.parent = root
        g = _material(puff, "burn")
        p = g.vec('SUBTRACT',g.vec('MULTIPLY',g.node('ShaderNodeTexCoord').outputs['Generated'],(2,2,2)),(1,1,1))
        noise = g.noise(p, 2.45, 5, .024, rng.uniform(0,17), .42)['Fac']
        field = g.op('ADD',g.op('SUBTRACT',.68,g.vec('LENGTH',p)),g.op('MULTIPLY',g.op('SUBTRACT',noise,.5),1.53))
        mask = g.ramp(field,[(0,0),(.12,.55),(.25,1)], "Expanding edge")
        hot = g.ramp(noise,[(.30,0),(.49,.003),(.56,.033),(.65,.64),(.72,.86)], "Hot pockets")
        # Narrow curling flame fronts around the darker partially burnt gas.
        front = g.ramp(noise,[(.52,0),(.564,.02),(.581,.41),(.599,.026),(.63,0)], "Flame fronts")
        hot = g.op('ADD',hot,front)
        color = g.ramp(noise,[(.3,(.15,.012,.001)),(.52,(1,.085,.009)),
                              (.63,(1,.48,.14)),(.72,(1,.92,.72))], "Temperature")
        volume = g.node('ShaderNodeVolumePrincipled')
        volume.inputs['Color'].default_value = (.13,.145,.15,1)
        volume.inputs['Density Attribute'].default_value = ''
        volume.inputs['Color Attribute'].default_value = ''
        power = g.node('ShaderNodeValue', 'Radiance').outputs[0]
        soot = g.node('ShaderNodeValue', 'Smoke dissipation').outputs[0]
        g.put(g.op('MULTIPLY',mask,soot),volume.inputs['Density'])
        g.put(color,volume.inputs['Emission Color'])
        g.put(g.op('MULTIPLY',power,g.op('MULTIPLY',hot,mask)),volume.inputs['Emission Strength'])
        g.put(volume.outputs[0],g.node('ShaderNodeOutputMaterial').inputs['Volume'])
        radius = size*factor
        start = f0 + duration*delay
        for t,scale,fire,smoke in [(0,.04,0,0),(.16,.47,56,2),(.46,.87,38,3),
                                   (.69,1.03,1.5,2.6),(.79,1.12,0,2.1),(.9,1.24,0,.85),(1,1.35,0,0)]:
            f = start + (duration*(1-delay))*t
            _key(puff,'scale', (radius*scale, radius*.91*scale, radius*.95*scale), f)
            _key(power,'default_value', fire/radius, f)
            _key(soot,'default_value', smoke/radius, f)
    spill = light.point(name+"_flash",(0,0,0),0,(1,.34,.10),size*.29)
    spill.parent = root
    spill.data.volume_factor = 0
    for t,power in [(0,0),(.18,310),(.47,230),(.74,0),(1,0)]:
        _key(spill.data,'energy', power*size**2, f0+t*duration)
    ejecta = sparks(name+"_ejecta",(0,0,0),f0,duration*.85,size*2.8,seed+13)
    ejecta.parent = root
    return root


def stars(scene, density=1.0, seed=0):
    """Sparse celestial sphere. Call after the shot's compositor setup. Density scales star count."""
    if density < 0:
        die("stars density must be nonnegative")
    world = scene.world
    if world is None or not world.get("sr_stars") or world.users > 1:
        world = bpy.data.worlds.new("FX stars")
    world["sr_stars"] = True
    scene.world = world
    g = _Graph(world)
    normal = g.node('ShaderNodeTexCoord').outputs['Generated']
    rng = random.Random(seed)
    direction = g.vec('ADD',normal, tuple(rng.uniform(-4,4) for _ in range(3)))
    cells = g.node('ShaderNodeTexVoronoi')
    cells.inputs['Scale'].default_value = 95
    g.put(direction, cells.inputs['Vector'])
    radius = g.ramp(cells.outputs['Distance'],[(0,1),(.045,.75),(.091,0)], "Angular disc")
    chance = g.components(cells.outputs['Color'])['X']
    chosen = g.op('LESS_THAN', chance, min(1,density*.080))
    magnitude = g.components(cells.outputs['Color'])['Y']
    lightness = g.op('ADD',.20,g.op('MULTIPLY',.84,g.op('POWER',magnitude,2.4)))
    shimmer = g.node('ShaderNodeValue', "Subtle scintillation").outputs[0]
    add_frame_driver(shimmer,None,f"1+.025*sin(frame*.11+{float(seed):.8f})")
    brightness = g.op('MULTIPLY',g.op('MULTIPLY',radius,chosen),g.op('MULTIPLY',lightness,shimmer))
    bg = g.node('ShaderNodeBackground')
    bg.inputs['Color'].default_value = (.87,.94,1,1)
    g.put(brightness,bg.inputs['Strength'])
    g.put(bg.outputs[0],g.node('ShaderNodeOutputWorld').inputs['Surface'])
    _sharp_world_pass(scene)
    return world


def _sharp_world_pass(scene):
    """EEVEE blurs Combined during a pan, but leaves the native Env pass sharp."""
    scene.use_nodes = True
    scene.render.film_transparent = True
    tree = scene.node_tree
    layers = [node for node in tree.nodes if node.type == 'R_LAYERS' and node.scene in (None, scene)]
    if not layers:
        layers = [tree.nodes.new('CompositorNodeRLayers')]
    for source in layers:
        layer = scene.view_layers.get(source.layer) or scene.view_layers[0]
        layer.use_pass_environment = True
        if any(link.to_node.get("sr_star_merge") for link in source.outputs['Image'].links):
            continue
        targets = [link.to_socket for link in source.outputs['Image'].links]
        if not targets:
            output = next((n for n in tree.nodes if n.type == 'COMPOSITE'), None)
            if output is None:
                output = tree.nodes.new('CompositorNodeComposite')
            if not output.inputs['Image'].is_linked:
                targets = [output.inputs['Image']]
        opaque = tree.nodes.new('CompositorNodeSetAlpha')
        opaque.label = "Opaque world sky"
        opaque.mode = 'REPLACE_ALPHA'
        opaque.inputs['Alpha'].default_value = 1
        opaque.location = source.location + Vector((180,-220))
        tree.links.new(source.outputs['Env'], opaque.inputs['Image'])
        over = tree.nodes.new('CompositorNodeAlphaOver')
        over.label = "Blurred foreground over sharp world"
        over["sr_star_merge"] = True
        over.location = source.location + Vector((390,-150))
        tree.links.new(opaque.outputs['Image'],over.inputs[1])
        tree.links.new(source.outputs['Image'],over.inputs[2])
        for socket in targets:
            tree.links.new(over.outputs[0],socket)


# ============================================================================================
# v2 (FX owner, 2026-12-03): 3D jet flame, cauliflower smoke banks, directional steam jets,
# airflow streaks (wisps, vapour, curtains, vacuum trails), fireball and fly-through flash.
# Everything below is additive: the functions above keep their signatures, defaults and looks.
# ============================================================================================

_light_mod = light


def _fps():
    r = bpy.context.scene.render
    return r.fps / r.fps_base


def _wobble(seed, amount, rate=1.0):
    """Driver expression: 1 + amount * (three incommensurate sines; periods ~1-6 frames)."""
    s = float(seed) % 97.0
    return (f"(1+{amount:.5f}*(.50*sin(frame*{.97*rate:.5f}+{s*1.7:.4f})"
            f"+.30*sin(frame*{2.31*rate:.5f}+{s*2.9:.4f})+.20*sin(frame*{5.3*rate:.5f}+{s*.37:.4f})))")


def _value(g, label, expr):
    v = g.node('ShaderNodeValue', label).outputs[0]
    add_frame_driver(v, None, expr)
    return v


def _tube_mesh(name, length, radius, spread, rings=30, segs=40, z0=0.0, power=.8):
    verts, faces = [], []
    for i in range(rings + 1):
        t = i / rings
        r = radius * (1 + spread * t ** power)
        for j in range(segs):
            a = 2 * math.pi * j / segs
            verts.append((r * math.cos(a), r * math.sin(a), z0 + length * t))
    for i in range(rings):
        for j in range(segs):
            a, b = i * segs + j, i * segs + (j + 1) % segs
            faces.append((a, b, b + segs, a + segs))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    for poly in mesh.polygons:
        poly.use_smooth = True
    return mesh


def _facing(g):
    geom = g.node('ShaderNodeNewGeometry')
    return g.op('ABSOLUTE', g.vec('DOT_PRODUCT', geom.outputs['Normal'], geom.outputs['Incoming']))


def _additive(g, emission):
    add = g.node('ShaderNodeAddShader')
    g.put(g.node('ShaderNodeBsdfTransparent').outputs[0], add.inputs[0])
    g.put(emission, add.inputs[1])
    return add.outputs[0]


def _over(g, alpha, shader):
    mix = g.node('ShaderNodeMixShader')
    g.put(alpha, mix.inputs[0])
    g.put(g.node('ShaderNodeBsdfTransparent').outputs[0], mix.inputs[1])
    g.put(shader, mix.inputs[2])
    return mix.outputs[0]


def _combine(g, x, y, z):
    c = g.node('ShaderNodeCombineXYZ')
    for i, v in enumerate((x, y, z)):
        g.put(v, c.inputs[i])
    return c.outputs[0]


def _cyl_coords(g, p, around, along_scale):
    """Seamless (cos, sin) * around, z / along_scale: noise on a cylinder, stretched along its axis."""
    x, y, z = g.components(p)
    unit = g.vec('NORMALIZE', _combine(g, x, y, 0.0))
    ux, uy, _ = g.components(unit)
    return _combine(g, g.op('MULTIPLY', ux, around), g.op('MULTIPLY', uy, around), g.op('DIVIDE', z, along_scale))


def _lit_haze(g, rgb, ambient):
    """Thin smoke surface: diffuse + translucent response to the scene lights, plus `ambient` emission."""
    d = g.node('ShaderNodeBsdfDiffuse')
    d.inputs['Color'].default_value = (*rgb, 1)
    tr = g.node('ShaderNodeBsdfTranslucent')
    tr.inputs['Color'].default_value = (*rgb, 1)
    a = g.node('ShaderNodeAddShader')
    g.put(d.outputs[0], a.inputs[0])
    g.put(tr.outputs[0], a.inputs[1])
    if ambient <= 0:
        return a.outputs[0]
    b = g.node('ShaderNodeAddShader')
    g.put(a.outputs[0], b.inputs[0])
    g.put(g.emission((*rgb, 1), float(ambient)), b.inputs[1])
    return b.outputs[0]


# ------------------------------------------------------------------------------------- fire

def jet(name, loc, direction, length, radius, rgb=(1.0, .30, .045), strength=1.7, seed=0, *,
        spread=.3, core=1.0, streaks=1.0, flicker=.12, speed=1.0, tail=0.0,
        tail_rgb=(.42, .44, .44), tail_density=.38, light=True, throat=True, light_power=1.0, keys=None,
        hot=.18, bay=1.0, tail_spread=1.2):
    """3D booster flame along local +Z (= direction) from the nozzle at loc.

    An additive emissive shell whose brightness follows the view path through the column: amber
    sheath, white-pink core at the nozzle, fine streaks pouring down the axis, ragged flickering
    tip, hot throat disc, and two flickering point lights that light nearby metal and smoke.
    tail > 0 adds a grey exhaust column (tail = its length in flame lengths) lit by the scene.
    keys: optional [(frame, throttle), ...] (0 = off, 1 = full) keyed on the shell's "throttle"
    property; it scales brightness, light and visible length (ignition, shutdown).
    hot: length fraction of the white-yellow core at the nozzle (the rest is saturated orange);
    bay: power of an orange light just inside the nozzle bay (lights the bay and pod bottom edges);
    tail_spread: how much the grey exhaust column widens over its length.
    Looks right from any side, including from below into the nozzle; needs no camera."""
    axis = vec3(direction, 'direction')
    if min(length, radius) <= 0 or axis.length < 1e-9:
        die("jet requires positive length/radius and a nonzero direction")
    shell = link(bpy.data.objects.new(name, _tube_mesh(name + "_shell", length, radius, spread)))
    shell.location = vec3(loc)
    shell.rotation_euler = axis.normalized().to_track_quat('Z', 'Y').to_euler()
    shell.visible_shadow = False
    g = _material(shell, "jet")
    m = shell.data.materials[0]
    m.surface_render_method = 'BLENDED'
    m.use_backface_culling = False
    p = g.node('ShaderNodeTexCoord').outputs['Object']
    fps = _fps()
    # Exhaust pours away from the nozzle: the streak pattern travels +Z at speed*radius*6 m/s.
    flow = g.drift(p, (0, 0, -speed * radius * 6.0 / fps))
    fine = g.noise(_cyl_coords(g, flow, 4.2, radius * 9.0), 1.7, 4, .05 * speed, seed, .3)['Fac']
    broad = g.noise(_cyl_coords(g, flow, 1.0, radius * 3.0), 1.1, 2, .035 * speed, seed + 5, .2)['Fac']
    t = g.op('DIVIDE', g.components(p)[2], length)
    facing = _facing(g)
    flick = _value(g, "Flicker", _wobble(seed, flicker))
    throttle = _throttle(g, shell, keys)
    flick = g.op('MULTIPLY', flick, g.op('ADD', .3, g.op('MULTIPLY', throttle, .7)))
    # Column body: thick where the view crosses the column, breaking into streaks at the limb.
    limb = g.op('ADD', facing, g.op('MULTIPLY', g.op('SUBTRACT', fine, .5), .55 * streaks))
    body = g.ramp(limb, [(0, 0), (.16, .32), (.45, .85), (.8, 1)], "Column through-path")
    # Ragged tip that flickers in length; broad tongues reach further than the gaps between them.
    reach = g.op('ADD', g.op('DIVIDE', t, flick), g.op('MULTIPLY', g.op('SUBTRACT', broad, .5), .42))
    reach = g.op('ADD', reach, g.op('MULTIPLY', g.op('SUBTRACT', fine, .5), .16 * streaks))
    tip = g.ramp(reach, [(0, 1), (.42, .82), (.78, .22), (.98, 0)], "Ragged flickering tip")
    # Temperature: a small white-yellow core right at the nozzle (first `hot` of the length,
    # strongest on the axis); the rest of the flame is saturated orange with hotter streaks.
    h = max(.02, float(hot))
    hot_t = g.ramp(t, [(0, 1), (h * .5, .8), (h, .35), (min(.95, h * 2.2), 0)], "Nozzle core")
    across = g.op('ADD', .3, g.op('MULTIPLY', facing, .7))
    streak_heat = g.op('MULTIPLY', g.op('SUBTRACT', fine, .45), .35 * streaks)
    temp = g.op('ADD', g.op('MULTIPLY', g.op('MULTIPLY', hot_t, across), core), streak_heat)
    temp = g.op('ADD', temp, .22)
    deep = tuple(c * k for c, k in zip(rgb, (.8, .55, .4)))
    hue = g.ramp(temp, [(.1, deep), (.32, tuple(rgb)), (.6, (1, .55, .16)), (.82, (1, .82, .5)),
                        (1.0, (1, .94, .8))], "Orange body to white-yellow core")
    radiance = g.op('MULTIPLY', g.op('MULTIPLY', body, tip),
                    g.op('MULTIPLY', g.op('ADD', .3, g.op('MULTIPLY', g.op('POWER', g.op('MAXIMUM', temp, 0), 2.0), 1.6)), flick))
    # Filaments: bright streaks with dark gaps, sharper further from the nozzle.
    fil = g.ramp(fine, [(.3, .12), (.5, .62), (.7, 1)], "Filaments")
    fil_amt = g.op('MULTIPLY', streaks, g.op('ADD', .45, g.op('MULTIPLY', t, .55)))
    fil = g.op('ADD', g.op('SUBTRACT', 1, fil_amt), g.op('MULTIPLY', fil, fil_amt))
    radiance = g.op('MULTIPLY', g.op('MULTIPLY', radiance, throttle), fil)
    g.put(_additive(g, g.emission(hue, g.op('MULTIPLY', strength, radiance))),
          g.node('ShaderNodeOutputMaterial').inputs['Surface'])
    if throat:
        cap = geo.cyl(name + "_throat", radius * .93, radius * .02, (0, 0, radius * .01), (0, 0, 0), verts=40)
        cap.parent = shell
        cap.visible_shadow = False
        th = _material(cap, "throat")
        gp = th.node('ShaderNodeTexCoord').outputs['Generated']
        r = th.vec('LENGTH', th.vec('MULTIPLY', th.vec('SUBTRACT', gp, (.5, .5, 0)), (2, 2, 0)))
        co = th.ramp(r, [(0, (1, .9, .7)), (.55, (1, .7, .35)), (.9, (1, .45, .12)), (1, tuple(rgb))], "Hot throat")
        th_on = th.op('MULTIPLY', _value(th, "Flicker", _wobble(seed, flicker)), _throttle(th, cap, keys))
        th.put(th.emission(co, th.op('MULTIPLY', strength * 1.6 * core, th_on)),
               th.node('ShaderNodeOutputMaterial').inputs['Surface'])
    if light:
        watts = strength * radius ** 2 * 550 * light_power
        near = _light_mod.point(name + "_glow", (0, 0, length * .12), 1, rgb, radius * 1.2)
        near.parent = shell
        _throttle_driver(near.data, "energy", f"{watts:.6f}*{_wobble(seed, flicker)}", shell, keys)
        far = _light_mod.point(name + "_glow2", (0, 0, length * .55), 1, rgb, radius * 2)
        far.parent = shell
        far.data.use_shadow = False
        _throttle_driver(far.data, "energy", f"{watts * .35:.6f}*{_wobble(seed + 3, flicker)}", shell, keys)
        if bay > 0:
            # Inside the nozzle bay (upstream of the exit): glows the recess and the pod's bottom edges.
            inner = _light_mod.point(name + "_bay", (0, 0, -radius * 1.1), 1, (1, .36, .08), radius * .6)
            inner.parent = shell
            _throttle_driver(inner.data, "energy", f"{watts * .5 * bay:.6f}*{_wobble(seed + 7, flicker)}", shell, keys)
    if tail > 0:
        _jet_tail(name + "_tail", length, radius, spread, tail, tail_rgb, tail_density, seed, speed, rgb,
                  tail_spread).parent = shell
    return shell


def _throttle(g, obj, keys):
    """Shader value of obj["throttle"] (keyed from keys), or constant 1."""
    if not keys:
        return 1.0
    if "throttle" not in obj:
        obj["throttle"] = float(keys[0][1])
        for f, v in keys:
            obj["throttle"] = float(v)
            obj.keyframe_insert('["throttle"]', frame=f)
    a = g.node('ShaderNodeAttribute', "Throttle")
    a.attribute_type = 'OBJECT'
    a.attribute_name = "throttle"
    return a.outputs['Fac']


def _throttle_driver(owner, path, expr, obj, keys):
    if not keys:
        return add_frame_driver(owner, path, expr)
    fc = owner.driver_add(path)
    d = fc.driver
    d.type = 'SCRIPTED'
    v = d.variables.new()
    v.name = "thr"
    v.type = 'SINGLE_PROP'
    v.targets[0].id = obj
    v.targets[0].data_path = '["throttle"]'
    d.expression = f"thr*{expr}"
    return fc


def _jet_tail(name, length, radius, spread, tail, rgb, density, seed, speed, fire_rgb, widen=1.2):
    """Grey exhaust column continuing a flame; it takes scene light, so the flame light tints its head."""
    L = length * tail
    obj = link(bpy.data.objects.new(name, _tube_mesh(name, L, radius * (1 + spread * .5), widen,
                                                     rings=24, segs=32, z0=length * .55, power=1.0)))
    obj.visible_shadow = False
    g = _material(obj, "jet_tail")
    m = obj.data.materials[0]
    m.surface_render_method = 'BLENDED'
    m.use_backface_culling = True
    p = g.node('ShaderNodeTexCoord').outputs['Object']
    flow = g.drift(p, (0, 0, -speed * radius * 6.0 / _fps()))
    fine = g.noise(_cyl_coords(g, flow, 2.6, radius * 7), 1.5, 4, .02, seed + 11, .2)['Fac']
    broad = g.noise(_cyl_coords(g, flow, .9, radius * 4), 1.0, 2, .015, seed + 13, .2)['Fac']
    t = g.op('DIVIDE', g.op('SUBTRACT', g.components(p)[2], length * .55), L)
    body = g.ramp(g.op('ADD', _facing(g), g.op('MULTIPLY', g.op('SUBTRACT', fine, .5), .6)),
                  [(0, 0), (.2, .35), (.6, 1)], "Column body")
    head = g.ramp(t, [(0, 0), (.04, .9), (.4, .7), (1, 0)], "Mix-in and dissipation")
    grain = g.ramp(g.op('ADD', broad, g.op('MULTIPLY', fine, .5)), [(.3, .35), (.9, 1)], "Streaky breakup")
    alpha = g.op('MINIMUM', 1, g.op('MULTIPLY', density, g.op('MULTIPLY', body, g.op('MULTIPLY', head, grain))))
    add = g.node('ShaderNodeAddShader')
    g.put(_lit_haze(g, rgb, .06), add.inputs[0])
    g.put(g.emission((*fire_rgb, 1), g.op('MULTIPLY', g.ramp(t, [(0, 1), (.06, 0)], "Afterglow"), 1.2)), add.inputs[1])
    g.put(_over(g, alpha, add.outputs[0]), g.node('ShaderNodeOutputMaterial').inputs['Surface'])
    return obj


# ------------------------------------------------------------------------------------- smoke

def _to_local(g, vec):
    t = g.node('ShaderNodeVectorTransform')
    t.vector_type = 'VECTOR'
    t.convert_from = 'WORLD'
    t.convert_to = 'OBJECT'
    g.put(vec, t.inputs[0])
    return g.vec('NORMALIZE', t.outputs[0])


def _sun_dir():
    sun = next((ob for ob in bpy.context.scene.objects if ob.type == 'LIGHT' and ob.data.type == 'SUN'), None)
    if sun is None:
        return Vector((-.6, -.4, .7)).normalized()
    return (sun.matrix_world.to_quaternion() @ Vector((0, 0, 1))).normalized()


def _auto_ms(ms):
    if ms is not None:
        return ms
    scene = bpy.context.scene
    sun = sum(o.data.energy for o in scene.objects if o.type == 'LIGHT' and o.data.type == 'SUN')
    return .06 * sun + (.15 if scene.world and scene.world.get('sr_sky') else 0)


def _cauliflower(name, loc, size, density, rgb, noise_scale, drift, ms, kind, seed, churn, lobe):
    """Billowing smoke. An ellipsoid (or, for kind='jet', a cone along +X) covered in convex
    puffs (3D Voronoi) broken by boiling 4D fBm at two smaller scales. Puffs rise and roll over
    the body and travel with drift. Fake multiple scattering lights every puff from its sun side
    (per-puff normal) and darkens the folds between puffs and the underside."""
    size = vec3(size, "size")
    if min(size) <= 0 or density < 0 or noise_scale <= 0:
        die("volume requires positive extents/noise_scale and nonnegative density")
    obj = geo.box(name, size, loc)
    g = _material(obj, kind)
    fps = _fps()
    gen = g.node('ShaderNodeTexCoord').outputs['Generated']
    pn = g.vec('SUBTRACT', g.vec('MULTIPLY', gen, (2, 2, 2)), (1, 1, 1))
    half = tuple(s / 2 for s in size)
    pm = g.vec('MULTIPLY', pn, half)
    drift = vec3(drift)
    if kind == 'jet':
        L = float(lobe) if lobe else max(.2, min(size[1], size[2]) * .45 / noise_scale)
    else:
        # Few big masses per volume; smaller scales only texture their surface.
        L = float(lobe) if lobe else max(.25, (size[0] * size[1] * size[2]) ** (1 / 3) * .75 / noise_scale)
    bil = kind != 'jet'
    m_scale, m_amp, f_scale, f_amp = (.3, .16, .1, .1) if bil else (.33, .30, .16, .14)
    # Lobes travel with the flow; for a jet they pour out along +X at the drift speed.
    rate = (drift.length, 0, 0) if kind == 'jet' else tuple(drift)
    q = g.drift(pm, tuple(-v / fps for v in rate))
    if kind != 'jet':
        # Lobes rise and roll over the body (churn 1: ~one lobe size per 1.6 s on top of drift).
        q = g.drift(q, (0, 0, -churn * L * .021))
    else:
        x01 = g.components(gen)[0]
        grow = g.op('ADD', .35, g.op('MULTIPLY', x01, 1.3))
        q = g.vec('DIVIDE', q, _combine(g, grow, grow, grow))
    w = _value(g, "Boil phase", f"{float(seed) % 50:.4f}+frame*{.03 * churn:.6f}")
    # Low-frequency warp bends the envelope and shears the lobes.
    wn = g.node('ShaderNodeTexNoise')
    wn.noise_dimensions = '4D'
    g.put(g.vec('DIVIDE', q, (L * 3.0,) * 3), wn.inputs['Vector'])
    g.put(g.op('MULTIPLY', w, .35), wn.inputs['W'])
    wn.inputs['Scale'].default_value = 1.0
    wn.inputs['Detail'].default_value = 0.0
    warp = g.vec('MULTIPLY', g.vec('SUBTRACT', wn.outputs['Color'], (.5, .5, .5)), (L * 1.4,) * 3)
    qw = g.vec('ADD', q, warp)
    p1 = g.vec('DIVIDE', qw, (L,) * 3)
    p2 = g.vec('ADD', g.vec('DIVIDE', qw, (L * m_scale,) * 3), (5.1, 2.3, 7.7))
    # Big convex puffs: 3D Voronoi cells (sphere packing). Medium/fine: 4D fBm boiling in place.
    mn = g.node('ShaderNodeTexNoise')
    mn.noise_dimensions = '4D'
    g.put(p2, mn.inputs['Vector'])
    g.put(g.op('MULTIPLY', w, 1.6), mn.inputs['W'])
    mn.inputs['Scale'].default_value = 1.0
    mn.inputs['Detail'].default_value = 1.0
    b2 = mn.outputs['Fac']
    # Bend the cell walls with the medium noise so puff outlines curve instead of faceting.
    p1 = g.vec('ADD', p1, g.vec('MULTIPLY', g.vec('SUBTRACT', mn.outputs['Color'], (.5, .5, .5)), (.45, .45, .45)))
    vor = g.node('ShaderNodeTexVoronoi', "Puffs")
    vor.voronoi_dimensions = '3D'
    vor.feature = 'F1'
    vor.inputs['Scale'].default_value = 1.0
    vor.inputs['Randomness'].default_value = 1.0
    g.put(p1, vor.inputs['Vector'])
    f1 = vor.outputs['Distance']
    puff = g.op('SUBTRACT', 1, g.op('MULTIPLY', f1, 1.6))
    fn = g.node('ShaderNodeTexNoise')
    fn.noise_dimensions = '4D'
    g.put(g.vec('DIVIDE', qw, (L * f_scale,) * 3), fn.inputs['Vector'])
    g.put(g.op('MULTIPLY', w, 2.3), fn.inputs['W'])
    fn.inputs['Scale'].default_value = 1.0
    fn.inputs['Detail'].default_value = 3.0 if bil else 2.0
    fluff = fn.outputs['Fac']
    # Envelope in normalised box coordinates (0 at the inscribed ellipsoid / cone surface).
    if kind == 'jet':
        _, y, z = g.components(pn)
        yz = g.vec('LENGTH', _combine(g, 0.0, y, z))
        x01 = g.components(gen)[0]
        width = g.op('ADD', .1, g.op('MULTIPLY', .72, g.op('POWER', x01, .6)))
        env = g.op('SUBTRACT', 1, g.op('DIVIDE', yz, width))
        env = g.op('MULTIPLY', env, g.ramp(x01, [(0, 0), (.02, 1), (.68, 1), (.97, 0)], "Inlet and dissipation"))
    else:
        bent = g.vec('ADD', pn, g.vec('MULTIPLY', warp, tuple(.45 / h for h in half)))
        env = g.op('SUBTRACT', 1, g.vec('LENGTH', bent))
    base = g.op('ADD', g.op('MULTIPLY', env, 1.25), -.2)
    lobes = g.op('ADD', g.op('MULTIPLY', g.op('SUBTRACT', puff, .35), .34 if bil else .32),
                 g.op('MULTIPLY', g.op('SUBTRACT', b2, .5), m_amp))
    lobes = g.op('ADD', lobes, g.op('MULTIPLY', g.op('SUBTRACT', fluff, .5), f_amp))
    if bil:
        # The bottom of a bank is a flatter, smoother layer: fade the lobes out below the middle.
        flat = g.ramp(g.components(pn)[2], [(-1, .15), (-.15, 1)], "Smooth underside")
        lobes = g.op('MULTIPLY', lobes, flat)
    field = g.op('ADD', base, lobes)
    body = g.ramp(field, [(0, 0), (.1, .35), (.36, 1)] if not bil else [(0, 0), (.12, .4), (.42, 1)], "Billow surface")
    # Keep density off the box faces (no flat cut-offs).
    ax, ay, az = g.components(g.vec('ABSOLUTE', pn))
    face = g.ramp(g.op('MAXIMUM', ax, g.op('MAXIMUM', ay, az)), [(.82, 1), (.98, 0)], "Box faces")
    body = g.op('MULTIPLY', body, face)
    if kind == 'jet':
        body = g.op('MULTIPLY', body, g.ramp(g.components(gen)[0], [(0, .55), (.3, 1), (1, .85)], "Thin core, dense billows"))
    d = g.op('MULTIPLY', density, body)
    volume = g.node('ShaderNodeVolumePrincipled')
    g.put(d, volume.inputs['Density'])
    volume.inputs['Density Attribute'].default_value = ''
    volume.inputs['Color Attribute'].default_value = ''
    volume.inputs['Color'].default_value = (*rgb, 1)
    volume.inputs['Anisotropy'].default_value = .2
    ms = _auto_ms(ms)
    if ms > 0:
        # Field derivative towards the sun (one extra lobe sample): rising toward the sun means
        # the point sits under a fold (shadow); falling means a sunlit lobe face.
        sun_l = _to_local(g, tuple(_sun_dir()))
        nl = g.vec('NORMALIZE', g.vec('SUBTRACT', p1, vor.outputs['Position']))
        lit_l = g.op('ADD', .5, g.op('MULTIPLY', .5, g.vec('DOT_PRODUCT', nl, sun_l)))
        lit_e = g.op('ADD', .5, g.op('MULTIPLY', .5, g.vec('DOT_PRODUCT', g.vec('NORMALIZE', pn), sun_l)))
        if bil:
            # Soft: blend the big-mass normal with the envelope normal; fine fluff adds low-contrast
            # texture to the lit faces only.
            lit = g.op('ADD', g.op('MULTIPLY', lit_l, .55), g.op('MULTIPLY', lit_e, .45))
            lit = g.op('MULTIPLY', g.op('POWER', lit, 1.2), g.op('ADD', .8, g.op('MULTIPLY', fluff, .4)))
        else:
            lit = g.op('MULTIPLY', g.op('POWER', lit_l, 1.3), g.op('ADD', .35, g.op('MULTIPLY', lit_e, .75)))
        crease = g.ramp(f1, [(.25, 1), (.7, .5)] if bil else [(.2, 1), (.62, .55)], "Shadowed creases")
        upw = g.node('ShaderNodeVectorTransform')
        upw.vector_type = 'VECTOR'
        upw.convert_from = 'OBJECT'
        upw.convert_to = 'WORLD'
        g.put(pn, upw.inputs[0])
        top = g.ramp(g.components(upw.outputs[0])[2], [(-1, .35), (.1, .78), (1, 1)], "Shadowed underside")
        sky = g.op('MULTIPLY', g.op('MULTIPLY', top, crease), .48)
        direct = g.op('MULTIPLY', g.op('POWER', lit, 1.8), g.op('MULTIPLY', crease, 2.5 if bil else 2.1))
        cool = tuple(c * t for c, t in zip(rgb, (.70, .86, 1.04)))
        tint = g.ramp(lit, [(.15, cool), (.8, tuple(rgb))], "Shadow to sunlit tint")
        g.put(tint, volume.inputs['Emission Color'])
        g.put(g.op('MULTIPLY', g.op('MULTIPLY', d, ms), g.op('ADD', sky, direct)), volume.inputs['Emission Strength'])
    obj.data.materials[0]['sr_ms'] = ms
    g.put(volume.outputs[0], g.node('ShaderNodeOutputMaterial').inputs['Volume'])
    return obj


# ------------------------------------------------------------------------------- ascent airflow

_STREAK_KINDS = {
    #            rgb               dens  spread taper ambient across stretch contrast evolve
    'wisp':    ((.80, .82, .82),   .30,  1.6,   1.3,  .04,    3.0,   .14,    .8,     1.0),
    'vapour':  ((.95, .96, .96),   .85,  2.2,   1.0,  .10,    2.5,   .045,   .75,    1.4),
    'curtain': ((.36, .38, .38),   .5,   1.8,   .8,   .03,    1.6,   .40,    .3,     .7),
    'trail':   ((.74, .76, .76),   .55,  .45,   .55,  .05,    4.0,   .09,    .6,     .5),
}


def edge_points(p0, p1, count, jitter=0.0, seed=0):
    """count points evenly along the segment p0-p1 (ends included), each moved by up to jitter metres."""
    p0, p1 = vec3(p0), vec3(p1)
    rng = random.Random(seed)
    n = max(1, int(count))
    pts = []
    for i in range(n):
        t = .5 if n == 1 else i / (n - 1)
        pts.append(tuple(p0.lerp(p1, t) + Vector([rng.uniform(-jitter, jitter) for _ in range(3)])))
    return pts


def _ribbon_mesh(name, length, width, spread, rings=14):
    verts, faces = [], []
    for i in range(rings + 1):
        t = i / rings
        w = width * (1 + spread * t) * .5
        verts += [(-w, 0, length * t), (w, 0, length * t)]
    for i in range(rings):
        a = 2 * i
        faces.append((a, a + 1, a + 3, a + 2))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    uv = mesh.uv_layers.new()
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index
            uv.data[li].uv = (vi % 2, (vi // 2) / rings)
    return mesh


def _streak_material(name, kind, rgb, density, taper, ambient, across, stretch, contrast, evolve, speed, seed):
    material = bpy.data.materials.new(f"{name}_{kind}")
    material["sr_kind"] = "streak_" + kind
    material.surface_render_method = 'BLENDED'
    material.use_backface_culling = False
    g = _Graph(material)
    tc = g.node('ShaderNodeTexCoord')
    u, v, _ = g.components(tc.outputs['UV'])
    z = g.components(tc.outputs['Object'])[2]
    rnd = g.node('ShaderNodeObjectInfo').outputs['Random']
    length = g.node('ShaderNodeAttribute', "Ribbon length")
    length.attribute_type = 'OBJECT'
    length.attribute_name = "sr_len"
    L = g.op('MAXIMUM', length.outputs['Fac'], .01)
    # Flow coordinate in metres: the pattern streams away from the edge at `speed` m/s.
    flow = g.op('SUBTRACT', z, _value(g, "Flow", f"frame*{speed / _fps():.6f}"))
    sl = g.op('MULTIPLY', L, stretch)
    coord = _combine(g, g.op('ADD', g.op('MULTIPLY', u, across), g.op('MULTIPLY', rnd, 17.0)),
                     g.op('DIVIDE', flow, sl), g.op('MULTIPLY', rnd, 9.0))
    phase = _value(g, "Evolve", f"{float(seed) % 50:.4f}+frame*{.02 * evolve:.6f}")
    sn = g.node('ShaderNodeTexNoise')
    sn.noise_dimensions = '4D'
    g.put(coord, sn.inputs['Vector'])
    g.put(g.op('ADD', phase, g.op('MULTIPLY', rnd, 3.0)), sn.inputs['W'])
    sn.inputs['Scale'].default_value = 1.6
    sn.inputs['Detail'].default_value = 1 + 3 * contrast
    sn.inputs['Roughness'].default_value = .6
    sn.inputs['Distortion'].default_value = .15
    streak = sn.outputs['Fac']
    broad_c = _combine(g, g.op('ADD', g.op('MULTIPLY', u, across * .3), rnd), g.op('DIVIDE', flow, g.op('MULTIPLY', sl, 3)), 3.3)
    bn = g.node('ShaderNodeTexNoise')
    bn.noise_dimensions = '4D'
    g.put(broad_c, bn.inputs['Vector'])
    g.put(g.op('MULTIPLY', phase, .7), bn.inputs['W'])
    bn.inputs['Scale'].default_value = 1.2
    bn.inputs['Detail'].default_value = 2
    broad = bn.outputs['Fac']
    # Across the ribbon: soft edges that meander with the broad noise.
    centre = g.op('ABSOLUTE', g.op('ADD', g.op('SUBTRACT', g.op('MULTIPLY', u, 2), 1),
                                    g.op('MULTIPLY', g.op('SUBTRACT', broad, .5), .7)))
    profile = g.ramp(centre, [(0, 1), (.45, .75), (.85, .15), (1, 0)], "Soft meandering edges")
    # Along the flow: appears at the edge, thins and fades downstream.
    t = g.op('DIVIDE', z, L)
    onset = g.ramp(t, [(0, 0), (.035, 1)], "Shed from edge")
    fade = g.op('POWER', g.op('MAXIMUM', g.op('SUBTRACT', 1, t), 0), taper)
    mask = g.ramp(g.op('ADD', streak, g.op('MULTIPLY', g.op('SUBTRACT', broad, .5), .4)),
                  [(.3, 0), (.5, .45), (.68, 1)], "Streaks")
    mask = g.op('ADD', 1 - contrast, g.op('MULTIPLY', mask, contrast))
    alpha = g.op('MULTIPLY', g.op('MULTIPLY', profile, g.op('MULTIPLY', onset, fade)), mask)
    alpha = g.op('MINIMUM', 1, g.op('MULTIPLY', alpha, density))
    g.put(_over(g, alpha, _lit_haze(g, rgb, ambient)), g.node('ShaderNodeOutputMaterial').inputs['Surface'])
    return material


def streaks(name, origins, direction, length, width, *, kind='wisp', speed=25.0, density=None, rgb=None,
            spread=None, taper=None, ambient=None, seed=0, vary=.35, parent=None, camera_facing=True):
    """Airflow streaks shed from points and stretched along `direction` (the relative airflow,
    e.g. (0,0,-1) past a climbing car). One translucent ribbon per origin, lit by the scene;
    the streak pattern runs downstream at `speed` m/s, widens by `spread`, and thins/fades
    with `taper`. kind: 'wisp' (thin grey vapour off hull edges), 'vapour' (dense white
    condensation off corners/nozzles), 'curtain' (wide dark-grey smoke sheets around pods),
    'trail' (long grey-white vacuum exhaust trail). Returns a parent empty (pass parent= to
    carry the streaks with a moving object). Use edge_points() to spread origins along an edge."""
    if kind not in _STREAK_KINDS:
        die("streaks kind must be one of " + ", ".join(_STREAK_KINDS))
    axis = vec3(direction, 'direction')
    if axis.length < 1e-9 or length <= 0 or width <= 0:
        die("streaks needs a nonzero direction and positive length/width")
    k_rgb, k_d, k_spread, k_taper, k_amb, across, stretch, contrast, evolve = _STREAK_KINDS[kind]
    rgb = k_rgb if rgb is None else tuple(rgb)
    material = _streak_material(name, kind, rgb, k_d if density is None else density,
                                k_taper if taper is None else taper, k_amb if ambient is None else ambient,
                                across, stretch, contrast, evolve, speed, seed)
    root = _root(name, (0, 0, 0))
    if parent is not None:
        root.parent = parent
    rng = random.Random(seed)
    camera = bpy.context.scene.camera
    for i, p in enumerate(origins):
        L = length * rng.uniform(1 - vary, 1 + vary * .6)
        W = width * rng.uniform(1 - vary, 1 + vary)
        mesh = _ribbon_mesh(f"{name}_{i:02}", L, W, k_spread if spread is None else spread)
        mesh.materials.append(material)
        rib = link(bpy.data.objects.new(f"{name}_{i:02}", mesh))
        rib["sr_len"] = L
        rib.parent = root
        rib.location = vec3(p)
        jitter = Vector([rng.gauss(0, .04) for _ in range(3)])
        rib.rotation_euler = (axis.normalized() + jitter).normalized().to_track_quat('Z', 'Y').to_euler()
        rib.visible_shadow = False
        if camera_facing and camera:
            c = rib.constraints.new('LOCKED_TRACK')
            c.track_axis = 'TRACK_NEGATIVE_Y'
            c.lock_axis = 'LOCK_Z'
            c.target = camera
        elif camera_facing:
            twin = link(rib.copy())
            twin.parent = rib
            twin.location = (0, 0, 0)
            twin.rotation_euler = (0, 0, math.pi / 2)
    return root


def screen_path(cam, frame, start_px, end_px, lift=.93):
    """Picture-first placement for streaks: ray-cast the scene through two reference-frame pixels
    (1280x564, y down) at `frame` and return (origin, direction, length) for a path that starts and
    ends `lift` x the surface depth in front of whatever geometry is there (40 m if nothing is hit)."""
    from . import proj
    scene = bpy.context.scene
    scene.frame_set(frame)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eye = cam.matrix_world.translation.copy()

    def point(px):
        ray = (proj.unproject(cam, frame, px, 1.0) - eye).normalized()
        hit, loc, *_ = scene.ray_cast(depsgraph, eye, ray)
        depth = proj.project(cam, frame, loc)[2] if hit else 40.0
        return proj.unproject(cam, frame, px, depth * lift)

    a, b = point(start_px), point(end_px)
    return tuple(a), tuple((b - a).normalized()), (b - a).length


# ------------------------------------------------------------------------------- fireball / flash

def fireball(name, loc, f0, duration, size, seed=0, *, pockets=6, heat=1.0, soot=1.0, sparks=48, light=True):
    """Orange fireball with a white-yellow broken core, dark rolling soot and sparks (reference 1885-1925).
    Several seeded pockets erupt on staggered keys; each burns hot, cools through orange to deep red
    and leaves dark smoke that keeps expanding. size = main pocket radius (m); duration in frames."""
    if duration <= 0 or size <= 0:
        die("fireball requires positive duration and size")
    root = _root(name, loc)
    rng = random.Random(seed)
    specs = [((0, 0, 0), 1.0, 0.0)]
    for i in range(max(0, int(pockets) - 1)):
        d = Vector((rng.uniform(-1, 1), rng.uniform(-.7, .7), rng.uniform(-.6, 1))).normalized() * rng.uniform(.35, .8)
        specs.append((tuple(d), rng.uniform(.4, .75), rng.uniform(.03, .22)))
    for i, (offset, factor, delay) in enumerate(specs):
        puff = geo.box(f"{name}_pocket{i}", (2, 2, 2), Vector(offset) * size)
        puff.parent = root
        puff.visible_shadow = False
        g = _material(puff, "fireball")
        gen = g.node('ShaderNodeTexCoord').outputs['Generated']
        p = g.vec('SUBTRACT', g.vec('MULTIPLY', gen, (2, 2, 2)), (1, 1, 1))
        churn = g.drift(p, (0, 0, -.012))
        noise = g.noise(churn, 2.2, 5, .03, rng.uniform(0, 17), .55)['Fac']
        broad = g.noise(churn, .9, 2, .02, rng.uniform(0, 17), .3)['Fac']
        r = g.vec('LENGTH', p)
        field = g.op('ADD', g.op('SUBTRACT', .7, r), g.op('MULTIPLY', g.op('SUBTRACT', noise, .5), 1.8))
        field = g.op('ADD', field, g.op('MULTIPLY', g.op('SUBTRACT', broad, .5), .5))
        mask = g.ramp(field, [(0, 0), (.08, .6), (.22, 1)], "Billowing edge")
        # Temperature: hottest in the pocket centre and in noise ridges; age (keyed) cools it.
        age = g.node('ShaderNodeValue', 'Cooling').outputs[0]
        core = g.ramp(r, [(0, 1), (.45, .55), (.8, 0)], "Hot centre")
        temp = g.op('SUBTRACT', g.op('ADD', g.op('MULTIPLY', core, .35), g.op('MULTIPLY', noise, .8)), age)
        # Dark unburnt pockets and debris inside the fire.
        temp = g.op('MULTIPLY', temp, g.ramp(broad, [(.35, .25), (.5, 1)], "Dark pockets"))
        color = g.ramp(temp, [(.15, (.05, .006, .001)), (.34, (.5, .06, .008)), (.52, (1, .2, .02)),
                              (.68, (1, .36, .05)), (.84, (1, .6, .18)), (.97, (1, .85, .55))], "Blackbody")
        hot = g.ramp(temp, [(.18, 0), (.34, .08), (.5, .45), (.7, 1), (.9, 1.6)], "Radiance")
        volume = g.node('ShaderNodeVolumePrincipled')
        volume.inputs['Color'].default_value = (.06, .062, .065, 1)
        volume.inputs['Density Attribute'].default_value = ''
        volume.inputs['Color Attribute'].default_value = ''
        power = g.node('ShaderNodeValue', 'Radiance').outputs[0]
        smoke = g.node('ShaderNodeValue', 'Soot').outputs[0]
        flick = _value(g, "Flicker", _wobble(seed + i, .18, 1.3))
        g.put(g.op('MULTIPLY', mask, smoke), volume.inputs['Density'])
        g.put(color, volume.inputs['Emission Color'])
        g.put(g.op('MULTIPLY', g.op('MULTIPLY', power, flick), g.op('MULTIPLY', hot, mask)), volume.inputs['Emission Strength'])
        g.put(volume.outputs[0], g.node('ShaderNodeOutputMaterial').inputs['Volume'])
        radius = size * factor
        start = f0 + duration * delay
        span = duration * (1 - delay)
        for t, scale, fire, sm, cool in [(0, .05, 0, 0, 0), (.06, .45, 5, .8, .02), (.2, .8, 4, 2.0, .06),
                                         (.45, 1.05, 2.6, 3.0, .12), (.7, 1.25, 1.1, 3.4, .22), (.88, 1.38, .3, 2.6, .34),
                                         (1, 1.5, 0, 0, .45)]:
            f = start + span * t
            _key(puff, 'scale', (radius * scale, radius * .92 * scale, radius * .96 * scale), f)
            _key(power, 'default_value', fire * heat / max(radius, .05) ** .5, f)
            _key(smoke, 'default_value', sm * soot / max(radius, .05), f)
            _key(age, 'default_value', cool, f)
    if light:
        spill = _light_mod.point(name + "_flash", (0, 0, 0), 0, (1, .42, .14), size * .35)
        spill.parent = root
        spill.data.volume_factor = 0
        for t, pw in [(0, 0), (.06, 420), (.2, 300), (.45, 120), (.75, 10), (1, 0)]:
            _key(spill.data, 'energy', pw * size ** 2 * heat, f0 + t * duration)
    if sparks:
        ej = globals()['sparks'](name + "_sparks", (0, 0, 0), f0, duration * .8, size * 2.6, seed + 13, count=int(sparks))
        ej.parent = root
    return root


def flash(name, loc, f0, duration, size, rgb=(1.0, .55, .22), strength=4.0, *, peak=.3, light=True):
    """Fly-through flash (reference 1970-1990): an emission-only glow sphere that swells to size
    (radius, m) and fades over duration frames. The camera passing inside it fills the frame with
    orange-white light; outside it reads as a soft orange-white blast with a hot core."""
    if duration <= 0 or size <= 0:
        die("flash requires positive duration and size")
    obj = geo.box(name, (2, 2, 2), loc)
    obj.visible_shadow = False
    g = _material(obj, "flash")
    gen = g.node('ShaderNodeTexCoord').outputs['Generated']
    p = g.vec('SUBTRACT', g.vec('MULTIPLY', gen, (2, 2, 2)), (1, 1, 1))
    n = g.noise(p, 1.6, 3, .05, 3.3, .4)['Fac']
    r = g.op('ADD', g.vec('LENGTH', p), g.op('MULTIPLY', g.op('SUBTRACT', n, .5), .35))
    fall = g.ramp(r, [(0, 1), (.35, .55), (.75, .12), (1, 0)], "Glow falloff")
    fire = g.noise(g.drift(p, (0, 0, -.01)), 3.2, 5, .06, 7.1, .6)['Fac']
    heat = g.op('MULTIPLY', fall, g.ramp(fire, [(.28, .05), (.5, .6), (.72, 1.5)], "Broken fire"))
    color = g.ramp(heat, [(0, (.35, .04, .005)), (.25, (1, .25, .03)), (.55, tuple(rgb)), (.85, (1, .8, .5)),
                          (1.2, (1, .93, .8))], "Blackbody")
    fall = heat
    power = g.node('ShaderNodeValue', 'Flash').outputs[0]
    volume = g.node('ShaderNodeVolumePrincipled')
    volume.inputs['Density'].default_value = 0.0
    volume.inputs['Density Attribute'].default_value = ''
    volume.inputs['Color Attribute'].default_value = ''
    g.put(color, volume.inputs['Emission Color'])
    g.put(g.op('MULTIPLY', power, fall), volume.inputs['Emission Strength'])
    g.put(volume.outputs[0], g.node('ShaderNodeOutputMaterial').inputs['Volume'])
    keys = [(0, .15, 0), (peak * .5, .7, 1), (peak, 1, .9), (.6, 1.12, .35), (1, 1.2, 0)]
    for t, s, e in keys:
        f = f0 + t * duration
        _key(obj, 'scale', (size * s,) * 3, f)
        _key(power, 'default_value', strength * e / max(size, .05), f)
    if light:
        lamp = _light_mod.point(name + "_light", (0, 0, 0), 0, rgb, size * .3)
        lamp.parent = obj
        lamp.data.volume_factor = 0
        for t, s, e in keys:
            _key(lamp.data, 'energy', strength * e * 40 * size ** 2, f0 + t * duration)
    return obj
