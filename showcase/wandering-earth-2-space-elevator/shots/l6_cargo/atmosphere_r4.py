"""Cargo service heads, venting, and close hull surfaces for the solved l6 camera."""
import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import math
import random

import bpy
from mathutils import Vector
import sr
import camlib

# Pixel tracks describe the centre of the tool head's crosspiece or jet, not its base.
# Depth is in the solved camera's units. The second head remains alongside the ship.
NEAR_HEAD = [(2479, 710, -712, 9), (2481, 530, -505, 10.1), (2484, 413, -150, 11.4),
             (2487, 245, 170, 12.0),
             (2493, 62, 262, 17), (2499, -230, 356, 22), (2504, -460, 392, 27)]
DECK_HEAD = [(2509, 1790, -125, 12.3), (2514, 1580, -90, 14), (2517, 1290, 44, 15.2),
             (2520, 941, 81, 17), (2523, 644, 148, 19.4), (2529, 296, 251, 29.6),
             (2535, 130, 282, 45), (2541, 66, 282, 64), (2547, 60, 279, 89),
             (2559, 165, 211, 170), (2577, 314, 255, 272), (2595, 359, 214, 533), (2609, 414, 196, 680)]
JET = [(2505, 1550, 266, 11), (2511, 1234, 316, 11.4), (2517, 469, 372, 13.2),
       (2523, -32, 400, 18), (2530, -156, 365, 30)]
BLADE_DEPTH = .23

def _visibility(obj, first, last):
    scene = bpy.context.scene
    for f, hidden in [(scene.frame_start - 1, True), (first, False), (last + 1, True)]:
        for path in ('hide_render', 'hide_viewport'):
            setattr(obj, path, hidden)
            obj.keyframe_insert(path, frame=f)
    for curve in obj.animation_data.action.fcurves:
        if curve.data_path.startswith("hide_"):
            for key in curve.keyframe_points:
                key.interpolation = 'CONSTANT'


def _track(obj, rig, keys):
    obj.parent = rig
    for (fa, xa, ya, da), (fb, xb, yb, db) in zip(keys, keys[1:]):
        for f in range(fa, fb + 1):
            t = (f-fa)/(fb-fa)
            px = (xa + t*(xb-xa), ya + t*(yb-ya))
            obj.location = camlib.unproject(f, px, da*(db/da)**t)
            obj.keyframe_insert('location', frame=f)
    _visibility(obj, keys[0][0], keys[-1][0])


