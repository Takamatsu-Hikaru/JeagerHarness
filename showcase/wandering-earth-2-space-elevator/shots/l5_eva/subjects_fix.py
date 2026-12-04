"""Repair L5 rider travel and articulation in the registered station coordinate frame."""
import json
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

from release_arm import REACH
from small_cases import TRACK
from subject_marks import BENDS, CASES, SUITS

HERE = Path(__file__).resolve().parent
IDENTITY = Matrix.Identity(4)
SCALE_PROPS = {'location', 'rotation_quaternion', 'rotation_euler', 'scale'}


def find(scene, prefix):
    return next(o for o in scene.objects if o.name.startswith(prefix))


def empty(scene, name, parent):
    o = bpy.data.objects.new(name, None)
    scene.collection.objects.link(o)
    o.parent = parent
    o.empty_display_size = .2
    return o


def curves(obj):
    ad = obj.animation_data
    return ad.action.fcurves if ad and ad.action else ()


def remove_tracks(obj, paths):
    # Loaded instance actions may still be shared with the unlinked asset template.
    if obj.animation_data and obj.animation_data.action and obj.animation_data.action.users > 1:
        obj.animation_data.action = obj.animation_data.action.copy()
    channels = curves(obj)
    for fc in list(channels):
        if fc.data_path in paths:
            channels.remove(fc)


def bezier(id_block):
    for fc in curves(id_block):
        for key in fc.keyframe_points:
            key.interpolation = 'BEZIER'
            key.handle_left_type = key.handle_right_type = 'AUTO_CLAMPED'
        fc.update()


def camera_matrix(row):
    m = Euler(tuple(math.radians(r) for r in row['rot'])).to_matrix().to_4x4()
    m.translation = Vector(row['loc'])
    return m


def socket_curves(scene, old_sled, links):
    # Convert captured bearing positions to the sled's local reference frame. At
    # rest all three links share the same frame and simply follow its mounting.
    samples = {}
    for f in sorted({2310, 2370, 2377, 2440, *REACH}):
        scene.frame_set(f)
        local = old_sled.matrix_world.inverted()
        chain = [local @ ob.matrix_world for ob in links]
        samples[f] = ([m.translation for m in chain] + [chain[-1] @ Vector((0,0,1))],
                      [m.to_quaternion() for m in chain],
                      [tuple(ob.scale) for ob in links])
    return samples


def install_arm(scene, sled, links, samples, world_scale):
    controls = [empty(scene, 'EVA arm | ' + name, sled) for name in
                ('shoulder socket', 'elbow pin', 'wrist pin', 'finger tips')]
    for i, control in enumerate(controls):
        for f, (points, _, _) in samples.items():
            control.location = points[i]
            if i:
                control.keyframe_insert('location', frame=f)
        bezier(control)
    for i, ob in enumerate(links):
        # Delta X/Y keys are the existing jaw aperture and housing thickness.
        remove_tracks(ob, SCALE_PROPS)
        ob.parent = controls[i]
        ob.matrix_parent_inverse = IDENTITY
        ob.location = (0,0,0)
        ob.rotation_mode = 'QUATERNION'
        last = None
        for f, (_, rotations, scales) in samples.items():
            q = rotations[i].copy()
            if last:
                q.make_compatible(last)
            last = q
            ob.rotation_quaternion = q
            ob.keyframe_insert('rotation_quaternion',frame=f)
            ob.scale = (*scales[i][:2], 1)
            if i == 2:
                ob.keyframe_insert('scale',index=0,frame=f)
        aim = ob.constraints.new('DAMPED_TRACK')
        aim.name = 'Pin to pin'
        aim.track_axis = 'TRACK_Z'
        aim.target = controls[i+1]
        driver = ob.driver_add('scale',2).driver
        length = driver.variables.new()
        length.name = 'pin_distance'
        length.type = 'LOC_DIFF'
        for target, control in zip(length.targets, controls[i:i+2]):
            target.id = control
            target.transform_space = 'WORLD_SPACE'
        driver.expression = 'pin_distance / %.12g' % world_scale
        bezier(ob)


