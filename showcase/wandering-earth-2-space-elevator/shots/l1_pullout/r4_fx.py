"""Shot-side fire, slipstream and fast foreground pass for the end of the pullout."""
import math
from pathlib import Path

import bpy
from mathutils import Vector
from sr.fx import _Graph

import sr

FLICKER = .075
BAY_WATTS = 900
FIRE = dict(radius=1.38, rgb=(1, .31, .055), strength=1.25, core=.90, hot=.42,
            spread=.22, streaks=1, speed=1.85, flicker=FLICKER, tail=5.0,
            tail_rgb=(.46, .32, .32), tail_density=.41, tail_spread=2.5,
            light_power=.32, bay=0)
# The first combustion maximum falls about 2/5 down the body, the second near its tip.
HEAT = [(0,.41),(.18,.24),(.37,.91),(.45,.82),(.61,.07),(.78,.88),(.91,.62),(1,.33)]
OUTER_CURTAIN, INNER_CURTAIN = .18, .14
ARM_TRACK = [(1754, 330,-340), (1755, 315,-211), (1756, 293,-91),
             (1756.76, 240, -17), (1757, 226,-6), (1757.24, 210, 5), (1758, 109, 192)]
ARM_DEPTH = 68


def set_ramp(node, stops):
    ramp = node.color_ramp
    while len(ramp.elements) > 1:
        ramp.elements.remove(ramp.elements[-1])
    for i, (position, value) in enumerate(stops):
        element = ramp.elements.new(position) if i else ramp.elements[0]
        element.position = position
        rgb = (value,) * 3 if isinstance(value, (int, float)) else value
        element.color = (*rgb, 1)


def restore_matched_pods():
    """Carry the approved R3 pod meshes and label poses through to the R2 L2 cut."""
    snapshot = Path(__file__).resolve().parents[2] / "docs/research/fx2/scenes/l1_pullout.blend"
    names = [f"{part}_{tag}" for part in ("pod","pod_markings") for tag in "ABCD"]
    current = [bpy.data.objects[n] for n in names]
    with bpy.data.libraries.load(str(snapshot), link=False) as (_, archive):
        archive.objects = names
    for obj, old in zip(current, archive.objects):
        obj.data = old.data
        obj.matrix_basis = old.matrix_basis.copy()
        # The shared car gained five fittings on each pod after both shots were built.
        for child in obj.children:
            if child.type == 'MESH':
                child.hide_render = True
    bpy.context.view_layer.update()


