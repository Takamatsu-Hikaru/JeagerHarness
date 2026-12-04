"""Place the cargo-module end and the EVA service sled on both sides of the cut.

Set registration uses three tracked regions because the rig, bulkhead and module
move at different speeds. The active camera in each shot retains its original keys.
"""
import json
import math
from pathlib import Path
import bpy
from mathutils import Matrix, Vector, Euler
import sr
from transfer_hardware import fairing, wall_equipment, gallery

HERE = Path(__file__).resolve().parent
L5 = HERE.parent / "l5_eva"
TRACKS = {name:{int(f):row for f,row in keys.items()} for name,keys in
          json.loads((HERE/"stitch_tracks.json").read_text()).items()}
F5, F6 = (35.71*1280/36, 31.04*1280/36)
# L5's last sled sole is 75.21 solve units from the lens, about 11 in the L6 solve.
SCALE = 0.146

def empty(name,parent=None):
    o=bpy.data.objects.new(name,None)
    bpy.context.scene.collection.objects.link(o)
    o.parent=parent
    return o

def camera_matrix(key):
    t=Matrix.Translation(Vector(key["loc"]))
    return t @ Euler(tuple(math.radians(v) for v in key["rot"])).to_matrix().to_4x4()

def linear(ob):
    for fc in sr.util.fcurves_of(ob):
        for pt in fc.keyframe_points:
            pt.interpolation='LINEAR'

def visible_from(ob, f):
    for key,h in ((2310,True),(f,False)):
        ob.hide_render=h
        ob.keyframe_insert("hide_render",frame=key)

def shaded_equipment(ob,amount):
    for slot in ob.material_slots:
        if not slot.material or not slot.material.use_nodes: continue
        mat=slot.material.copy()
        slot.link='OBJECT';slot.material=mat
        nt=mat.node_tree
        bs=next((n for n in nt.nodes if n.type=='BSDF_PRINCIPLED'),None)
        if bs is None: continue
        base=bs.inputs['Base Color']
        mix=nt.nodes.new('ShaderNodeMixRGB')
        mix.blend_type='MULTIPLY';mix.inputs[0].default_value=1
        if base.is_linked: nt.links.new(base.links[0].from_socket,mix.inputs[1])
        else: mix.inputs[1].default_value=base.default_value
        mix.inputs[2].default_value=(amount,amount,amount,1)
        nt.links.new(mix.outputs[0],base)

def camera_transfer(parent, target_cam, track, ref, depth, scale, f_in, f_out):
    """Parent maps source camera coordinates to the active camera's physical units."""
    start=track[ref]
    correction=empty(parent.name+" | sensor conversion",parent)
    correction.scale=(f_in/f_out,f_in/f_out,1)
    pivot=Vector(((start[0]-640)*depth/f_in,(282-start[1])*depth/f_in,-depth))
    correction.location=tuple(-a*b for a,b in zip(pivot,correction.scale))
    for f,(x,y,zoom,angle) in sorted(track.items()):
        d=depth*scale/zoom
        parent.location=((x-640)*d/f_out,(282-y)*d/f_out,-d)
        parent.rotation_euler.z=-angle
        parent.scale=(scale,)*3
        for prop in ('location','rotation_euler','scale'):
            parent.keyframe_insert(prop,frame=f)
    linear(parent)
    return correction