def travel(scene, factor, sled, old_camera):
    # All measurements are in the original 35.71 mm pinhole chart. Transfer
    # only the surveyed observations. Interpolation takes place in station
    # space. The camera is free to shake or pass the assembly between them.
    moving = []
    for tag, rows in SUITS.items():
        samples = set(rows)
        if tag == 'follow':
            samples.update((2460, 2462))
            samples.discard(2468)  # independent interior view for the fast exit
        elif tag == 'near':
            samples.discard(2390)  # independent interior view through the first pass
        moving.append((sled[tag], sorted(samples)))
    flow=json.loads((HERE/'tools/subject_tracks.json').read_text())['case_far']
    far=find(scene,'Cargo trajectory | far')
    flow_keys={2324,2334}
    corners=[Vector((x*12,y*12,z*12)) for z in (.5,-.5)
             for x,y in ((-1,-.5),(1,-.5),(1,.5))]
    for tag, rows in CASES.items():
        frames=set(rows)
        if tag=='far':
            frames.update(flow_keys)
        moving.append((find(scene, 'Cargo trajectory | '+tag), sorted(frames)))
    for tag, rows in TRACK.items():
        moving.append((find(scene,'Following rig, small case '+tag), [row[0] for row in rows]))
    targets = {}
    for f in sorted({f for _, frames in moving for f in frames}):
        scene.frame_set(f)
        transfer = scene.camera.matrix_world @ Matrix.Scale(factor,4) @ old_camera[f].inverted()
        for ob, frames in moving:
            if f in frames:
                m = transfer @ ob.matrix_world
                # The near vehicle is above the incoming twin locker; its
                # protruding shin housing clears the case's top edge until the
                # silhouette enters late in the opening. The higher entry
                # datum uses the actual housing envelope rather than boot tips.
                correction=np.zeros(2)
                if ob==sled['near']:
                    correction[1]=np.interp(f,[2310,2320,2330,2340],[-56,-68,-12,0])
                if ob==far and f in flow_keys:
                    original=old_camera[f].inverted()@ob.matrix_world
                    local=np.array([tuple(original@pt) for pt in corners])
                    fp=scene.camera.data.lens*1280/scene.camera.data.sensor_width
                    projected=local[:,:2]/-local[:,2,None]*[fp,-fp]+[640,282]
                    correction=np.median(np.asarray(flow[str(f)])-projected,axis=0)
                if np.any(correction):
                    C=scene.camera.matrix_world
                    d=-(C.inverted()@m.translation).z
                    fp=scene.camera.data.lens*1280/scene.camera.data.sensor_width
                    m.translation+=C.to_quaternion()@Vector((correction[0]*d/fp,-correction[1]*d/fp,0))
                targets.setdefault(ob, {})[f] = m
    for ob, frames in moving:
        remove_tracks(ob,SCALE_PROPS)
        ob.parent = None
        ob.matrix_parent_inverse = IDENTITY
        ob.rotation_mode = 'QUATERNION'
        previous = None
        for f, m in targets[ob].items():
            pos, rot, scale = m.decompose()
            if previous:
                rot.make_compatible(previous)
            previous = rot
            ob.location, ob.rotation_quaternion, ob.scale = pos, rot, scale
            ob.keyframe_insert('location',frame=f)
            ob.keyframe_insert('rotation_quaternion',frame=f)
        # Continue along the outgoing physical velocity beyond the last
        # sighting. A passing subject must not stop on the edge of the frame.
        last = frames[-1]
        if last < 2474:
            prev = frames[-2]
            speed = (targets[ob][last].translation - targets[ob][prev].translation)/(last-prev)
            ob.location = targets[ob][last].translation + (2474-last)*speed
            ob.keyframe_insert('location',frame=2474)
        bezier(ob)
    return {tag:find(scene,'Cargo trajectory | '+tag) for tag in CASES}


def rest_webbing(scene, case, sled, ribbon, frames):
    shapes = {}
    for f in sorted(frames):
        scene.frame_set(f)
        points = ribbon.data.shape_keys.key_blocks[str(f)].data
        verts = np.empty(len(points)*3,np.float32)
        points.foreach_get('co',verts)
        shapes[f]=(case.matrix_world.copy(),sled.matrix_world.copy(),verts.reshape(-1,3))
    return shapes


