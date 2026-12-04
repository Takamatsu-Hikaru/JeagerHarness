"""Rigid car and nozzle geometry in the merged station reconstruction."""
import json
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from sr.fx import _Graph

SFM = Path(__file__).resolve().parent / "sfm"
# Centres of the front port / starboard pairs. After the crossing the hull
# rolls, so the same pair projects nearly vertically by the outgoing cut.
FRONT = np.asarray([
    (1828,494,172,645,157), (1836,505,176,641,162),
    (1844,508,182,628,172), (1852,516,191,612,176),
    (1860,520,191,607,176), (1868,519,199,596,179),
    (1878,517,214,582,189), (1888,507,232,569,198),
    (1898,495,252,554,212), (1908,486,281,536,238),
    (1918,478,301,527,262), (1924,469,322,513,282),
    (1930,478,350,515,306), (1940,483,383,506,331),
    (1948,483,425,495,370), (1958,483,469,486,410),
    (1968,485,522,475,463), (1975,487,554,467,494),
    (1979,488,571,469,516)], dtype=float)
WAKE_LENGTH = 4600.0
START, END = 1822, 1979
# Model 0 changes support from the hull to the approaching station. In the
# station metric the nozzles pass in front of the 1900 rim (~52 units deep),
# then behind its near crossing arms (~17 units at 1920).
STATION_METRIC = .035


def _ease(t):
    t = max(0.0, min(1.0, t))
    return t*t*(3.0-2.0*t)


def _rig_motion(sc, cam, hero, spread):
    """Recover the rigid body's range from its manufactured nozzle baseline.
    Fit world-space translation and quaternion controls every two frames.
    The ray to the tether convergence constrains the axial attitude.
    """
    vp = json.loads((SFM/"cable_tracks.json").read_text())["vp"]
    fpx = cam.data.lens * 1280 / cam.data.sensor_width
    sc.frame_set(START)
    initial = hero.matrix_world.copy()
    initial_q = initial.to_quaternion()
    scale = hero.scale.x
    sample_frames = np.arange(START, END+1)
    centres, rotations, metrics = [], [], []
    for f in sample_frames:
        f=int(f)
        sc.frame_set(f)
        world = cam.matrix_world.copy()
        x1,y1,x2,y2 = [np.interp(f,FRONT[:,0],col) for col in FRONT.T[1:]]
        def ray(x,y):
            return Vector(((x-640)/fpx, (282-y)/fpx, -1))
        r1,r2 = ray(x1,y1),ray(x2,y2)
        z = ray(*vp[str(f)]).normalized()
        bearing = Vector((x1-x2,y2-y1,0)).normalized()
        # The cross-baseline lies in a plane perpendicular to the tether.
        mean_ray = (r1+r2)*.5
        axis = (bearing - mean_ray*(bearing.dot(z)/mean_ray.dot(z))).normalized()
        side = z.cross(axis).normalized()
        basis = Matrix((axis,side,z)).transposed()
        q = world.to_quaternion() @ basis.to_quaternion()
        s = _ease((f-1851)/58)
        dx = (36.95+spread*s)*scale
        # Two bearing rays intersect the ends of the same rigid baseline.
        rays = np.column_stack((np.array(r1),-np.array(r2)))
        d1,d2 = np.linalg.lstsq(rays, np.array(axis*(2*dx)),rcond=None)[0]
        middle = world @ ((r1*float(d1)+r2*float(d2))*.5)
        local = Vector((0,11.4+1.8*s,-6.65-5*s))*scale
        centre = middle-q@local
        gain = _ease((f-1829)/13)
        centre = initial.translation.lerp(centre,gain)
        q = initial_q.slerp(q,gain)
        # Resolve the otherwise ambiguous range by the observed depth order.
        # Blend the two reconstruction scales where their feature support
        # changes. The physical dimensions and outlet spacing stay rigid in
        # the stationary guide-ring reconstruction.
        metric = math.exp(math.log(STATION_METRIC)*_ease((f-1830)/35))
        centre = world.translation.lerp(centre,metric)
        if rotations and np.dot(rotations[-1],np.array(q))<0:
            q.negate()
        centres.append(np.array(centre)); rotations.append(np.array(q)); metrics.append(metric)
    # Suppress frame-wise solve noise before sparsifying the world path. A
    # local quadratic retains the acceleration around both station passes.
    def local_fit(values,i):
        window=np.arange(max(0,i-2),min(len(values),i+3))
        t=window-i
        weights=np.exp(-.5*(t/1.25)**2)
        return np.polynomial.polynomial.polyfit(t,np.asarray(values)[window],2,w=weights)[0]
    hero.rotation_mode='QUATERNION'
    trajectory = np.array([local_fit(centres,i) for i in range(len(centres))])
    # Hermite velocities avoid the artificial pauses on each coordinate axis
    # of a fast, oblique near pass that auto-clamped handles can introduce.
    velocity = np.gradient(trajectory,axis=0)
    controls = sorted({*range(START,END,2),END})
    for f in controls:
        i=f-START
        hero.location=trajectory[i]
        hero.scale=(scale*metrics[i],)*3
        hero.rotation_quaternion=Quaternion(local_fit(rotations,i)).normalized()
        for name in ('location','rotation_quaternion','scale'):
            hero.keyframe_insert(name,frame=f)
    for curve in hero.animation_data.action.fcurves:
        if curve.data_path in ('location','rotation_quaternion','scale'):
            for j,k in enumerate(curve.keyframe_points):
                k.interpolation='BEZIER'
                k.handle_left_type=k.handle_right_type='AUTO_CLAMPED'
                if curve.data_path=='location':
                    f=controls[j];speed=velocity[f-START,curve.array_index]
                    left=(f-controls[max(j-1,0)])/3
                    right=(controls[min(j+1,len(controls)-1)]-f)/3
                    k.handle_left_type=k.handle_right_type='FREE'
                    k.handle_left=(f-left,k.co.y-left*speed)
                    k.handle_right=(f+right,k.co.y+right*speed)