def pod_jet(name, p, seed, index):
    length = 15.4 if index == 2 else 16.4
    jet = sr.fx.jet("l1_jet_" + name, p, (0,0,-1), length, seed=seed, **FIRE)
    # The pod floor is level in the shared asset. At the steeper exit angle
    # the film reveals the two outlets at different depths under that floor.
    for frame, lift in ((1733,.10),(1745,.85),(1757,1.28)):
        jet.location.z = p[2] + (lift if index==2 else -.40)
        jet.keyframe_insert("location", frame=frame)
    for frame, scale in ((1733,1.056),(1745,1.0),(1757,.90)):
        jet.scale.z = scale if index==2 else .98+.35*(scale-1)
        jet.keyframe_insert("scale", frame=frame)
    nt = jet.data.materials[0].node_tree
    ramps = {n.label: n for n in nt.nodes if n.type == 'VALTORGB'}
    heat = ramps["Nozzle core"]
    # Feed the same advected 3-D noise that displaces the flame tip into its heat
    # bands. Each outlet's seed and phase thus move both the light and dark lobes.
    ragged = ramps["Ragged flickering tip"]
    nt.links.new(ragged.inputs[0].links[0].from_socket, heat.inputs[0])
    set_ramp(heat, HEAT)
    set_ramp(ragged, [(0,.83),(.40,1),(.72,.86),(.83,.58),(.91,.17),(.99,0)])
    set_ramp(ramps["Column through-path"], [(0,0),(.17,.10),(.43,.53),(.74,1)])
    set_ramp(ramps["Orange body to white-yellow core"],
             [(.08,(.85,.17,.025)),(.32,(1,.30,.045)),(.62,(1,.46,.085)),
              (.82,(1,.49,.12)),(1,(1,.56,.18))])
    # Keep the grey sublimating gas visible in the shadow below the aft fairings.
    tail = next(o for o in jet.children if o.name.endswith("_tail"))
    tail_nodes = tail.data.materials[0].node_tree.nodes
    ambient = next(n for n in tail_nodes if n.type == 'EMISSION' and not n.inputs["Strength"].is_linked)
    ambient.inputs["Strength"].default_value = 1.12
    for node in tail_nodes:
        if node.type in ("BSDF_DIFFUSE","BSDF_TRANSLUCENT"):
            node.inputs["Color"].default_value = tuple(c*.42 for c in FIRE["tail_rgb"])+(1,)
        elif node.label == "Column body":
            set_ramp(node,[(0,0),(.22,.075),(.63,.73),(.90,1)])
        elif node.label == "Streaky breakup":
            set_ramp(node,[(.30,.62),(.90,.96)])
    # A cooler pocket develops inside the burning gas, leaving its edges lit.
    xyz = nt.nodes.new("ShaderNodeSeparateXYZ")
    coords = next(n for n in nt.nodes if n.type == 'TEX_COORD')
    nt.links.new(coords.outputs["Object"], xyz.inputs[0])
    def op(kind, a, b):
        return sr.mat._math(nt,kind,a,b)
    phase = nt.nodes.new("ShaderNodeValue").outputs[0]
    sr.util.add_frame_driver(phase,None,f".23*sin(frame*.47+{seed})")
    dx = op('ADD', op('DIVIDE',xyz.outputs['X'],FIRE["radius"]*.72), phase)
    t = op('DIVIDE',xyz.outputs['Z'],length)
    dz = op('DIVIDE',op('SUBTRACT',t,op('ADD',.60,op('MULTIPLY',phase,.16))),.181)
    dist = op('ADD',op('MULTIPLY',dx,dx),op('MULTIPLY',dz,dz))
    cool = op('ADD',.17,op('MULTIPLY',.83,op('MINIMUM',1,dist)))
    emit = next(n for n in nt.nodes if n.type == 'EMISSION')
    # The lower combustion lobe has a pink-peach fringe where it mixes with
    # the neutral exhaust. It moves with the broken heat front.
    rim = nt.nodes.new("ShaderNodeValToRGB")
    rim.label = "Lower peach lobe"
    nt.links.new(ragged.inputs[0].links[0].from_socket, rim.inputs[0])
    set_ramp(rim,[(0,0),(.65,0),(.82,.64),(.93,.80),(1,.42)])
    tint=nt.nodes.new("ShaderNodeMixRGB")
    nt.links.new(rim.outputs[0],tint.inputs[0])
    nt.links.new(emit.inputs['Color'].links[0].from_socket,tint.inputs[1])
    tint.inputs[2].default_value=(1.0,.46,.25,1)
    nt.links.new(tint.outputs[0],emit.inputs['Color'])
    power = emit.inputs['Strength']
    angle=op('ARCTAN2',xyz.outputs['Y'],xyz.outputs['X'])
    theta=op('ADD',op('MULTIPLY',angle,18),op('ADD',phase,op('MULTIPLY',t,3)))
    stripes=op('SINE',theta,0)
    inlet=op('MAXIMUM',0,op('SUBTRACT',1,op('MULTIPLY',t,2.55)))
    filaments=op('ADD',1,op('MULTIPLY',stripes,op('MULTIPLY',.68,inlet)))
    strength = nt.nodes.new("ShaderNodeValue").outputs[0]
    for frame, gain in ((1733,1.10),(1745,.91),(1757,.70)):
        strength.default_value=gain if index==2 else .98+.30*(gain-1)
        strength.keyframe_insert("default_value",frame=frame)
    detail=op('MULTIPLY',strength,op('MULTIPLY',cool,filaments))
    nt.links.new(op('MULTIPLY',power.links[0].from_socket,detail),power)
    for v in jet.data.vertices:
        t = v.co.z / length
        taper = 1 - .49 * max(0, (t - .58)/.42)**1.55
        v.co.x *= taper
        v.co.y *= taper
    # The emitting area is just outside the front lip and aims back/up at its face.
    rear = name[0] in 'CD'
    loc = (p[0], -25.4 if rear else 18.1, p[2] - 2.5)
    target = (p[0], -29.5 if rear else 15.4, p[2] + 1.8)
    lamp = sr.light.area("l1_bay_spill_" + name, loc, target, 3.8, BAY_WATTS,
                         rgb=(1, .245, .045))
    lamp.data.shape="RECTANGLE"
    lamp.data.size_y=1.45
    sr.util.add_frame_driver(lamp.data, "energy", f"{BAY_WATTS}*{sr.fx._wobble(seed, FLICKER)}")
    scattered_light(jet,length,seed)
    return jet