def tie_ribbon(obj, cargo, sled, shapes, snapshot):
    # Each survey controls one relaxed bend in the strap. Express all these
    # shapes in a common rest mounting so interpolation cannot release an end.
    rest_case, rest_sled, _ = shapes[snapshot]
    binding = rest_sled.inverted() @ rest_case
    rest_shapes = {}
    for f,(case_at,sled_at,verts) in shapes.items():
        inv=case_at.inverted()
        hook=np.array(inv @ sled_at @ binding)
        count=len(verts)//2
        t=np.repeat(np.linspace(0,1,count),2)
        w=t*t*(3-2*t)
        # Invert the Hook's linear blend to find the neutral shape whose
        # mounted result has the observed return angle at this survey.
        blend=(1-w[:,None,None])*np.eye(4)+w[:,None,None]*hook
        target=np.column_stack([verts,np.ones(len(verts))])@np.array(inv).T
        rest_shapes[f]=np.linalg.solve(blend,target[:,:,None])[:,:3,0]
    mesh = bpy.data.meshes.new(obj.name+' | rest webbing')
    mesh.from_pydata(rest_shapes[snapshot], [], [tuple(p.vertices) for p in obj.data.polygons])
    mesh.materials.append(obj.data.materials[0])
    mesh.update()
    obj.data = mesh
    obj.parent = cargo
    obj.matrix_parent_inverse = IDENTITY
    obj.matrix_basis = IDENTITY
    group = obj.vertex_groups.new(name='Tension towards sled')
    for i in range(count):
        group.add([2*i,2*i+1],float(w[2*i]),'REPLACE')
    hook = obj.modifiers.new('Webbing tied at shin carriage','HOOK')
    hook.object = sled
    hook.vertex_group = group.name
    hook.falloff_type = 'NONE'
    hook.matrix_inverse = binding

    obj.shape_key_add(name='Relaxed ribbon')
    keys=mesh.shape_keys
    keys.use_relative=False
    for f,coords in rest_shapes.items():
        key=obj.shape_key_add(name=f'Bend at {f}')
        key.interpolation='KEY_CARDINAL'
        key.data.foreach_set('co',np.ascontiguousarray(coords,dtype=np.float32).ravel())
        keys.eval_time=key.frame
        keys.keyframe_insert('eval_time',frame=f)
    bezier(keys)


def carriage_reflection(scene, tag, sled, body, factor):
    # The white control housings reflect light back under the crossed sleeves.
    # A broad, diffuse receiver-linked source approximates the indirect bounce.
    units=48/1.90
    lamp=bpy.data.lights.new('Diffuse control housing | '+tag,'AREA')
    source=bpy.data.objects.new(lamp.name,lamp)
    scene.collection.objects.link(source)
    source.parent=sled
    source.location=Vector((0,-.84,1.09))*units
    target=Vector((0,.02,1.39))*units
    source.rotation_euler=(target-source.location).to_track_quat('-Z','Y').to_euler()
    lamp.shape='RECTANGLE'
    lamp.size=1.18*units
    lamp.size_y=.68*units
    lamp.spread=math.radians(95)
    lamp.color=(.80,.90,.85)
    lamp.specular_factor=0
    lamp.use_shadow=False
    group=bpy.data.collections.new('EVA cloth receiving pod bounce | '+tag)
    group.objects.link(body)
    source.light_linking.receiver_collection=group
    for f,power in ((2310,6.4),(2456,6.4),(2474,1.6)):
        lamp.energy=power*(units*factor)**2
        lamp.keyframe_insert('energy',frame=f)


def diffuse_garment_key(scene, riders):
    # Match the soft penumbra under the arms while keeping the hard station
    # shadows. Both sources share the surveyed sun animation.
    sun = scene.objects['look_sun']
    soft = sun.copy()
    soft.name = 'EVA garment | soft key'
    soft.data = sun.data.copy()
    scene.collection.objects.link(soft)
    soft.data.angle = math.radians(26)
    soft.data.use_shadow_jitter = True
    soft.data.shadow_jitter_overblur = 2
    soft.data.volume_factor = 0
    for source, state in ((sun, 'EXCLUDE'), (soft, 'INCLUDE')):
        group = bpy.data.collections.new('EVA garment key | ' + state.lower())
        for body in riders:
            group.objects.link(body)
        for member in group.collection_objects:
            member.light_linking.link_state = state
        source.light_linking.receiver_collection = group


