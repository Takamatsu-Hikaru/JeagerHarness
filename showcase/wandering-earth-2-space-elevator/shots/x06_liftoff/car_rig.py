"""Register the SEV-02 to the independently solved moving component."""
import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
import json
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

HERE = Path(__file__).resolve().parent
CAR_DEPTH_SCALE = 1.0
FLAME_RADIUS = 2.6
FLAME_STRENGTH = 27
COLUMN_LENGTH = 290
COLUMN_RADIUS = 10
COLUMN_DENSITY = .48
FIRE_RGB = (1.0,.28,.065)
EARTHLIGHT_WATTS = 3900


def _empty(name, parent=None):
    obj=bpy.data.objects.new(name,None)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent=parent
    return obj


def _camera_matrix(key):
    rot=Euler(tuple(math.radians(a) for a in key['rot']),'XYZ').to_matrix().to_4x4()
    rot.translation=Vector(key['loc'])
    return rot


def _register(scene,cam,car,setup,keys):
    # Two nested rigid rotations around an anisotropic scale preserve the surveyed
    # launch silhouette, including the fore/aft stagger of the four outlets.
    motion=_empty('SEV launch trajectory')
    alignment=_empty('SEV launch proportions',motion)
    left,scale,right=np.linalg.svd(np.array(setup['basis']))
    if np.linalg.det(left)<0:
        left[:,-1]*=-1
        right[-1,:]*=-1
    alignment.location=setup['origin']
    alignment.rotation_mode='QUATERNION'
    alignment.rotation_quaternion=Matrix(left).to_quaternion()
    alignment.scale=scale.tolist()
    car.parent=alignment
    car.rotation_mode='QUATERNION'
    car.rotation_quaternion=Matrix(right).to_quaternion()
    motion.scale=(CAR_DEPTH_SCALE,)*3
    motion.rotation_mode='QUATERNION'
    for frame,key in keys.items():
        scene.frame_set(frame)
        # At this frame both solves saw the same image. Match their camera bases
        # and put the origin at the matching optical distance in the tower scene.
        relative=cam.matrix_world @ Matrix.Diagonal((CAR_DEPTH_SCALE,)*3+(1,)) @ _camera_matrix(key).inverted()
        motion.location=relative.translation
        rotation=relative.to_quaternion()
        rotation.make_compatible(motion.rotation_quaternion)
        motion.rotation_quaternion=rotation
        motion.keyframe_insert('location',frame=frame)
        motion.keyframe_insert('rotation_quaternion',frame=frame)
    for fc in motion.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation='LINEAR'
    return motion


def _column(nozzle, seed, pod):
    # A bounded volume preserves the silhouette in oblique and end-on views.
    # Across its length a narrow jet opens into broken rolling threads.
    width=COLUMN_RADIUS*2
    jet=sr.geo.box('Condensing jet '+pod+str(seed),(width,width,COLUMN_LENGTH))
    jet.parent=nozzle
    jet.location.z=COLUMN_LENGTH/2+2
    mat=bpy.data.materials.new(jet.name)
    jet.data.materials.append(mat)
    g=sr.fx._Graph(mat)
    uv=g.node('ShaderNodeTexCoord').outputs['Generated']
    p=g.vec('SUBTRACT',g.vec('MULTIPLY',uv,(2,2,2)),(1,1,0))
    z=g.components(uv)['Z']
    adv=g.drift(g.vec('MULTIPLY',p,(1,1,13)),(0,0,-.13))
    n=g.noise(adv,2.2,3,.012,seed)
    offset=g.vec('MULTIPLY',g.vec('SUBTRACT',n['Color'],(.5,.5,.5)),(.33,.33,0))
    xy=g.vec('MULTIPLY',g.vec('ADD',p,offset),(1,1,0))
    radius=g.vec('LENGTH',xy)
    envelope=g.ramp(z,[(0,.18),(.09,.26),(.35,.47),(.75,.76),(1,.98)],'Spread downstream')
    distance=g.op('DIVIDE',radius,envelope)
    rim=g.ramp(distance,[(0,1),(.34,.92),(.75,.43),(1,0)],'Soft mixing layer')
    turbulence=g.ramp(n['Fac'],[(.24,.2),(.52,.77),(.72,1)],'Broken core')
    opacity=g.ramp(z,[(0,.82),(.12,1),(.5,.65),(.92,.37),(1,0)],'Dissipation')
    density=g.op('MULTIPLY',COLUMN_DENSITY,g.op('MULTIPLY',rim,g.op('MULTIPLY',opacity,turbulence)))
    v=g.node('ShaderNodeVolumePrincipled')
    g.put(density,v.inputs['Density'])
    v.inputs['Density Attribute'].default_value=''
    v.inputs['Color Attribute'].default_value=''
    # Near-right jet catches open daylight. The other columns pass into tower shade.
    v.inputs['Color'].default_value=(.9,.9,.84,1) if pod=='D' else (.57,.62,.61,1)
    v.inputs['Anisotropy'].default_value=.05
    v.inputs['Emission Color'].default_value=(.91,.84,.67,1) if pod=='D' else (.59,.66,.64,1)
    g.put(g.op('MULTIPLY',density,1.05 if pod=='D' else .30),v.inputs['Emission Strength'])
    g.put(v.outputs[0],g.node('ShaderNodeOutputMaterial').inputs['Volume'])