def suit_surface(ob,late):
    # Keep the baked folds and original visor colour. Replace only the fabric albedo
    # from the cuffs to the neck, and retain the single traced red thigh stripe.
    slot=ob.material_slots[0]
    m=slot.material.copy()
    slot.link='OBJECT';slot.material=m
    nt=m.node_tree
    bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    old=bs.inputs["Base Color"].links[0].from_socket
    co=nt.nodes.new('ShaderNodeTexCoord')
    sep=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(co.outputs['Generated'],sep.inputs[0])
    mask=nt.nodes.new('ShaderNodeValToRGB')
    mask.color_ramp.interpolation='CONSTANT'
    shades=[(0,(.085,.092,.095)),(.115,(.49,.52,.50)),(.374,(.29,.032,.021)),
            (.390,(.49,.52,.50)),(.56,(.44,.47,.45)),(.82,(.34,.37,.37)),(.87,(.17,.19,.19))]
    for i,(h,c) in enumerate(shades):
        ramp=mask.color_ramp
        el=ramp.elements[0] if i==0 else ramp.elements.new(h)
        el.color=(*c,1)
    nt.links.new(sep.outputs['Z'],mask.inputs[0])
    mix=nt.nodes.new('ShaderNodeMixRGB')
    nt.links.new(old,mix.inputs[1]);nt.links.new(mask.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],bs.inputs["Base Color"])
    nt.links.new(mask.outputs[0],bs.inputs["Emission Color"])
    for normal in [n for n in nt.nodes if n.type=='NORMAL_MAP']:
        strength=normal.inputs["Strength"]
        if late: strength.keyframe_insert("default_value",frame=2438)
        strength.default_value=.35
        strength.keyframe_insert("default_value",frame=2456)
    for f,factor,emission in ([(2438,0,0),(2456,1,.061)] if late else [(2475,1,.061)]):
        mix.inputs[0].default_value=factor;mix.inputs[0].keyframe_insert('default_value',frame=f)
        bs.inputs['Emission Strength'].default_value=emission
        bs.inputs['Emission Strength'].keyframe_insert('default_value',frame=f)

def l5_tail(sc,cam):
    source=sr.asset.load("cargo_module","Shared cargo transfer module")
    gallery(source)
    # Independent passing vehicles are animated later in L6.
    for ob in source.children:
        if any(x in ob.name for x in ("cm_ueg_car","cm_cargo_cube","Text","label")):
            ob.hide_render=True
        else:
            visible_from(ob,2455)
    track=TRACKS['module']
    k=json.loads((HERE/'sfm/keys_0.json').read_text())[0]
    fr=json.loads((HERE/'sfm/frame.json').read_text())
    R=Matrix([fr[x] for x in ("x_axis","y_axis","z_axis")]).transposed().to_4x4()
    R.translation=Vector(fr['origin'])
    before=camera_matrix(k).inverted()@R
    parent=empty("Shared module | approach",cam)
    correction=camera_transfer(parent,cam,track,2475,28,1/.091,F6,F5)
    source.parent=correction;source.matrix_basis=before
    op=next(o for o in sc.objects if o.name.startswith("Operator follow | operator"))
    suit_surface(op,True)
    carriage=next(o for o in sc.objects if o.name.startswith("Operator follow | sled"))
    fairing(carriage,True)
    wall=next(o for o in sc.objects if o.name.startswith("exit service bulkhead"))
    wall_equipment(wall)
    exposure=sc.node_tree.nodes["exposure"].inputs["Exposure"]
    for frame,value in ((2440,-.18),(2460,-.58),(2474,-.85)):
        exposure.default_value=value
        exposure.keyframe_insert("default_value",frame=frame)
    # The module first rises from behind the independent foreground shield.
    for f,drop in ((2448,205),(2453,123),(2458,28),(2462,0)):
        parent.delta_location.y=-drop*28/F5/SCALE
        parent.keyframe_insert("delta_location",frame=f)
    # The original chamfered cart covers the approach before its lip crosses
    # the frame. The same foreground cart remains mounted over the module end.
    return source