def material(name, rgb, roughness, metallic=0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb,1)
    m.use_nodes = True
    node = m.node_tree.nodes.get('Principled BSDF')
    for attr, val in [('Base Color',(*rgb,1)),('Metallic',metallic),('Roughness',roughness)]:
        node.inputs[attr].default_value = val
    return m, node


def fabrics():
    coat, bs = material('L5 suit | woven off-white shell',(.62,.64,.63),.70)
    nt = coat.node_tree
    tex = nt.nodes.new('ShaderNodeTexCoord')
    dye = nt.nodes.new('ShaderNodeTexNoise')
    dye.inputs['Scale'].default_value = 86
    dye.inputs['Detail'].default_value = 2
    nt.links.new(tex.outputs['Generated'],dye.inputs[0])
    fibre = nt.nodes.new('ShaderNodeValToRGB')
    fibre.color_ramp.elements[0].color = (.56,.575,.56,1)
    fibre.color_ramp.elements[1].color = (.64,.655,.635,1)
    nt.links.new(dye.outputs['Fac'],fibre.inputs[0])
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = .075
    bump.inputs['Distance'].default_value = .00045
    nt.links.new(dye.outputs['Fac'],bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'],bs.inputs['Normal'])
    axis = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tex.outputs['Generated'],axis.inputs[0])
    band = nt.nodes.new('ShaderNodeValToRGB')
    center = json.loads((HERE/'tools/detail_dimensions.json').read_text())['band_height']
    ramp = band.color_ramp
    ramp.interpolation = 'LINEAR'
    ramp.elements[0].color = ramp.elements[1].color = (0,0,0,1)
    for pf, val in ((-.010,0),(-.009,1),(.009,1),(.010,0)):
        ramp.elements.new(center+pf).color=(val,val,val,1)
    nt.links.new(axis.outputs['Z'],band.inputs[0])
    ink = nt.nodes.new('ShaderNodeMixRGB')
    nt.links.new(band.outputs['Color'],ink.inputs[0])
    nt.links.new(fibre.outputs['Color'],ink.inputs[1])
    ink.inputs[2].default_value = (.31,.018,.012,1)
    nt.links.new(ink.outputs['Color'],bs.inputs['Base Color'])
    bs.inputs['Sheen Weight'].default_value = .13
    seals, _ = material('L5 suit | graphite pressure seals',(.035,.043,.046),.59)
    visor, glass = material('L5 suit | opaque smoked visor',(.009,.015,.016),.175,.37)
    glass.inputs['Coat Weight'].default_value = .52
    glass.inputs['Coat Roughness'].default_value = .19
    boots,_ = material('L5 suit | grey boot overshoes',(.095,.106,.106),.67)
    return [coat, seals, visor, boots]


def classify_parts(mesh, atlas):
    # The source UVs identify the visor panel and moulded seals. Only their
    # semantic masks select materials. None of the image colour is shaded.
    coords = np.empty(len(mesh.vertices)*3, np.float32)
    mesh.vertices.foreach_get('co',coords)
    vertex_ids = np.empty(len(mesh.loops),np.int32)
    mesh.loops.foreach_get('vertex_index',vertex_ids)
    p = coords.reshape(-1,3)[vertex_ids].reshape(-1,3,3).mean(1)
    uv = np.empty(len(mesh.loops)*2,np.float32)
    mesh.uv_layers.active.data.foreach_get('uv',uv)
    uv = uv.reshape(-1,3,2).mean(1)%1
    h,w = atlas.shape[:2]
    rgb = atlas[(uv[:,1]*(h-1)).astype(int),(uv[:,0]*(w-1)).astype(int),:3]
    x,y,z = p.T
    # The atlas repeats the visor's gold on the crown, pack and shoulders.
    # Keep only the glass inside the forward helmet opening.
    r,g,b = rgb.T
    visor = (z>1.59)&(y<-.028)&(r>1.42*b)&(g>1.22*b)&(g>.40*r)
    neck = (z>1.55)&(z<1.59)&(np.abs(x)<.145)&(y<.14)
    ankles = (z>.075)&(z<.185)
    gauntlets = (z>1.24)&(z<1.43)&(y<-.20)&(np.abs(x)>.16)&(np.abs(x)<.21)
    elbow = (np.abs(x)>.26)&(z>1.24)&(z<1.40)&(y>.055)
    # A black boot sole remains at the foot stirrup.
    seal = (((r<.19)&(g<.19)&(b<.19)) & (neck|ankles|gauntlets|elbow)) | (z<.035)
    types = np.where(visor,2,np.where(seal,1,0)).astype(np.int32)
    # The L6 operator wears graphite overshoes up to the cuff. Carry the
    # same boot across the cut; keep the recessed seals and tread separate.
    heights=coords.reshape(-1,3)[:,2]
    cuff=heights.min()+.115*np.ptp(heights)
    types[(z<cuff)&~seal]=3
    mesh.polygons.foreach_set('material_index',types)