def _core(nozzle,seed,pod):
    # The compressed inner column is much straighter than the turbulent wake.
    strip=sr.fx._sheet('Axial core '+nozzle.name,(0,0,0),Vector((0,0,1)),COLUMN_LENGTH,13)
    strip.parent=nozzle
    strip.location.z=5
    strip.rotation_euler=(0,0,0)
    mat=bpy.data.materials.new(strip.name)
    strip.data.materials.append(mat)
    mat.surface_render_method='BLENDED'
    strip.visible_shadow=False
    g=sr.fx._Graph(mat)
    uv=g.node('ShaderNodeTexCoord').outputs['UV']
    x,y,_=g.components(uv)
    local=g.drift(g.vec('MULTIPLY',uv,(8,31,1)),(0,-.24,0))
    noise=g.noise(local,1.2,4,.008,seed)['Fac']
    large=g.noise(g.vec('MULTIPLY',local,(.2,.3,1)),1,2,.021,seed+18)['Fac']
    wobble=g.op('MULTIPLY',g.op('SUBTRACT',large,.5),g.op('ADD',.12,g.op('MULTIPLY',y,.7)))
    r=g.op('ABSOLUTE',g.op('ADD',g.op('SUBTRACT',g.op('MULTIPLY',2,x),1),wobble))
    spread=g.ramp(y,[(0,.11),(.20,.2),(.6,.37),(1,.54)],'Expanding core')
    r=g.op('DIVIDE',r,spread)
    edge=g.ramp(r,[(0,.96),(.55,.87),(1,0)],'Mixing boundary')
    fade=g.ramp(y,[(0,1),(.16,.95),(.48,.75),(.82,.45),(1,.03)],'Axial attenuation')
    streak=g.ramp(noise,[(.21,.17),(.53,.85),(.82,1)],'Flow striation')
    alpha=g.op('MULTIPLY',edge,g.op('MULTIPLY',fade,streak))
    if pod=='D':
        color=g.ramp(noise,[(.17,(.32,.42,.39)),(.64,(.97,1.02,.86)),(.93,(1.34,1.31,1.06))],'Sunlit vapour')
    else:
        color=g.ramp(noise,[(.15,(.065,.102,.106)),(.6,(.23,.31,.31)),(.87,(.55,.61,.53))],'Tower-shaded vapour')
    mix=g.node('ShaderNodeMixShader')
    g.put(alpha,mix.inputs[0])
    g.put(g.node('ShaderNodeBsdfTransparent').outputs[0],mix.inputs[1])
    g.put(g.emission(color,1),mix.inputs[2])
    g.put(mix.outputs[0],g.node('ShaderNodeOutputMaterial').inputs['Surface'])


def _fire_haze(car):
    # Scattering of orange exhaust light in humid air, strongest just below
    # the belly. A single wide domain allows light from separate engines to mix.
    haze=sr.geo.box('Firelight in humid pad air',(126,63,59))
    haze.parent=car
    haze.location=(0,-2,-6)
    mat=bpy.data.materials.new(haze.name)
    haze.data.materials.append(mat)
    g=sr.fx._Graph(mat)
    uv=g.node('ShaderNodeTexCoord').outputs['Generated']
    r=g.vec('LENGTH',g.vec('SUBTRACT',g.vec('MULTIPLY',uv,(2,2,2)),(1,1,1)))
    falloff=g.ramp(r,[(0,1),(.38,.82),(.70,.37),(1,0)],'Engine light attenuation')
    v=g.node('ShaderNodeVolumePrincipled')
    v.inputs['Density Attribute'].default_value=''
    v.inputs['Color Attribute'].default_value=''
    g.put(g.op('MULTIPLY',falloff,.048/CAR_DEPTH_SCALE),v.inputs['Density'])
    v.inputs['Color'].default_value=(.74,.40,.13,1)
    v.inputs['Emission Color'].default_value=(1,.165,.035,1)
    g.put(g.op('MULTIPLY',falloff,.060/CAR_DEPTH_SCALE),v.inputs['Emission Strength'])
    g.put(v.outputs[0],g.node('ShaderNodeOutputMaterial').inputs['Volume'])