def l6_open(sc,cam):
    keys=json.loads((L5/'cam_dense.json').read_text())
    source_view=camera_matrix(keys[-1]).inverted()
    wanted=("Operator follow |", "exit service bulkhead", "exit service strip reflector",
            "equipment case inspection light", "upper soffit and its framed",
            "near independent shield")
    path=sr.asset.path_of('eva_rig')
    with bpy.data.libraries.load(path,link=False) as (src,dst):
        dst.objects=[n for n in src.objects if n.startswith(wanted)]
    # Evaluate all source parents at their final pose before baking the frame change.
    source_objects=dst.objects
    deps=set(source_objects)
    for ob in source_objects:
        p=ob.parent
        while p:
            deps.add(p);p=p.parent
    for ob in deps:
        sc.collection.objects.link(ob)
    sc.frame_set(2474)
    matrices={o:o.matrix_world.copy() for o in source_objects}
    groups={}
    for tag,depth,src_track in (('sled',75,TRACKS['sled']),('wall',312,TRACKS['wall']),
                                ('lip',197,{}),('soffit',250,{})):
        if tag=='lip':
            # End shield: the same local end plane as the structural module.
            # Sample the projected motion of its lip at the known module depth.
            import camlib as cl
            pt=cl.unproject(2475,(520,320),28)
            z0=cl.project(2475,pt)[1][0]
            src_track={2474:[520,325,1,0]}
            for f in range(2475,2503):
                xy,z=cl.project(f,pt)
                src_track[f]=[*xy[0],z0/z[0],0]
        if tag=='soffit':
            src_track=dict(TRACKS['wall'])
        if tag in ('wall','soffit'):
            # The cabinet moves off the top right. After 2480 the foreground
            # wrist occludes the tracked corners; follow the exposed tank rim.
            src_track={f:v for f,v in src_track.items() if f<=2479}
            src_track.update({2483:[638,58,.94,-.04],2487:[861,-52,.86,-.055],
                              2492:[1180,-203,.76,-.08],2498:[1720,-480,.61,-.09]})
        if tag=='sled':
            src_track=dict(src_track)
            src_track.update({2492:[-145,562,.80,.20],2496:[-680,655,.65,.24],
                              2500:[-1300,750,.55,.25]})
        parent=empty("Shared EVA | "+tag,cam)
        scale={'sled':SCALE,'wall':.095,'lip':.105,'soffit':SCALE}[tag]
        groups[tag]=camera_transfer(parent,cam,src_track,2474,depth,scale,F5,F6)
        if tag=='sled':
            for f,yaw in ((2474,0),(2477,3),(2481,19),(2487,66),(2494,90)):
                parent.rotation_euler.y=math.radians(yaw)
                parent.keyframe_insert('rotation_euler',index=1,frame=f)
    for ob in source_objects:
        tag='sled' if ob.name.startswith("Operator follow") else ('wall' if ob.name.startswith(("exit service","equipment case"))
            else ('lip' if ob.name.startswith("near independent") else 'soffit'))
        ob.parent=groups[tag];ob.matrix_parent_inverse=Matrix.Identity(4)
        ob.matrix_basis=source_view@matrices[ob]
        if ob.animation_data: ob.animation_data_clear()
        if ob.type == 'LIGHT':
            ob.data.energy *= .095**2
            ob.data.cutoff_distance *= .095
        if ob.name.startswith("Operator follow | operator"): suit_surface(ob,False)
        elif ob.name.startswith("Operator follow |"):
            shaded_equipment(ob,.19 if 'manipulator' in ob.name else .55)
        if ob.name.startswith("Operator follow | sled"): fairing(ob,False)
        if ob.name.startswith("exit service bulkhead"):
            supplement=wall_equipment(ob)
            supplement.hide_render=False;supplement.keyframe_insert('hide_render',frame=2497)
            supplement.hide_render=True;supplement.keyframe_insert('hide_render',frame=2498)
        # Once out of shot the passing foreground is culled. The end shield goes
        # behind the module as the lens crests the roof.
        end={'sled':2501,'wall':2499,'soffit':2491,'lip':2492}[tag]
        ob.hide_render=False;ob.keyframe_insert('hide_render',frame=end-1)
        ob.hide_render=True;ob.keyframe_insert('hide_render',frame=end)
    for ob in deps-set(source_objects):
        sc.collection.objects.unlink(ob)
    sc.frame_set(2475)
    return source_objects

def handoff_lights(sc,cam):
    """Carry the EVA set's grazing key to the next scene and leave it as the roof rolls into sun."""
    keys={k['f']:k for k in json.loads((L5/'cam_dense.json').read_text())}
    cv=Matrix.Diagonal(Vector((1,-1,-1)))
    eva_key=camera_matrix(keys[2380]).to_3x3()@cv@Vector((-.64,-.85,-.96))
    eva_cam=camera_matrix(keys[2474]).to_3x3()
    sc.frame_set(2475)
    six_cam=cam.matrix_world.to_3x3()
    directions={'look_sun':-eva_key,
                'look_bounce':eva_key.normalized()+Vector((0,0,.3))}
    for name,vec in directions.items():
        sun=sc.objects[name]
        usual=sun.rotation_quaternion.copy()
        aligned=(six_cam@eva_cam.transposed()@vec).to_track_quat('-Z','Y')
        aligned.make_compatible(usual)
        for f,q in ((2475,aligned),(2481,aligned),(2496,usual)):
            sun.rotation_quaternion=q;sun.keyframe_insert("rotation_quaternion",frame=f)