def clean_riders(scene, sled, factor):
    mats = fabrics()
    riders = []
    # Blender provides decoded linear RGB for this imported sRGB atlas.
    atlas_image = bpy.data.images.load(str(HERE.parents[1]/'assets/eva_rig/crew_textures/rig_basecolor.jpg'),
                                       check_existing=True)
    w,h = atlas_image.size
    atlas = np.empty(h*w*4,np.float32)
    atlas_image.pixels.foreach_get(atlas)
    atlas=atlas.reshape(h,w,4)
    for tag, parent in sled.items():
        body = find(scene, 'Operator '+tag+' | operator')
        riders.append(body)
        assert body.parent == parent
        mesh = body.data.copy()
        body.data = mesh
        mesh.materials.clear()
        for m in mats:
            mesh.materials.append(m)
        for slot, m in zip(body.material_slots,mats):
            slot.link = 'DATA'
            slot.material = m
        classify_parts(mesh,atlas)
        # Weight a small waist bend into a local pose shape. Feet and shins
        # are exactly stationary on their stirrups throughout the animation.
        body.shape_key_add(name='Neutral control stance')
        lean = body.shape_key_add(name='Brace against yoke')
        for point in lean.data:
            x,y,z = point.co
            weight=min(1,max(0,(z-.91)/.44))
            a=math.radians(1.8)*weight
            point.co = (x,math.cos(a)*y-math.sin(a)*(z-.91),
                        .91+math.sin(a)*y+math.cos(a)*(z-.91))
        poses = ((2310,.18),(2360,.35),(2380,.6),(2400,.20),(2419,.80),(2434,0)) if tag=='near' else (
                (2310,.26),(2400,.18),(2430,.35),(2452,.58),(2466,.25),(2474,0))
        for f,v in poses:
            lean.value=v
            lean.keyframe_insert('value',frame=f)
        bezier(mesh.shape_keys)
        bezier(body)
        carriage_reflection(scene,tag,parent,body,factor)
    diffuse_garment_key(scene, riders)


def apply(scene):
    alignment=json.loads((HERE/'camera_alignment.json').read_text())
    factor=alignment['authored_depth_scale']
    source={k['f']:camera_matrix(k) for k in json.loads((HERE/'cam_dense.json').read_text())}
    sled={tag:find(scene,'Sled path | '+tag) for tag in SUITS}
    links=[find(scene,'Release manipulator | '+n) for n in
           ('turntable links','hydraulic wrist','cupped gripper')]
    samples=socket_curves(scene,sled['near'],links)
    # At 2354 the full bend of both straps is visible and participates in
    # the six-corner case solve. Store the rest frame of each anchor first.
    snap=2354
    strap_rest={tag:rest_webbing(scene,find(scene,'Cargo trajectory | '+tag),sled['near'],
                                find(scene,'Return loop | '+tag),set(BENDS[tag])|{2316}) for tag in CASES}
    cargo=travel(scene,factor,sled,source)
    install_arm(scene,sled['near'],links,samples,factor)
    for tag in CASES:
        tie_ribbon(find(scene,'Return loop | '+tag),cargo[tag],sled['near'],strap_rest[tag],snap)
    clean_riders(scene,sled,factor)