def _nozzle_scatter(nozzle,pod):
    # Amber scattering around each pair of nozzles in the humid launch trench.
    halo=sr.geo.box('Exhaust aureole '+pod,(30,18,30))
    halo.parent=nozzle
    halo.location=(0,0,2.8)
    mat=bpy.data.materials.new(halo.name)
    halo.data.materials.append(mat)
    g=sr.fx._Graph(mat)
    p=g.vec('SUBTRACT',g.vec('MULTIPLY',g.node('ShaderNodeTexCoord').outputs['Generated'],(2,2,2)),(1,1,1))
    radius=g.vec('LENGTH',p)
    field=g.ramp(radius,[(0,1),(.23,.83),(.53,.38),(.82,.065),(1,0)],'Local fire scatter')
    v=g.node('ShaderNodeVolumePrincipled')
    v.inputs['Density Attribute'].default_value=''
    v.inputs['Color Attribute'].default_value=''
    v.inputs['Density'].default_value=0
    v.inputs['Emission Color'].default_value=(1,.140,.012,1)
    g.put(g.op('MULTIPLY',field,.75/CAR_DEPTH_SCALE),v.inputs['Emission Strength'])
    g.put(v.outputs[0],g.node('ShaderNodeOutputMaterial').inputs['Volume'])