def _veil(mesh, seed):
    """Approximate path length through an expanding round stream. The
    cross-sectional profile is evaluated in 3D from the viewing direction."""
    mat = bpy.data.materials.new("Cold expanding exhaust "+str(seed))
    # Dithered surfaces write per-sample depth and motion. Alpha blending
    # borrows the moving truss's velocity and smears the exhaust into slabs.
    mat.surface_render_method='DITHERED'
    mat.use_backface_culling=True
    mat.use_transparent_shadow=False
    mesh.materials.append(mat)
    g=_Graph(mat)
    geom=g.node('ShaderNodeNewGeometry')
    local=g.node('ShaderNodeVectorTransform')
    local.vector_type='VECTOR'
    local.convert_from='WORLD'; local.convert_to='OBJECT'
    g.put(geom.outputs['Incoming'],local.inputs[0])
    view=g.vec('NORMALIZE',g.vec('MULTIPLY',local.outputs[0],(1,1,0)))
    tex=g.node('ShaderNodeTexCoord')
    normal=tex.outputs['Normal']
    path=g.op('ABSOLUTE',g.vec('DOT_PRODUCT',normal,view))
    profile=g.op('POWER',path,2.7)
    p=tex.outputs['Object']
    flow=g.drift(g.vec('MULTIPLY',p,(.13,.13,.0065)),(0,0,-.11))
    breakup=g.noise(flow,1.4,3,.012,seed*.45,.27)['Fac']
    streak=g.noise(g.vec('MULTIPLY',flow,(1.9,1.9,.44)),1.7,2,.009,seed*.73)['Fac']
    grain=g.op('ADD',g.op('MULTIPLY',breakup,.77),g.op('MULTIPLY',streak,.23))
    density=g.ramp(grain,[(.16,.20),(.42,.48),(.60,.74),(.85,1)],'Advection')
    z=g.components(tex.outputs['Generated'])[2]
    tail=g.ramp(z,[(0,.45),(.009,.98),(.25,.92),(.70,.52),(1,0)],'Dilution')
    phase=g.node('ShaderNodeValue','Ignition overlap').outputs[0]
    for f,v in ((1816,0.0),(1834,1.0)):
        phase.default_value=v;phase.keyframe_insert('default_value',frame=f)
    coverage=g.op('MULTIPLY',phase,g.op('MULTIPLY',profile,g.op('MULTIPLY',density,tail)))
    coverage=g.op('MULTIPLY',coverage,g.op('SUBTRACT',1.,geom.outputs['Backfacing']))
    shade=g.op('MULTIPLY',g.op('ADD',.42,g.op('MULTIPLY',grain,.78)),.50)
    out=g.node('ShaderNodeMixShader')
    g.put(coverage,out.inputs[0]);g.put(g.node('ShaderNodeBsdfTransparent').outputs[0],out.inputs[1])
    g.put(g.emission((.74,.58,.65,1),shade),out.inputs[2]);g.put(out.outputs[0],g.node('ShaderNodeOutputMaterial').inputs['Surface'])