def _service_heads(rig):
    metal = sr.mat.paint("l6_hoist_casting", (.12,.145,.15), rough=.39, wear=.65)
    pale = sr.mat.paint("l6_hoist_lid", (.27,.30,.29), rough=.32, wear=.65)
    aged = sr.mat.paint("l6_hoist_iron", (.07,.079,.078), rough=.51, wear=.8)
    bright = sr.mat.metal_bright("l6_hoist_steel", rough=.24)
    sheen = sr.mat.paint("l6_worn_hoist_edges",(.59,.64,.65),rough=.26,wear=.28)
    bs = next(n for n in sheen.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bs.inputs["Emission Color"].default_value = (.47,.55,.63,1)
    bs.inputs["Emission Strength"].default_value = .38
    black = sr.mat.metal_dark("l6_hoist_guides", rough=.47)
    b = sr.kit._B()
    # Shoe with two nested lids and a folded drip rim. Recesses break up its reflection.
    b.box((3.3,6.4,1.2),(0,0,0),m=metal,bevel=.23)
    b.box((3.52,6.60,.23),(0,0,.56),m=pale,bevel=.10)
    for y in (-1.5,1.46):
        b.box((2.89,2.72,.15),(0,y,.76),m=aged,bevel=.07)
        b.box((2.50,2.47,.20),(-.03,y,.82),m=pale,bevel=.09)
    for y in (-2.8,-1.7,0,1.73,2.8):
        b.bar((-1.52,y,.81),(1.51,y,.81),.11,.13,m=bright)
    for x in (-1.53,1.53):
        b.tube((x,-2.96,.78),(x,2.96,.78),.09,m=bright)
        for y0,y1 in [(-2.86,-1.37),(-1.19,-.84),(-.59,.81),(1.49,2.82)]:
            b.tube((x,y0,.84),(x,y1,.84),.055,m=sheen)
    for y in (-2.89,-.16,2.86):
        b.bar((-.92,y,.89),(1.31,y,.9),.08,.06,m=sheen)
    for y in (-2.47,2.47):
        b.cyl(.44,3.29,(0,y,-.23),r=(0,90,0),m=black)
        b.cyl(.27,.16,(1.7,y,-.23),r=(0,90,0),m=bright)
    for x,y,radius in [(-.67,-1.18,.43),(.57,1.42,.34),(.91,-2.2,.12)]:
        b.cyl(radius,.18,(x,y,.97),m=aged,verts=14)
        b.cyl(radius*.74,.07,(x,y,1.08),m=pale,verts=14)
    for x in (-1.22,-1.02):
        bends=[(x,-2.48,.72),(x,-2.25,1.16),(x,-.76,1.21),(x,-.48,.84)]
        for start,end in zip(bends,bends[1:]):
            b.tube(start,end,.05,m=bright)
    # Facing jaw plates and narrow moving pistons leave the dark slot between them open.
    for sign in (-1,1):
        y = 1.58 * sign
        b.box((2.2,1.25,3.75),(0,y,-2.12),m=metal,bevel=.14)
        b.box((2.44,.28,3.16),(0,y+sign*.6,-2.15),m=aged,bevel=.09)
        for x in (-.87,.87):
            b.tube((x,y-sign*.67,-.62),(x,y-sign*.67,-3.18),.14,m=bright)
        b.box((2.32,1.45,.48),(.04,y-sign*.12,-3.87),m=black,bevel=.13)
        b.box((2.0,.42,.48),(.03,y-sign*.7,-4.18),m=pale,bevel=.15)
    head = b.finish("Final side deck service head")
    _track(head,rig,DECK_HEAD)
    near = bpy.data.objects.new("Close service head over transfer bay",head.data)
    bpy.context.scene.collection.objects.link(near)
    _track(near,rig,NEAR_HEAD)


def _fade_volume(obj, amounts, broken_jet=False):
    """Keep the production billow's density and multiple-scattering fill in phase."""
    nt = obj.active_material.node_tree
    shader = next(n for n in nt.nodes if n.type=='PRINCIPLED_VOLUME')
    control = nt.nodes.new("ShaderNodeValue")
    control.label = "Vent pressure"
    for frame, value in amounts:
        control.outputs[0].default_value = value
        control.outputs[0].keyframe_insert("default_value", frame=frame)
    envelope = control.outputs[0]
    if broken_jet:
        # Split the core into denser curls and transparent wisps at full resolution.
        coords = nt.nodes.new("ShaderNodeTexCoord")
        eddies = nt.nodes.new("ShaderNodeTexNoise")
        nt.links.new(coords.outputs["Generated"],eddies.inputs["Vector"])
        eddies.inputs["Scale"].default_value = 4.0
        eddies.inputs["Detail"].default_value = 2.4
        remap = nt.nodes.new("ShaderNodeValToRGB")
        remap.color_ramp.elements[0].position=.32
        remap.color_ramp.elements[0].color=(.08,.08,.08,1)
        remap.color_ramp.elements[1].position=.58
        nt.links.new(eddies.outputs["Fac"],remap.inputs[0])
        temporal = nt.nodes.new("ShaderNodeMath")
        temporal.operation='MULTIPLY'
        nt.links.new(envelope,temporal.inputs[0])
        nt.links.new(remap.outputs[0],temporal.inputs[1])
        envelope=temporal.outputs[0]
    for name in ['Density','Emission Strength']:
        dest = shader.inputs[name]
        if dest.is_linked:
            source = dest.links[0].from_socket
            mult = nt.nodes.new("ShaderNodeMath")
            mult.operation='MULTIPLY'
            nt.links.new(source,mult.inputs[0])
            nt.links.new(envelope,mult.inputs[1])
            nt.links.new(mult.outputs[0],dest)


def _volumes(rig):
    jet = sr.fx.smoke_volume("Side deck vent", (0,0,0), (3.9,.66,.85), 1.80,
                             rgb=(.89,.94,.98), noise_scale=1.4,
                             drift=(2.8,0,.3), ms=7.8, kind='steam',seed=19)
    _track(jet,rig,JET)
    # Down-left on the image at both ends of the pass. The solved camera yaws
    # through the jet fast enough to change a module-fixed jet's apparent angle.
    for frame,_,_,_ in JET:
        axis=Vector(camlib.cam_local(frame)[1] @ (-.92,-.39,0))
        jet.rotation_euler=axis.to_track_quat('X','Z').to_euler()
        jet.keyframe_insert("rotation_euler",frame=frame)
    for f,s in [(2505,.49),(2511,.82),(2517,1.1),(2523,1.5),(2530,1.95)]:
        jet.scale = (s,s,s)
        jet.keyframe_insert("scale",frame=f)
    _fade_volume(jet, [(2505,0),(2509,.78),(2513,1),(2518,.82),(2521,.18),(2524,.025),(2530,0)],
                 broken_jet=True)
    wake = sr.fx.smoke_volume("Shadowed vapour below near hoist",(0,0,0),(6.7,5.2,2.5),.15,
                              rgb=(.058,.08,.08),noise_scale=1.11,drift=(.6,1,.5),ms=.08,seed=198)
    _track(wake,rig,[(2480,618,148,8),(2487,284,224,10.4),(2493,130,285,15),(2498,-60,333,20)])
    _fade_volume(wake,[(2480,0),(2485,.7),(2489,.82),(2493,.42),(2498,0)])
    # This wake sits just in front of the near hull, so the silver drum remains clear.
    bank = sr.fx.smoke_volume("Hull approach shadow bank",(0,0,0),(39,12,9.4),.69,
                              rgb=(.033,.055,.061),noise_scale=1.12,drift=(.85,0,.5),ms=.23,
                              kind="bank",seed=7)
    bank.parent=bpy.data.objects["end_hull_rig"]
    bank.location=(12.4,.70,3.3)
    _visibility(bank,2595,2609)
    _fade_volume(bank,[(2595,0),(2597,.35),(2600,.98),(2603,.63),(2606,.19),(2609,.04)])


def _emission(name,rgb):
    return sr.mat.emit(name,rgb,1.0)


def _blade():
    # Reuse the edge rig's projected motion. Put the new skin physically near the
    # lens; camera DOF now softens its silhouette, seams, and top rim together.
    blade=bpy.data.objects["end_blade"]
    rig=blade.parent
    old_depth=6.0
    for curve in rig.animation_data.action.fcurves:
        if curve.data_path=='location':
            for k in curve.keyframe_points:
                k.co.y *= BLADE_DEPTH/old_depth
                k.handle_left.y *= BLADE_DEPTH/old_depth
                k.handle_right.y *= BLADE_DEPTH/old_depth
    scale=BLADE_DEPTH/camlib.FPX
    # Width grows towards camera-right. The mid-span bow is visible between the
    # traced endpoints; the rib above it catches the only strong reflection.
    stations=[(-220,-10,26),(0,0,33),(112,-25,71),(245,-46,113),
              (440,-61,155),(625,-53,194),(800,-37,214),(1009,0,246),(1480,6,310)]
    # Each cross-section goes from its dark underside to the top catchlight and
    # the shadowed mechanism beyond. Row colours interpolate across the mesh.
    sections=[(-.012,(.037,.049,.057)),(.035,(.075,.105,.115)),
              (.14,(.093,.129,.146)),(.24,(.070,.104,.123)),(.58,(.106,.141,.156)),
              (.84,(.097,.139,.158)),(.95,(.18,.228,.242)),(1.015,(.115,.156,.16)),
              (1.08,(.028,.041,.042)),(1.62,(.020,.031,.026)),(4.8,(.025,.037,.032))]
    vertices=[];colors=[];faces=[]
    for u,y,w in stations:
        for h,col in sections:
            vertices.append((u*scale,(y+h*w)*scale,0))
            colors.append((*col,1))
    n=len(sections)
    for i in range(len(stations)-1):
        for j in range(n-1):
            a=i*n+j
            faces.append((a,a+n,a+n+1,a+1))
    me=bpy.data.meshes.new("Defocused rolled spar")
    me.from_pydata(vertices,[],faces)
    attr=me.color_attributes.new(name="Rolled finish",type='FLOAT_COLOR',domain='POINT')
    for sample,col in zip(attr.data,colors):
        sample.color=col
    material=bpy.data.materials.new("l6_spar_rolled_finish")
    material.use_nodes=True
    nt=material.node_tree
    source=nt.nodes.new("ShaderNodeVertexColor")
    source.layer_name=attr.name
    noise=nt.nodes.new("ShaderNodeTexNoise")
    uv=nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(uv.outputs["Generated"],noise.inputs["Vector"])
    noise.inputs["Scale"].default_value=17
    noise.inputs["Detail"].default_value=1.4
    mod=nt.nodes.new("ShaderNodeMixRGB");mod.blend_type='MULTIPLY';mod.inputs[0].default_value=.44
    nt.links.new(source.outputs["Color"],mod.inputs[1])
    nt.links.new(noise.outputs["Fac"],mod.inputs[2])
    emit=nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Strength"].default_value=.82
    nt.links.new(mod.outputs[0],emit.inputs["Color"])
    nt.links.new(emit.outputs[0],nt.nodes.get("Material Output").inputs["Surface"])
    me.materials.append(material);blade.data=me
    # Machinery just beyond the upper lip is also at the near focus plane.
    # Each subassembly has one grazing-light face and a much darker flank.
    b=sr.kit._B()
    steel=_emission("l6_blurred_steel",(.072,.100,.122))
    warm=_emission("l6_blurred_flange",(.11,.085,.046))
    side=_emission("l6_blurred_shadow",(.021,.032,.029))
    for u,lower,width,tilt in [(355,101,106,-8),(536,147,70,7),(689,181,114,-9),
                                (816,223,57,5),(946,264,102,-12)]:
        b.box((width*scale,38*scale,7*scale),(u*scale,(lower+26)*scale,6*scale),
              r=(0,0,tilt),m=side,bevel=3*scale)
        b.box((width*.79*scale,11*scale,5*scale),(u*scale,(lower+18)*scale,11*scale),
              r=(0,0,tilt),m=warm if u in (355,816) else steel,bevel=2*scale)
    above=b.finish("Machinery behind near spar lip")
    above.parent=rig
    above.visible_shadow=False
    _visibility(above,2606,2609)


def _windows():
    hull=bpy.data.objects["end_hull"]
    for slot in hull.material_slots:
        if slot.material and slot.material.name.startswith("l6_endhull_win"):
            slot.material=_emission("l6_old_window_inset",(.001,.0015,.001))
        elif slot.material and slot.material.name.startswith("l6_endhull"):
            nt=slot.material.node_tree
            bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
            light=nt.nodes.new("ShaderNodeTexNoise")
            coords=nt.nodes.new("ShaderNodeTexCoord")
            nt.links.new(coords.outputs["Object"],light.inputs["Vector"])
            light.inputs["Scale"].default_value=.37
            light.inputs["Detail"].default_value=3.2
            light.label="Uneven reflected station light"
            tones=nt.nodes.new("ShaderNodeValToRGB")
            tones.color_ramp.elements[0].position=.30
            tones.color_ramp.elements[0].color=(.002,.004,.008,1)
            tones.color_ramp.elements[1].position=.71
            tones.color_ramp.elements[1].color=(.011,.022,.033,1)
            nt.links.new(light.outputs["Fac"],tones.inputs[0])
            nt.links.new(tones.outputs[0],bs.inputs["Emission Color"])
            bs.inputs["Emission Strength"].default_value=.86
    b=sr.kit._B()
    rng=random.Random(61)
    black=_emission("l6_window_seal",(.002,.003,.004))
    rim=_emission("l6_window_coping",(.019,.030,.041))
    metal=_emission("l6_dark_skin",(.010,.018,.026))
    amber=[_emission("l6_amber_"+str(i),c) for i,c in enumerate(
           [(.065,.026,.004),(.039,.017,.003),(.084,.035,.005),(.031,.015,.003)])]
    # Cassette below the upper sill slopes downward in the image, opposite to
    # the traced high edge. Its lower rim overhangs the dark wall on the left.
    r=(0,0,-11)
    b.box((24,1.75,.30),(9.8,-5.18,.93),r=r,m=metal,bevel=.11)
    b.box((22,.28,.36),(9.5,-4.36,1.01),r=r,m=rim,bevel=.08)
    b.box((21,.26,.32),(9.4,-5.85,1.02),r=r,m=rim,bevel=.05)
    x=-1.04
    for width in [1.55,.82,1.92,2.65,.97,1.47,.43]:
        cx=x+width/2
        cy=-3.32-.192*cx
        b.box((width,.63,.11),(cx,cy,1.15),r=r,m=black)
        b.box((width*.91,.46,.13),(cx,cy+.025,1.22),r=r,m=rng.choice(amber),bevel=.035)
        x+=width+rng.uniform(.09,.27)
    for cx,height in [(23.0,4.4),(25.4,5.7),(27.5,6.2),(29.0,6.4)]:
        b.box((.70,height,.24),(cx,-3-height*.36,.84),r=(0,0,-5),m=metal,bevel=.09)
        b.box((.16,height*.92,.17),(cx-.17,-3-height*.36,1.02),r=(0,0,-5),m=rim)
    catch=_emission("l6_hull_recess_glint",(.084,.106,.112))
    b.box((.24,1.36,.14),(23.2,-2.98,1.12),r=(0,0,-17),m=catch,bevel=.055)
    obj=b.finish("Angled recessed window cassette")
    obj.parent=hull.parent
    obj.visible_shadow=False
    _visibility(obj,2596,2609)


def build_atmosphere(scene, cam, rig):
    _service_heads(rig)
    _volumes(rig)
    _blade()
    _windows()