def scattered_light(jet,length,seed):
    # Dust just outside the luminous tube scatters a broad amber halo up to
    # the lip. It follows the jet through the small outlet-height corrections.
    halo=sr.fx._sheet(jet.name+"_halo", (0,0,0), Vector((0,0,1)), length*1.28, 6)
    halo.parent=jet
    halo.rotation_euler=(0,0,0)
    halo.location.z=-length*.13
    halo.visible_shadow=False
    m=bpy.data.materials.new(halo.name)
    halo.data.materials.append(m)
    g=_Graph(m)
    uv=g.node("ShaderNodeTexCoord").outputs['UV']
    u,v,_=g.components(uv)
    r=g.op('ABSOLUTE',g.op('SUBTRACT',g.op('MULTIPLY',u,2),1))
    across=g.ramp(r,[(0,1),(.24,.74),(.46,.33),(.76,.055),(1,0)],"Amber scattering")
    along=g.ramp(v,[(0,0),(.13,.85),(.40,1),(.62,.63),(.78,.86),(.90,.29),(1,0)],"Plume envelope")
    flick=g.node("ShaderNodeValue").outputs[0]
    sr.util.add_frame_driver(flick,None,sr.fx._wobble(seed,FLICKER))
    power=g.op('MULTIPLY',.30,g.op('MULTIPLY',flick,g.op('MULTIPLY',across,along)))
    hue=g.ramp(v,[(0,(1,.28,.065)),(.58,(1,.27,.065)),(.79,(1,.18,.15)),(1,(1,.22,.20))],'Afterglow colour')
    g.put(sr.fx._additive(g,g.emission(hue,power)),
          g.node("ShaderNodeOutputMaterial").inputs['Surface'])
    m.surface_render_method='BLENDED'


def veil_gain(material, socket, keys):
    tree = material.node_tree
    original = socket.links[0].from_socket
    gain = tree.nodes.new("ShaderNodeMath")
    gain.operation = 'MULTIPLY'
    gain.label = "Curtain density through pullout"
    tree.links.new(original, gain.inputs[0])
    for frame, value in keys:
        gain.inputs[1].default_value = value
        gain.inputs[1].keyframe_insert("default_value",frame=frame)
    tree.links.new(gain.outputs[0],socket)


def slipstream(key_visible):
    # Keep the R3 arc across the eave. Its older volume thins as the new
    # downstream strands separate and the camera sees through the curtain.
    for tag in "AB":
        for edge in ("outer", "neck"):
            mat = bpy.data.materials[f"l1_{edge}_veil_{tag}"]
            volume = next(n for n in mat.node_tree.nodes if n.type=='PRINCIPLED_VOLUME')
            veil_gain(mat,volume.inputs["Density"],[(1708,1),(1733,.42),(1745,.77),(1757,.19)])
            veil_gain(mat,volume.inputs["Emission Strength"],[(1708,1),(1733,.42),(1745,.77),(1757,.19)])
    for side, tag, y0, y1 in ((1,'A',5.5,17.8),(-1,'B',5.5,17.8),
                              (-1,'C',-17.8,-5.5),(1,'D',-17.8,-5.5)):
        for edge,x,z,n,dx,length,width,density in (
            ('outer',43.6,20,2,.22,70,7,OUTER_CURTAIN),
            ('inner',22.2,8,1,-.1,60,6,INNER_CURTAIN)):
            origins = sr.fx.edge_points((side*x,y0,z), (side*x,y1,z), n, .5, 7)
            group = sr.fx.streaks(f"l1_{edge}_curtain_{tag}", origins, (side*dx,0,-1),
                                  length, width, kind="curtain", speed=48, density=density,
                                  rgb=(.30,.30,.27), seed=11 if edge=='outer' else 12)
            material=group.children[0].data.materials[0]
            mix=next(n for n in material.node_tree.nodes if n.type=='MIX_SHADER')
            veil_gain(material,mix.inputs[0],[(1700,.18),(1733,.39),(1745,.94),(1757,.095)])
            for rib in group.children:
                key_visible(rib, 1700, 1758)