def _wake(nozzle,tag):
    seed=2*(ord(tag[0])-65)+int(tag[1])
    rings=48; sides=20
    vertices=[];faces=[]
    for j in range(rings+1):
        t=(j/rings)**1.44
        d=t*WAKE_LENGTH
        r=1.28+.0048*d
        a=r*.18*(math.sin(d*.0045+seed)-math.sin(seed))
        b=r*.11*(math.sin(d*.0073+.81*seed)-math.sin(.81*seed))
        for k in range(sides):
            theta=math.tau*k/sides
            size=r*(1+.07*math.sin(3*theta+seed+d*.0029)+.045*math.sin(5*theta-seed-d*.0062))
            vertices.append((a+size*math.cos(theta),b+size*math.sin(theta),d))
        if j:
            for k in range(sides):
                i=(j-1)*sides+k;n=(j-1)*sides+(k+1)%sides
                faces.append((i,n,n+sides,i+sides))
    mesh=bpy.data.meshes.new("Advected wake "+tag)
    mesh.from_pydata(vertices,[],faces)
    for p in mesh.polygons:p.use_smooth=True
    _veil(mesh,seed)
    ob=bpy.data.objects.new(mesh.name,mesh);bpy.context.scene.collection.objects.link(ob)
    ob.parent=nozzle
    ob.visible_shadow=False


def build_flight(sc,cam,hero):
    """Detach the actual asset's paired motors on a slow radial and aft slip."""
    sc.frame_set(sc.frame_start)
    children=list(hero.children_recursive)
    motors={o.name.split('_')[1][:2]:o for o in children if o.name.startswith('booster_')}
    tips={o.name.split('_')[1][:2]:o for o in children if o.name.startswith('nozzle_')}
    # The small hot core stays visible where the axial flame is edge-on.
    from sr import geo, mat
    ceramic=mat.emit("Firing nozzle hot ceramic",(1,.47,.20),5.2)
    for tag,body in motors.items():
        nozzle=tips[tag]
        rear=tag[0] in 'CD'
        if rear:
            body.location.y=-30
            body.location.z=-13.85-nozzle.location.z
        # The early flame and scatter retain the previous shot's ignition
        # materials. Mount them to the actual motors before the separation.
        start=body.location.copy()
        for prefix in ('fire_'+tag+'_strip','vacuum_'+tag+'_strip','l1_scattered_light_'+tag):
            old=next((o for o in hero.children if o.name.startswith(prefix)),None)
            if old is None:continue
            old.parent=body;old.location-=start
            sc0=old.scale.copy()
            for f,factor in ((1816,1.),(1834,0.00001 if prefix.startswith('vacuum') else .74),
                               (1855,.00001 if prefix.startswith('vacuum') else .30)):
                old.scale=(sc0.x*(factor if prefix.startswith('vacuum') else 1),sc0.y,sc0.z*factor)
                old.keyframe_insert('scale',frame=f)
        _wake(nozzle,tag)
        ember=geo.cyl('Incandescent exhaust '+tag,1.51,1.65,(0,0,0),verts=24,bevel=.32,mat=ceramic)
        ember.parent=nozzle;ember.location.z=.83
        for f,v in ((1821,.001),(1837,1.)):
            ember.scale=(v,v,v);ember.keyframe_insert('scale',frame=f)
        for f in (1851,1880,1909):
            progress=_ease((f-1851)/58)
            body.location=start+Vector((math.copysign(3.6,start.x),math.copysign(1.8,start.y),-5))*progress
            body.keyframe_insert('location',frame=f)
    if len(motors)!=8 or len(tips)!=8:
        raise ValueError("The flight rig requires all eight car booster/nozzle pairs")
    _rig_motion(sc,cam,hero,3.6)
    sc.frame_set(sc.frame_start)