def _lower_fairing(car):
    # In this lower-altitude launch view the narrow gap over the machinery floor
    # is closed by the dark, bevelled base skirt visible between the corner pods.
    rings=[(28,14.8,5,-2.4),(27,14.2,4.8,-7.7),(23,12,4.1,-15.75),(21.6,11.2,4,-16.65)]
    verts=[]
    for x,y,c,z in rings:
        verts.extend([(x-c,y,z),(-x+c,y,z),(-x,y-c,z),(-x,-y+c,z),
                      (-x+c,-y,z),(x-c,-y,z),(x,-y+c,z),(x,y-c,z)])
    faces=[tuple(reversed(range(8))),tuple(range(24,32))]
    for n in range(3):
        for j in range(8):
            a=n*8+j;b=n*8+(j+1)%8
            faces.append((a,b,b+8,a+8))
    mesh=bpy.data.meshes.new('Recessed fairing solid')
    mesh.from_pydata(verts,[],faces)
    obj=bpy.data.objects.new('Launch belly shroud',mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent=car
    finish=sr.mat.paint('Launch skirt graphite',(.085,.054,.036),rough=.88,wear=.32)
    mesh.materials.append(finish)
    bevel=obj.modifiers.new('Worn lower folds','BEVEL')
    bevel.width=.29;bevel.segments=2
    for x in (-12,-4,4,12):
        strip=sr.geo.box('Skirt stiffener',(1.25,20.5,.19),(x,0,-16.74),bevel=.085,mat=finish)
        strip.parent=car


def _lens_scatter(scene,cam,car):
    # Thin humid air ahead of the car. Each projected profile is the integrated
    # light of one engine pair; depth still lets the foreground jaw mask it.
    names=['car.near_left_outlet','car.near_right_outlet',
           'car.far_left_outlet','car.far_right_outlet',None]
    anchors={o.name:o for o in car.children_recursive}
    sources=[anchors['anchor:'+n] if n else car for n in names]
    profiles=[(4.2,4.3,.76),(6.0,6.3,1.0),(3.0,3.2,.46),(4.6,4.8,.79),(17,8.4,.64)]
    cards=[]
    for i,(rx,ry,strength) in enumerate(profiles):
        mesh=bpy.data.meshes.new('Airlight profile')
        mesh.from_pydata([(-rx,-ry,0),(rx,-ry,0),(rx,ry,0),(-rx,ry,0)],[],[(0,1,2,3)])
        mesh.uv_layers.new()
        for lp,uv in zip(mesh.uv_layers.active.data,((0,0),(1,0),(1,1),(0,1))):
            lp.uv=uv
        ob=bpy.data.objects.new('Launch airlight '+str(i),mesh)
        scene.collection.objects.link(ob)
        ob.parent=cam
        ob.visible_shadow=False
        mat=bpy.data.materials.new(ob.name)
        mesh.materials.append(mat)
        mat.surface_render_method='BLENDED'
        g=sr.fx._Graph(mat)
        uv=g.node('ShaderNodeTexCoord').outputs['UV']
        offset=g.vec('SUBTRACT',g.vec('MULTIPLY',uv,(2,2,0)),(1,1,0))
        radius=g.vec('LENGTH',offset)
        if i<4:
            bright=g.ramp(radius,[(0,(1,.51,.115)),(.19,(1,.26,.026)),
                                  (.55,(1,.15,.014)),(1,(.8,.10,.01))],'Amber light scatter')
            falloff=g.ramp(radius,[(0,1),(.09,.89),(.20,.49),(.40,.13),(.68,.036),(1,0)],'Falloff')
            # Integrated atmospheric radiance adds to the clear line of sight.
            # Transmission preserves the original paired luminous throats.
            mix=g.node('ShaderNodeAddShader')
            g.put(g.node('ShaderNodeBsdfTransparent').outputs[0],mix.inputs[0])
            g.put(g.emission(bright,g.op('MULTIPLY',falloff,6.8*strength)),mix.inputs[1])
        else:
            falloff=g.ramp(radius,[(0,.97),(.5,.96),(.72,.68),(1,0)],'Trench airlight')
            mix=g.node('ShaderNodeMixShader')
            g.put(g.op('MULTIPLY',falloff,strength),mix.inputs[0])
            g.put(g.node('ShaderNodeBsdfTransparent').outputs[0],mix.inputs[1])
            colour=g.node('ShaderNodeRGB','Reflected pad fire').outputs[0]
            for frame,value in [(660,(.44,.132,.068,1)),(720,(.44,.122,.055,1)),(738,(.62,.088,.017,1))]:
                colour.default_value=value
                colour.keyframe_insert('default_value',frame=frame)
            g.put(g.emission(colour,1),mix.inputs[2])
        g.put(mix.outputs[0],g.node('ShaderNodeOutputMaterial').inputs['Surface'])
        cards.append(ob)
    for frame in range(scene.frame_start,scene.frame_end+1):
        scene.frame_set(frame)
        inv=cam.matrix_world.inverted()
        for i,(source,card) in enumerate(zip(sources,cards)):
            p=inv@source.matrix_world.translation
            if i==4:
                p.y-=1.4
            depth=-p.z
            # The air sheet lies ahead of the engine, retaining its screen centre.
            q=max(.68,1-(17 if i==4 else 20)*CAR_DEPTH_SCALE/depth)
            card.location=p*q
            card.scale=(q*CAR_DEPTH_SCALE,)*3
            card.keyframe_insert('location',frame=frame)
            card.keyframe_insert('scale',frame=frame)


def _roiling_column(nozzle):
    # Lower down, the two hot white jets coalesce above the foreground wash.
    half=sr.fx._root('Starboard wake spreading into bank',(0,0,0))
    half.parent=nozzle
    rng=np.random.default_rng(1702)
    for j in range(12):
        t=j/11
        r=4.8+7.7*t
        pos=((j%2-.5)*(2+3.7*t)+rng.uniform(-1,1),rng.uniform(-2,2),21+j*6.1)
        puff=sr.fx.smoke_volume('Starboard mixing roll %02d'%j,pos,(r*1.7,r*1.65,16+6*t),
                                 .48,(.89,.91,.81),1.3+.25*t,(.4,0,3.2),.76,seed=89+j)
        puff.parent=half
    for frame,size in ((660,1),(713,1),(723,.98),(732,.34),(741,.11),(746,.1)):
        half.scale=(size,size,size)
        half.keyframe_insert('scale',frame=frame)


def _shadowed_pad_paint(car):
    # The shaded face sees the dark launch trench across its solid angle.
    # Exposed light paint in the shared asset needs lower reflectance here.
    seen=set()
    for obj in car.children_recursive:
        if obj.type!='MESH':
            continue
        for mat in obj.data.materials:
            if not mat or not mat.use_nodes or mat in seen:
                continue
            seen.add(mat)
            for node in list(mat.node_tree.nodes):
                if node.type!='BSDF_PRINCIPLED':
                    continue
                base=node.inputs['Base Color']
                factors=(.40,.31,.22,1)
                if base.is_linked:
                    source=base.links[0].from_socket
                    m=mat.node_tree.nodes.new('ShaderNodeMixRGB')
                    m.blend_type='MULTIPLY'
                    m.inputs[0].default_value=1
                    m.inputs[2].default_value=factors
                    mat.node_tree.links.new(source,m.inputs[1])
                    mat.node_tree.links.new(m.outputs[0],base)
                else:
                    base.default_value=[v*k for v,k in zip(base.default_value,factors)]


def _engines(car,setup,keys):
    refs=json.loads((HERE/'car_lines.json').read_text())['frames']
    axes=Matrix(setup['basis'])
    origin=Vector(setup['origin'])
    def project(p,k):
        cam=_camera_matrix(k).inverted()@p
        return Vector((cam.x,-cam.y))*(-1280*k['lens']/(36*cam.z))
    for i, nozzle in enumerate(sorted((obj for obj in car.children_recursive if obj.name.startswith('nozzle_')),key=lambda o:o.name)):
        pod=nozzle.name[7]
        port=pod in 'BC'
        if i%2==0:
            _nozzle_scatter(nozzle,pod)
        side='left' if port else 'right'
        flame=sr.fx.plume('Ignition '+nozzle.name,(0,0,.05),(0,0,1),1,FLAME_RADIUS,FIRE_RGB,FLAME_STRENGTH,i,kind='flame')
        # The photographed warm sheath stays amber well into its bright core.
        ramp=next(n for n in flame.data.materials[0].node_tree.nodes if n.label=="Sheath to core")
        ramp.color_ramp.elements[2].color=(1,.44,.145,1)
        ramp.color_ramp.elements[3].color=(1,.85,.61,1)
        flame.parent=nozzle
        flame.rotation_euler=(0,0,0)
        cap=next(ch for ch in flame.children if ch.type=='MESH')
        # Separate the luminous bore from the axial length scaling.
        cap.parent=nozzle
        cap.location=(0,0,.06)
        cap.scale=(.56,.56,1)
        for child in list(flame.children):
            if child.type=='LIGHT':
                child.parent=nozzle
                child.location=(0,0,1.6)
                child.data.shadow_soft_size=.34*CAR_DEPTH_SCALE
                child.data.use_shadow=False
                child.data.diffuse_factor=.21*CAR_DEPTH_SCALE**2
                child.data.specular_factor=.16*CAR_DEPTH_SCALE**2
                child.data.volume_factor=.16*CAR_DEPTH_SCALE**2
        p=origin+axes@Vector(setup['local_anchors']['car.near_'+side+'_outlet'])
        for f,ref in refs.items():
            key=keys[int(f)]
            a,b=ref['lines']['car.'+side+'_flame']['pts']
            length=(Vector(a)-Vector(b)).length
            px_per_m=(project(p+axes@Vector((0,0,-1)),key)-project(p,key)).length
            flame.scale.z=length/(max(px_per_m,.1)*.80)
            flame.keyframe_insert('scale',index=2,frame=int(f))
        _column(nozzle,i+13,pod)
        _core(nozzle,i+13,pod)
        if pod=='D' and i%2==0:
            _roiling_column(nozzle)
    # Broad warm illumination from the eight outlets reflecting off the pad.
    bounce=sr.light.area('Pad reflected fire',(0,-28,-23),(0,0,0),24,EARTHLIGHT_WATTS*CAR_DEPTH_SCALE**2,(1,.135,.028))
    bounce.parent=car
    bounce.data.use_shadow=True
    bounce.data.volume_factor=.25
    bounce.data.specular_factor=.07
    _fire_haze(car)


def add_car(scene,cam):
    scene.camera=cam
    initial=scene.frame_current
    fit=json.loads((HERE/'car_fit.json').read_text())
    keys={k['f']:k for k in json.loads((HERE/'sfm/dense_1.json').read_text())}
    car=sr.asset.load('car',name='Airborne SEV-02')
    _register(scene,cam,car,fit,keys)
    for name,pos in fit['local_anchors'].items():
        tag=_empty('anchor:'+name,car)
        tag.location=pos
        tag.empty_display_size=.35
    _shadowed_pad_paint(car)
    _engines(car,fit,keys)
    _lower_fairing(car)
    _lens_scatter(scene,cam,car)
    scene.frame_set(initial)
    return car