def passing_arm(cam, key_visible):
    root = sr.util.link(bpy.data.objects.new("l1_port_platform_pass", None))
    root.parent = cam
    root.rotation_euler = (.14,.12,math.radians(-12))
    root.scale = (4.15, 2.6, 2.30)
    grey = sr.mat.paint("l1_flyby_panel", (.68,.69,.64), rough=.49)
    face_bs = next(n for n in grey.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    face_bs.inputs["Emission Color"].default_value=(.65,.67,.60,1)
    face_bs.inputs["Emission Strength"].default_value=.85
    rail = sr.mat.paint("l1_flyby_edge", (.66,.69,.64), rough=.39)
    for i in range(8):
        x=(i-3.5)*.66
        block=sr.kit.hull_block((.64,1.25,.85),seed=8+i,loc=(x,0,0),
                                name=f"l1_pass_segment_{i}",markings=False)
        block.scale.y=1.22-.075*i
        block.parent=root
        key_visible(block,1754,1758)
        if i in (1,2,4,6):
            lip=sr.geo.box(f"l1_pass_stiffener_{i}",(.10,1.29,.92), loc=(x,-.02,0),
                           bevel=.02,mat=rail)
            lip.parent=root
            key_visible(lip,1754,1758)
        face=sr.geo.box(f"l1_pass_lit_face_{i}",(.38 if i in (2,5) else .13,.68,.10),loc=(x,-.10,.48),
                        bevel=.022,mat=grey)
        if i in (1,5):
            face.data.materials[0] = rail
        face.parent=root
        key_visible(face,1754,1758)
    # The starboard arm has a broad dark beam behind the ragged forward edge.
    starboard=sr.util.link(bpy.data.objects.new("l1_starboard_platform_pass",None))
    starboard.parent=cam
    starboard.rotation_euler=(.1,.12,math.radians(17))
    starboard.scale=(3.65,2.2,2.4)
    dark=sr.mat.paint("l1_starboard_casting",(.048,.065,.063),rough=.57)
    for j in range(6):
        block=sr.kit.hull_block((.85,1.02,.67),seed=32+j,loc=((j-2.5)*.84,0,0),
                                name=f"l1_starboard_segment_{j}", markings=False)
        block.parent=starboard
        for slot in block.material_slots:
            slot.material=dark
        key_visible(block,1754,1758)
    # A second segmented flange sits along the upper edge of the canopy.
    for i in range(1,8):
        edge=sr.geo.box(f"l1_pass_flange_{i}",(.61,.13,.10),loc=((i-3.5)*.66,.50,.47),
                        bevel=.02,mat=grey if i in (2,3,6) else rail)
        edge.parent=root
        key_visible(edge,1754,1758)
    focal=60.02389429*1280/36
    for f,x,y in [(1754,1024,-350),(1755,1046,-230),(1756,1057,-133),
                  (1757,1095,-28),(1758,1160,251)]:
        starboard.location=((x-640)*ARM_DEPTH/focal,(282-y)*ARM_DEPTH/focal,-ARM_DEPTH)
        starboard.keyframe_insert("location",frame=f)
    for f,x,y in ARM_TRACK:
        root.location=((x-640)*ARM_DEPTH/focal,(282-y)*ARM_DEPTH/focal,-ARM_DEPTH)
        root.keyframe_insert("location",frame=f)


def stitch_cables(cam, key_visible):
    cable=bpy.data.materials["cable_metal"]
    nt=cable.node_tree
    output=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
    surface=output.inputs["Surface"]
    bright=surface.links[0].from_socket
    dark=nt.nodes.new("ShaderNodeBsdfPrincipled")
    dark.inputs["Base Color"].default_value=(.014,.018,.017,1)
    dark.inputs["Specular IOR Level"].default_value=.08
    dark.inputs["Roughness"].default_value=.70
    blend=nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(bright,blend.inputs[1])
    nt.links.new(dark.outputs[0],blend.inputs[2])
    nt.links.new(blend.outputs[0],surface)
    for f,t in [(1737,0),(1754,.68),(1757,.99)]:
        blend.inputs[0].default_value=t
        blend.inputs[0].keyframe_insert("default_value",frame=f)

    # This single background strand is visible at x645 in the film and at x654
    # in L2. At earlier distances the car occludes its middle.
    near=sr.proj.unproject(cam,1757,(645,-300),520)
    far=sr.proj.unproject(cam,1757,(647,900),520)
    thread=sr.geo.tube("l1_middle_guide",near,far,.185,10,
                       mat=sr.mat.paint("l1_far_guide",(.095,.11,.105),rough=.6))
    key_visible(thread,1720,1758)