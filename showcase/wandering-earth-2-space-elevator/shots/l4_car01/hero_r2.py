"""Shot-local SEV-01 conversion of the upgraded shared car, in fitted model-0 coordinates."""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
import bmesh
import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
POSE = ((2.412, -10.758, -1.109), (1.088, -0.603, 1.226), (.991, 1.728, .926))
GUIDE_RADIUS = 0.86
PAD_WIDTH, PAD_LENGTH, PAD_THICKNESS = 25.0, 36.5, 2.55
OPEN_START, OPEN_END = 2208, 2221
# Centred on the transverse well, the two paired leaves fold face to face.
HATCH_Y, HATCH_SPAN, HATCH_WIDTH = -11.35, 13.1, 23.25
GLARE_KEYS = [(2228, 0), (2232, 12000), (2236, 120000), (2240, 125000),
              (2246, 88000), (2252, 42000), (2258, 0)]
FONT = r"C:\Windows\Fonts\bahnschrift.ttf"
INK = None


def empty(name, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    o.empty_display_size = .25
    return o


def stock(name):
    return bpy.data.materials[name]


def wear(name, rgb, rough, metallic, bump=0):
    """Low contrast undercoat with irregular paint pitting and fine roughness."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    tree = m.node_tree
    b = tree.nodes.get('Principled BSDF')
    tc = tree.nodes.new('ShaderNodeTexCoord')
    noise = tree.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 1.8
    noise.inputs['Detail'].default_value = 4.5
    tree.links.new(tc.outputs['Object'], noise.inputs[0])
    tone = tree.nodes.new('ShaderNodeValToRGB')
    for e, fac, p in zip(tone.color_ramp.elements, (.62, 1.22), (.17, .82)):
        e.position = p
        e.color = tuple(v*fac for v in rgb) + (1,)
    tree.links.new(noise.outputs['Fac'], tone.inputs[0])
    tree.links.new(tone.outputs[0], b.inputs['Base Color'])
    r = tree.nodes.new('ShaderNodeMapRange')
    r.inputs['To Min'].default_value = max(.05,rough-.11)
    r.inputs['To Max'].default_value = rough+.13
    tree.links.new(noise.outputs['Fac'],r.inputs[0])
    tree.links.new(r.outputs[0],b.inputs['Roughness'])
    b.inputs['Metallic'].default_value = metallic
    if bump:
        fine = tree.nodes.new('ShaderNodeTexNoise')
        fine.inputs['Scale'].default_value=3.8
        fine.inputs['Detail'].default_value=3.0
        tree.links.new(tc.outputs['Object'],fine.inputs[0])
        relief = tree.nodes.new('ShaderNodeBump')
        relief.inputs['Distance'].default_value=bump
        relief.inputs['Strength'].default_value=.38
        tree.links.new(fine.outputs['Fac'],relief.inputs['Height'])
        tree.links.new(relief.outputs[0],b.inputs['Normal'])
    return m


def box(name,size,loc,material,bevel=.035,parent=None):
    o=sr.geo.box(name,size,loc=loc,mat=material,bevel=bevel)
    o.parent=parent
    return o


def glyph(text,h,loc,rot,material,parent=None,stretch=1):
    o=sr.geo.label(text,h,loc=loc,rot=rot,font=FONT,mat=material,extrude=.006)
    o.scale.x=stretch
    o.parent=parent
    return o


def remove_plate_numbers(ob, side):
    # Keep the shared raised wing emblem, border, fine print and hazard strip.
    ob.data=ob.data.copy()
    mesh=bmesh.new()
    mesh.from_mesh(ob.data)
    discard=[]
    for face in mesh.faces:
        p=ob.matrix_local @ face.calc_center_median()
        x,z=side*p.x,p.z-.95+.25
        if (11.25<x<15.95 and 1.44<z<2.55) or (-6.5<x<-3.5 and 1.99<z<2.83):
            discard.append(face)
    bmesh.ops.delete(mesh,geom=discard,context='FACES')
    mesh.to_mesh(ob.data)
    mesh.free()


def update_hull(root,fit):
    bpy.context.view_layer.update()
    inv=root.matrix_world.inverted()
    named={o.name.split('.')[0]:o for o in root.children_recursive}
    muted={'car_belly':wear('01 worn keel',(.043,.046,.044),.59,.18),
           'car_grey':wear('01 sleeve iron',(.098,.110,.102),.31,.52),
           'car_pod_white':wear('01 worn enamel',(.66,.66,.60),.40,.10),
           'car_pod_base':wear('01 basal skirt',(.056,.057,.054),.49,.34),
           'car_under_grey':wear('01 underframe',(.062,.066,.064),.51,.35),
           'car_under_light':wear('01 keel fittings',(.121,.13,.12),.44,.47)}
    for ob in named.values():
        name=ob.name.split('.')[0]
        if name.startswith(('roof_pad','roof_hatches','upper_band_markings','pod_markings','belly_markings',
                            'hull_shoulder','shoulder_vents','roof_skylight')):
            ob.hide_render=True
            ob.hide_viewport=True
        if ob.type=='MESH':
            for slot in ob.material_slots:
                if slot.material and slot.material.name in muted:
                    new=muted[slot.material.name]
                    slot.link='OBJECT'
                    slot.material=new
    for tag,sx,sy in [('A',1,1),('B',-1,1),('C',-1,-1),('D',1,-1)]:
        # The four sockets are triangulated independently. The pod, marking,
        # booster pair and diagnostic guide move together.
        socket=Vector(fit[tag])
        guide=named['guide_'+tag]
        d=inv@socket-guide.location
        for name in ('pod_'+tag,'guide_'+tag,'booster_'+tag+'1','booster_'+tag+'2'):
            if name in named:
                named[name].location+=d
        loc=Vector((sx*36.8,sy*17.27,8.25))+d
        if tag=='A':
            measured=inv@Vector(fit['pod_mark'])
            loc.x=measured.x
            loc.z=measured.z
        ob=sr.geo.label('01',2.20,loc=loc,rot=(90,0,180 if sy>0 else 0),
                        mat=INK,font=r'C:\Windows\Fonts\arialbd.ttf',extrude=.006)
        ob.parent=root
        ob.scale.x=1.1
        if tag=='A':
            sr.proj.anchor('pod.number',ob)
        box('01 numeral dash '+tag,(1.35,.04,.26),
            loc+Vector((sx*.8,sy*.015,2.05)),INK,.025,root)
        sr.proj.anchor('sleeve.'+tag,guide)
    for s,tag in ((1,'py'),(-1,'ny')):
        remove_plate_numbers(named['plate_markings_'+tag],s)
        side_rot=(90,0,180 if s>0 else 0)
        glyph('SEV-01',.76,(s*13.6,s*15.22,2.70),side_rot,INK,root,1.05)
        glyph('01',.55,(-s*4.9,s*15.28,3.10),side_rot,INK,root)
        top_rot=(90-math.degrees(math.atan(.60)),0,180 if s>0 else 0)
        glyph('01',1.15,(-s*15.0,s*15.05,10.0),top_rot,INK,root,1.3)
        glyph('UEG',.97,(s*14.8,s*15.09,9.95),top_rot,INK,root,1.38)
        # Side numbers on -Y face are seen in the overhead pass.
    bpy.context.view_layer.update()
    for tag,sx,sy in [('A',1,1),('B',-1,1),('C',-1,-1),('D',1,-1)]:
        pod=named['pod_'+tag]
        # The upgraded shared car separates the sleeve, forged strut, fan,
        # clevis and face panel under the casting. Preserve their attachment
        # through the same camera-facing profile as the parent mesh.
        for piece in [pod,*pod.children]:
            if piece.type=='MESH':
                profile_pod(piece,named['guide_'+tag],sx,sy)
    return named


def profile_pod(ob,guide,sx,sy):
    """Round/shorten the upper housing; keep the traced guide crown in place."""
    ob.data=ob.data.copy()
    # Round the exposed long edges of the cast enamel housing. The joined
    # template also contains hydraulics and stencils, left sharp by this mask.
    bm=bmesh.new()
    bm.from_mesh(ob.data)
    bm.normal_update()
    indices={i for i,m in enumerate(ob.data.materials) if m and m.name.startswith('car_pod_white')}
    rim=[e for e in bm.edges if len(e.link_faces)==2 and e.calc_length()>2.3
         and all(f.material_index in indices for f in e.link_faces)
         and e.calc_face_angle(0)>.53]
    if rim:
        bmesh.ops.bevel(bm,geom=rim,offset=.36,segments=4,profile=.53,
                        affect='EDGES',clamp_overlap=True)
    bm.to_mesh(ob.data)
    bm.free()
    basis=guide.parent.matrix_world.inverted() @ ob.matrix_world
    inv=basis.inverted()
    socket=guide.location
    # The reference's pod head falls towards the car like an inclined brow.
    # Preserve the guide crowns, centre of the number and lower capsule slot.
    for v in ob.data.vertices:
        p=basis@v.co
        h=p.z-socket.z+9
        top_weight=max(0.,min(1.,(h+4)/4))*max(0.,min(1.,(5-h)/3))
        offset=sx*(p.x-socket.x)-9.6
        p.z+=offset*.17*top_weight
        v.co=inv@p
    shape=ob.shape_key_add(name='Source')
    overhead=ob.shape_key_add(name='Roof pass profile')
    basis=guide.parent.matrix_world.inverted() @ ob.matrix_world
    inv=basis.inverted()
    socket=guide.location
    # Below the lip the built-in pod's full Y-depth produces a bright rectangular
    # underside. Narrow that footprint towards the face at the camera side.
    for i,v in enumerate(shape.data):
        p=basis@v.co
        dx,dy=p.x-socket.x,p.y-socket.y
        ztop=socket.z-9.
        # Pod skin and top equipment narrow towards the flange. The upper half
        # of the collar remains at the fixed, triangulated crown height.
        pivot=min(1.,max(0.,(p.z-ztop+.55)/1.8))
        compact_x=.59 if sx*dx>0 else .83
        compact_y=.70
        target=p.copy()
        target.x=socket.x+dx*(compact_x*(1-pivot)+.80*pivot)
        target.y=socket.y+dy*(compact_y*(1-pivot)+.49*pivot)
        # Crown of the fairing stands higher at the socket and falls away
        # towards the outer skin, leaving a short visible guide sleeve.
        distance=min(1.,((dx/12.)**2+(dy/6.)**2)**.5)
        above=max(0.,min(1.,(p.z-ztop+4)/4))
        crown=max(0.,min(1.,(socket.z-p.z)/6.))
        target.z+=above*crown*(3.4-1.9*distance)
        overhead.data[i].co=inv@target
    for f,val in ((2130,1),(2260,1),(2278,0),(2309,0)):
        overhead.value=val
        overhead.keyframe_insert('value',frame=f)


def guide_cables(fit,parent):
    metal=wear('01 polished cable',(.27,.32,.30),.21,.70)
    for tag in 'ABCD':
        p=Vector(fit[tag])
        axis=Vector((.008,.008,1)).normalized()
        cable=sr.geo.tube('01 guide cable '+tag,p-axis*1600,p+axis*1600,
                          GUIDE_RADIUS,verts=20,mat=metal)
        cable.parent=parent


def leaf_marking(panel, sign, index, depth, deck_paint):
    """Cut the printed digit at the fold so the lettering flexes with both leaves."""
    width=HATCH_WIDTH*.25
    letter_x=-sign*(HATCH_WIDTH*.25+1.5)
    label=glyph('0' if sign==-1 else '1',8.4,
                (letter_x+sign*index*width,0,depth),(0,0,0),deck_paint,panel,1.24)
    # The plate centre is half a leaf in from the hinge.
    be=bmesh.new()
    be.from_mesh(label.data)
    for edge, normal in ((0,-sign),(width,sign)):
        plane=(-sign*edge-label.location.x)/label.scale.x
        # Keep the interval between 0 and -sign*width in hinge coordinates.
        bmesh.ops.bisect_plane(be,geom=list(be.verts)+list(be.edges)+list(be.faces),
            dist=.0001,plane_co=(plane,0,0),plane_no=(normal,0,0),clear_inner=True)
    be.to_mesh(label.data)
    be.free()



def wedge(name, top, base_z, material, parent):
    verts=top+[(x,y,base_z) for x,y,z in top]
    n=len(top)
    faces=[tuple(range(n)),tuple(reversed(range(n,2*n)))]
    faces += [(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)]
    me=bpy.data.meshes.new(name)
    me.from_pydata(verts,[],faces)
    me.update()
    ob=bpy.data.objects.new(name,me)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent=parent
    ob.data.materials.append(material)
    bevel=ob.modifiers.new('Worn edge radius','BEVEL')
    bevel.width=.13
    bevel.segments=2
    return ob


def surround(fit,parent):
    p=Vector(fit['near0'])
    x0,x1=p.x,p.x+PAD_WIDTH
    y0,y1=p.y,p.y+PAD_LENGTH
    z=p.z
    ivory=wear('01 shoulder enamel',(.42,.45,.41),.43,.11)
    graphite=wear('01 sloping graphite shoulder',(.060,.070,.067),.39,.36)
    skirt=wear('01 front painted skirt',(.135,.152,.148),.50,.18)
    slot=wear('01 cowl recess',(.018,.024,.023),.41,.43)
    for sy,inside,outside in ((-1,y0,-37.8),(1,y1,15.3)):
        # A continuous skirt meets the lip. Its steep face is visible from
        # either broadside of the car, ahead of the window band.
        wedge('01 sloped valance',[(x0,inside,z-.60),(x1,inside,z-.60),
              (x1-.8,outside,7.2),(x0+.8,outside,7.2)],6.9,skirt,parent)
        for offset in (-2.6,2.6):
            x=(x0+x1)/2+offset
            y=inside+.42*(outside-inside)
            zz=z-.60+.42*(7.2-z+.60)+.045
            b=box('01 valance vent',(4.65,.85,.11),(x,y,zz),slot,.09,parent)
            b.rotation_euler.x=math.atan2((7.2-z+.60),abs(outside-inside))*sy
    for sx,x in [(-1,x0),(1,x1)]:
        # Long shoulders sit flush with the fixed graphite roof plates;
        # broad inner cowl and a narrow white structural rail above it.
        inner=x+.10*sx
        outer=x+sx*7.0
        # A cutout in the outer side of the cowl is open between its two
        # mounting feet. The white end returns are visible from below.
        for end,inner_y in [(y0-1.7,y0+2.5),(y1+1.5,y1-2.55)]:
            sense=1 if inner_y>end else -1
            top=[(inner,end+.35*sense,z-.08),(inner,inner_y,z-.08),
                 (outer-.45*sx,inner_y,z+.16),(outer,inner_y-.7*sense,z+.11),
                 (outer-.25*sx,end+1.1*sense,z-.14),(outer-1.8*sx,end,z-.18)]
            wedge('01 shoulder return',top,z-2.2,ivory,parent)
            foot=box('01 cowl return support',(2.4,1.6,4.8),
                     (outer-1.8*sx,end+1.5*sense,z-3),ivory,.44,parent)
            foot.rotation_euler.y=-sx*.18
        strip_outer=outer-2.35*sx
        wedge('01 recessed cowl sill',[(inner,y0+2.15,z-.8),(inner,y1-2.2,z-.82),
              (strip_outer,y1-2.2,z-.15),(strip_outer,y0+2.15,z-.12)],
              z-1.45,graphite,parent)
        box('01 cowl shadowed back',(0.48,y1-y0-5.6,2.9),
            (outer-3.05*sx,(y0+y1)/2,z-2.95),slot,.19,parent)
        for a,b in [(y0+2.3,-13),(-12.75,y1-2.3)]:
            wedge('01 raised graphite cowl',[
                (inner+.55*sx,a,z+.08),(inner+.55*sx,b,z+.08),
                (outer-2.45*sx,b,z+.05),(outer-2.45*sx,a,z+.07)],
                z-.82,graphite,parent)
        for y in (y0-.7,y1+.1):
            box('01 cowl latch',(1.5,.85,.20),(outer-2*sx,y,z+.54),slot,.09,parent)


def underslung(fit,parent):
    steel=wear('01 telescoping ram',(.27,.31,.30),.26,.68)
    mech=wear('01 ram housing',(.055,.064,.061),.35,.45)
    for tag in 'ABCD':
        pos=Vector(fit[tag]);sx=1 if tag in 'AD' else -1
        p=Vector((pos.x+sx*4.5,pos.y+1.4,-5.35))
        can=sr.geo.cyl('01 underslung ram barrel',1.53,8.9,loc=p+Vector((0,0,-4.0)),mat=mech,bevel=.16)
        rod=sr.geo.cyl('01 underslung ram piston',.81,8.1,loc=p+Vector((0,0,-10.6)),mat=steel,bevel=.10)
        collar=sr.geo.ring('01 ram collar',1.52,.12,loc=p+Vector((0,0,-8.3)),mat=steel)
        brace=sr.geo.tube('01 lower diagonal brace',p+Vector((0,0,-5.5)),
                          p+Vector((sx*6,0,.7)),.19,mat=steel)
        for ob in (can,rod,collar,brace):
            ob.parent=parent


def pit_deck(material):
    tree=material.node_tree
    bsdf=tree.nodes.get('Principled BSDF')
    tc=next(n for n in tree.nodes if n.type=='TEX_COORD')
    old_bump=next(n for n in tree.nodes if n.type=='BUMP')
    # The reflected strip in the film breaks into pooled, scoured patches.
    # Broad changes in normal and microfacet roughness preserve the footprint
    # of the real roof light while breaking up its otherwise smooth silhouette.
    stretch=tree.nodes.new('ShaderNodeVectorMath')
    stretch.operation='MULTIPLY'
    stretch.inputs[1].default_value=(.68,1.55,1.)
    tree.links.new(tc.outputs['Object'],stretch.inputs[0])
    pools=tree.nodes.new('ShaderNodeTexNoise')
    pools.inputs['Scale'].default_value=.93
    pools.inputs['Detail'].default_value=4.1
    pools.inputs['Distortion'].default_value=.48
    tree.links.new(stretch.outputs[0],pools.inputs[0])
    rough=tree.nodes.new('ShaderNodeValToRGB')
    for e,pos,v in zip(rough.color_ramp.elements,(.30,.73),(.235,.54)):
        e.position=pos
        e.color=(v,v,v,1)
    rough.color_ramp.interpolation='EASE'
    tree.links.new(pools.outputs['Fac'],rough.inputs[0])
    tree.links.new(rough.outputs[0],bsdf.inputs['Roughness'])
    ripple=tree.nodes.new('ShaderNodeBump')
    ripple.inputs['Strength'].default_value=.33
    ripple.inputs['Distance'].default_value=.15
    tree.links.new(pools.outputs['Fac'],ripple.inputs['Height'])
    tree.links.new(ripple.outputs[0],old_bump.inputs['Normal'])


def build_hatch(fit,parent):
    p0=Vector(fit['near0'])
    cx=p0.x+PAD_WIDTH*.5
    cy=p0.y+PAD_LENGTH*.5
    z=p0.z
    roof=wear('01 pitted graphite pad',(.043,.05,.049),.25,.58,.090)
    pit_deck(roof)
    dark=wear('01 well walls',(.035,.043,.040),.48,.43)
    edge=wear('01 rubbed edge',(.16,.18,.17),.31,.64)
    paint=sr.mat.paint('01 weathered roof stencil',(.45,.47,.42),rough=.48,wear=.55)
    front=HATCH_Y-HATCH_SPAN/2
    back=HATCH_Y+HATCH_SPAN/2
    for name,lo,hi in [('near',p0.y,front),('far',back,p0.y+PAD_LENGTH)]:
        box('01 '+name+' pad plate',(PAD_WIDTH,hi-lo,PAD_THICKNESS),
            (cx,(hi+lo)/2,z-PAD_THICKNESS/2),roof,.16,parent)
    for sx in (-1,1):
        strip=(PAD_WIDTH-HATCH_WIDTH)*.5
        box('01 side rail', (strip,HATCH_SPAN,PAD_THICKNESS),
            (cx+sx*(HATCH_WIDTH/2+strip/2),HATCH_Y,z-PAD_THICKNESS/2),roof,.07,parent)
    # The shoulder blocks lie under the 01 pad. A raised well places the machinery
    # above the shared hull's top and leaves the front and rear lips proud of it.
    box('01 recessed well',(HATCH_WIDTH,HATCH_SPAN,.48),(cx,HATCH_Y,z-2.35),dark,.05,parent)
    for i in range(5):
        x=cx+(i-2)*4.05
        b=sr.kit.hull_block((2.85,10.6,.48),seed=91+i,markings=False,
            name='01 channel cassette',loc=(x,HATCH_Y,z-1.93),dirty=True)
        for slot in b.material_slots:
            if slot.material and 'hull' in slot.material.name.lower(): slot.material=dark
        b.parent=parent
        for offset in (-1.40,1.40):
            box('01 guide rail',(.11,12.5,.29),(x+offset,HATCH_Y,z-1.69),edge,.02,parent)
    glyph('UEG',2.45,(cx+3.2,back+3.35,z+.02),(0,0,0),paint,parent,1.18)
    # The white wing insignia remains on the fixed front plate.
    for s in (-1,1):
        for row in range(3):
            ln=2.1-row*.40
            box('01 wing stencil',(ln,.18,.025),
                (cx+s*(.74+ln/2),front-4.7-row*.34,z+.017),paint,.04,parent)
    o=sr.geo.cyl('01 insignia disk',.79,.025,loc=(cx,front-4.98,z+.018),mat=paint)
    o.parent=parent
    sr.proj.anchor('pad.corner',p0,parent=parent)
    w=HATCH_WIDTH/4
    for sign in (1,-1):
        # Negative X hinge carries the 0; its positive neighbour carries the 1.
        sx=-sign
        base=empty('01 outer hinge',(cx+sx*HATCH_WIDTH/2,HATCH_Y,z))
        base.parent=parent
        panel2=empty('01 inner hinge',(-sx*w,0,.015))
        panel2.parent=base
        for index,panel in enumerate((base,panel2)):
            box('01 folding door', (w-.08,HATCH_SPAN-.13,.23),(-sx*w/2,0,-.10),
                roof,.075,panel)
            for side in (-1,1):
                box('01 door flange',(w-.15,.14,.17),
                    (-sx*w/2,side*(HATCH_SPAN*.5-.18),-.23),edge,.025,panel)
            leaf_marking(panel,sx,index,.023,paint)
        for frame,ang in ((2208,0),(2211,8),(2215,37),(2219,68),(2223,88)):
            base.rotation_euler.y=math.radians(sx*ang)
            panel2.rotation_euler.y=math.radians(-sx*2*ang)
            base.keyframe_insert('rotation_euler',frame=frame)
            panel2.keyframe_insert('rotation_euler',frame=frame)
    return roof


def coupler(fit,parent):
    root=empty('01 descending coupler')
    root.parent=parent
    a,b=Vector(fit['cross0']),Vector(fit['cross1'])
    mid=(a+b)/2
    case=wear('01 crosshead painted shell',(.14,.16,.145),.38,.38)
    steel=wear('01 crosshead edge',(.29,.32,.30),.31,.60)
    graphite=wear('01 carriage grips',(.041,.046,.043),.41,.40)
    core=sr.kit.hull_block((17.2,4.3,2.72),seed=48,markings=False,
            name='01 shear beam',loc=mid-Vector((0,0,2.48)),dirty=True)
    core.parent=root
    for slot in core.material_slots:
        if slot.material and 'hull' in slot.material.name.lower(): slot.material=case
    for sy in (-1,1):
        box('01 flange',(18.2,.32,.25),mid+Vector((0,sy*2.15,-1.56)),steel,.045,root)
        for j in range(7):
            box('01 crosshead cleat',(.22,.38,1.45),
                mid+Vector(((j-3)*2.5,sy*2.18,-2.58)),graphite,.04,root)
    for sign in (-1,1):
        x=mid.x+sign*8.08
        cheek=[(x-1.1,mid.y-2.58,mid.z-2.90),(x+1.1,mid.y-2.58,mid.z-2.90),
               (x+1.65,mid.y-.45,mid.z-1.78),(x+1.12,mid.y+2.24,mid.z-1.87),
               (x-.90,mid.y+2.28,mid.z-1.91),(x-1.55,mid.y-.25,mid.z-2.31)]
        wedge('01 rounded coupler cheek',cheek,mid.z-3.8,graphite,root)
        brace=sr.geo.tube('01 coupler cheek brace',(x,mid.y-2.35,mid.z-3.22),
                           (mid.x+sign*5.85,mid.y-1.38,mid.z-1.08),.145,mat=steel)
        brace.parent=root
    for tag,p in [('a',a),('b',b)]:
        box('01 sliding shoe',(3.7,3.2,1.07),p-Vector((0,0,.55)),graphite,.14,root)
        box('01 carriage crown',(2.35,2.2,.39),p-Vector((0,0,.19)),steel,.07,root)
        c=box('01 flat hoist strap',(1.06,.78,366),p+Vector((0,0,183)),case,.06,root)
        c.visible_shadow=True
        sr.proj.anchor('coupler.'+tag,p,parent=root)
    for f,h in [(2130,180),(2199,140),(2210,49),(2216,26),(2220,18),(2224,9.85),
                (2228,2.14),(2232,0),(2309,0)]:
        root.location.z=h
        root.keyframe_insert('location',frame=f)


def glare(scene,cam):
    # The apparent source reflected by the roof moves from the near to the far
    # wing as the camera orbits. This real rectangular emitter casts occluder
    # shadows from the raised doors and carriage, and reflects in the pitted steel.
    key=sr.light.area('01 roof reflection',(-64,-2,46),(0,0,14),19,0)
    key.data.shape='RECTANGLE'
    key.data.size=53
    key.data.size_y=36
    receivers=bpy.data.collections.new('01 roof reflection receivers')
    # The car's hard key lights the body. This broad, reflected opening
    # is only seen in the graphite deck coating and its printed markings.
    for ob in scene.objects:
        if ob.type=='MESH' and any(
                slot.material and slot.material.name in
                ('01 pitted graphite pad','01 weathered roof stencil')
                for slot in ob.material_slots):
            receivers.objects.link(ob)
    key.light_linking.receiver_collection=receivers
    key.data.diffuse_factor=.02
    key.data.specular_factor=1
    for f,power in GLARE_KEYS:
        scene.frame_set(f)
        # fixed soft source in the reflected hemisphere, with sweep in the across-car direction
        weight=(f-2236)/10
        target=Vector((-2.,max(-27.,min(8.,-24.+weight*31)),14.68))
        v=cam.matrix_world.translation-target
        v=Vector((-v.x,-v.y,v.z)).normalized()
        key.location=target+v*66
        key.rotation_quaternion=(-v).to_track_quat('-Z','Y')
        key.data.energy=power*1.6
        key.keyframe_insert('location',frame=f)
        key.keyframe_insert('rotation_quaternion',frame=f)
        key.data.keyframe_insert('energy',frame=f)


def build(scene,cam):
    global INK
    fit=json.loads((HERE/'hero_fit.json').read_text())
    loc,rot,scale=POSE
    root=sr.asset.load('car',name='SEV-01',loc=loc,rot=rot,scale=scale)
    INK=wear('01 matte stencil ink',(.005,.006,.005),.78,0)
    INK.node_tree.nodes.get('Principled BSDF').inputs['Specular IOR Level'].default_value=.055
    update_hull(root,fit)
    # Auxiliary structures are authored in triangulated model-0 car metres.
    # They travel with the main asset if it is moved as a group.
    aux=empty('01 car fittings')
    aux.parent=root
    aux.matrix_parent_inverse=root.matrix_world.inverted()
    guide_cables(fit,aux)
    surround(fit,aux)
    build_hatch(fit,aux)
    underslung(fit,aux)
    coupler(fit,aux)
    glare(scene,cam)
    return root


