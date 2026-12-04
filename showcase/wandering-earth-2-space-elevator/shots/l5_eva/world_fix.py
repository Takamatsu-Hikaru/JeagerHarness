"""Entry rigging, correction nozzles and transfer module in the common L5 world."""
import json
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
from sr.kit import _B
from sr.util import fcurves_of
from solve_space import Camera

HERE = Path(__file__).resolve().parent
LATCH = {2310:(879,210),2311:(896,166),2312:(902,150),2313:(908,138),
         2314:(935,104),2315:(945,91)}
# The broad strands pass through the same survey section as the polished strands.
# Each row gives its centre in that section, screen slope, radius and setback.
SHEATHS = [(416,5,34,13),(609,-8,68,16),(742,3,22,8),
           (866,12,74,19),(1007,23,59,11),(1245,28,61,12)]


def find(scene, prefix):
    return next(obj for obj in scene.objects if obj.name.startswith(prefix))


def visibility(obj):
    for curve in list(fcurves_of(obj)):
        if curve.data_path in ('hide_render','hide_viewport'):
            obj.animation_data.action.fcurves.remove(curve)
    obj.hide_render = obj.hide_viewport = False


def smooth(block):
    for curve in fcurves_of(block):
        for key in curve.keyframe_points:
            key.interpolation='BEZIER'
            key.handle_left_type=key.handle_right_type='AUTO_CLAMPED'
        curve.update()


def guide_section(scene, camera, surveyed):
    """Offset each broad sheath from its adjacent triangulated guide axis."""
    # Each pair marks rows 180 and 400 in the opening exposure. Preserving
    # the depth slope along each shaft keeps a shiny strand ahead of its
    # broad rear jacket all the way down the image as the lens tilts.
    axes=np.asarray(surveyed)
    anchors=np.array([camera.project(2310,pair) for pair in axes])
    wires=find(scene,'Entry | shadowed vertical guide bundles')
    shade=wires.data.materials[0]
    b=_B()
    for x,tilt,width,setback in SHEATHS:
        adjacent=anchors[np.argmin(abs(anchors[:,:,0].mean(axis=1)-x))]
        ends=[]
        for _,y,z in adjacent:
            xy=(x+(y-282)*tilt/1010,y)
            ends.append(camera.unproject(2310,xy,z*(1+setback/100)))
        a,c=ends
        axis=c-a
        radius=width*adjacent[:,2].mean()/camera.focal
        b.tube(a-8*axis,c+8*axis,radius,shade,24)
    rebuilt=b.finish('Broad sheaths | surveyed cross section')
    wires.parent=None
    wires.animation_data_clear()
    wires.matrix_world=Matrix.Identity(4)
    wires.data=rebuilt.data
    bpy.data.objects.remove(rebuilt,do_unlink=True)
    return float(anchors[0,:,2].mean())


def carrier(scene, camera, guide_depth):
    """Recover the passing latch's velocity at the measured guide section."""
    obj=find(scene,'Overhead carrier |')
    start=2310
    c,cv=camera.pose(start)
    cam_rot=cv@np.diag([1.,-1.,-1.])
    # The front channel runs immediately ahead of the polished guide pair.
    depth_prior=guide_depth*.86
    ray0=camera.unproject(start,LATCH[start],1.)-c
    # The same keeper is seen on six bearings. Jointly recover its starting
    # point along the first ray and one 3-D velocity. The mounting channel
    # sets a depth prior where the early, nearly straight baseline alone
    # cannot distinguish a fast distant carrier from a slow near one.
    rows,vals=[],[]
    for f,xy in LATCH.items():
        cc,axes=camera.pose(f)
        ray=camera.unproject(f,xy,1)-cc
        ray/=np.linalg.norm(ray)
        plane=np.eye(3)-np.outer(ray,ray)
        rows.extend(np.column_stack((plane@ray0,(f-start)*plane)))
        vals.extend(plane@(cc-c))
    rows.extend([np.r_[0.,cv[:,2]*2.5], [.08,0.,0.,0.]])
    vals.extend([0.,.08*depth_prior])
    solution=np.linalg.lstsq(rows,vals,rcond=None)[0]
    depth,velocity=solution[0],solution[1:]
    # The 2316 locker passes wholly in front of the keeper. Its back face
    # is 87 world units down this ray; leave room for the carrier's flanges.
    clearance=guide_depth*.94
    if depth<clearance:
        depth=clearance
        design=np.asarray(rows)
        velocity=np.linalg.lstsq(design[:,1:],np.asarray(vals)-design[:,0]*depth,rcond=None)[0]
    size=depth/camera.focal
    local=np.array([879.,-210.,3.])
    origin=c+depth*ray0-cam_rot@(size*local)
    obj.parent=None
    obj.animation_data_clear()
    obj.hide_render=False
    obj.rotation_euler=Matrix(cam_rot.tolist()).to_euler()
    obj.scale=(size,)*3
    for f in (2310,2474):
        obj.location=origin+velocity*(f-start)
        obj.keyframe_insert('location',frame=f)
    for fc in fcurves_of(obj):
        for k in fc.keyframe_points:
            k.interpolation='LINEAR'
    print('[world] entry guide depth, carrier speed',round(guide_depth,2),np.round(velocity,3))


def fade_module(obj, cache):
    # The bridge is first glimpsed through the moving shield. Dissolve the
    # occluded interval across the same ten frames for all linked components.
    visibility(obj)
    if obj.type!='MESH':
        return
    for slot in obj.material_slots:
        old=slot.material
        if not old or not old.use_nodes:
            continue
        if old not in cache:
            m=old.copy()
            tree=m.node_tree
            output=next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output)
            port=output.inputs['Surface']
            original=port.links[0].from_socket
            mix=tree.nodes.new('ShaderNodeMixShader')
            tree.links.new(tree.nodes.new('ShaderNodeBsdfTransparent').outputs[0],mix.inputs[1])
            tree.links.new(original,mix.inputs[2])
            tree.links.new(mix.outputs[0],port)
            for f,val in ((2449,0.),(2459,1.)):
                mix.inputs[0].default_value=val
                mix.inputs[0].keyframe_insert('default_value',frame=f)
            smooth(tree)
            cache[old]=m
        slot.link='OBJECT'
        slot.material=cache[old]


def shared_module(scene,camera,ratio):
    m=find(scene,'Shared module | approach')
    ref=2474
    scene.frame_set(ref)
    # Preserve the L6 camera-to-geometry registration at the edit exactly.
    local=m.matrix_local.copy()
    depth=-local.translation.z*ratio
    _,q=camera.pose(ref)
    cam_basis=q@np.diag([1.,-1.,-1.])
    q0=Matrix(cam_basis.tolist()).to_quaternion()@local.to_quaternion()
    scale=Vector(local.to_scale())*ratio
    trace={int(f):v for f,v in json.loads((HERE.parent/'l6_cargo'/'stitch_tracks.json').read_text())['module'].items()
           if int(f)<=ref}
    frames=sorted(trace)
    target=camera.unproject(ref,trace[ref][:2],depth)
    # Bearings determine the transverse motion. Apparent lip width supplies
    # distance along the ray. Fit a constant acceleration with its endpoint
    # fixed by the stitch rather than carrying the 27 screen transforms along.
    times=np.array(frames)-ref
    samples=np.array([camera.unproject(f,v[:2],depth*trace[ref][2]/v[2])
                      for f in frames for v in [trace[f]]])
    coeff=np.linalg.lstsq(np.column_stack((times,times**2)),samples-target,rcond=None)[0]
    def path(f):
        t=f-ref
        return target+t*coeff[0]+t*t*coeff[1]
    # Continue the train back along its incoming tangent while it is off shot.
    t=frames[0]-ref
    entry_velocity=coeff[0]+2*t*coeff[1]
    m.parent=None
    m.animation_data_clear()
    m.delta_location=(0,0,0)
    m.rotation_mode='QUATERNION'
    m.rotation_quaternion=q0
    m.scale=scale
    start=frames[0]
    for f in [2310,*range(start,ref,4),ref]:
        m.location=path(start)+entry_velocity*(f-start) if f<start else path(f)
        m.keyframe_insert('location',frame=f)
    for fc in fcurves_of(m):
        for key in fc.keyframe_points:
            frame=key.co.x
            comp=fc.array_index
            vel=entry_velocity[comp] if frame<=start else coeff[0,comp]+2*(frame-ref)*coeff[1,comp]
            key.interpolation='BEZIER'
            key.handle_left_type=key.handle_right_type='FREE'
            key.handle_left=(frame-1,key.co.y-vel)
            key.handle_right=(frame+1,key.co.y+vel)
        fc.update()
    cache={}
    for child in m.children_recursive:
        if any(fc.data_path=='hide_render' for fc in fcurves_of(child)):
            fade_module(child,cache)
    residuals=[np.linalg.norm(camera.project(f,path(f))[:2]-trace[f][:2]) for f in frames]
    print('[world] module reprojection (median/max pixels)',np.round(np.percentile(residuals,[50,100]),1))


def nozzle_mount(scene,camera,root,trace):
    """Rigid local socket fit to plume-head bearings from all visible views."""
    corner=np.array([-12.,6.,-6.])
    rows=[]; rhs=[]
    for f,x,y,*rest in trace:
        if rest[-1]<.30:
            continue
        scene.frame_set(f)
        m=np.array(root.matrix_world)
        projection=camera.projection_matrix(f)@m
        dep=(projection@np.r_[corner,1.])[2]
        for i,v in enumerate([x,y]):
            eq=(projection[i]-v*projection[2])/dep
            rows.append(eq[:3])
            rhs.append(-eq[3])
    # Nozzle bell is mounted on the corner casting; permit an outboard elbow
    # but do not let nearly parallel bearings push it free into the bay.
    damping=2.8
    a=np.vstack([rows,np.eye(3)*damping])
    b=np.r_[rhs,corner*damping]
    return corner+np.clip(np.linalg.lstsq(a,b,rcond=None)[0]-corner,-3.7,3.7)


def gas_shell(obj):
    """Concentric optically thin shells approximate radial gas density."""
    verts=[];dens=[];faces=[]
    nx,ny=20,29
    for j in range(9):
        radial=(j+.5)/9
        for i,t in enumerate(np.linspace(0.,1.,ny)):
            envelope=(1-t)**1.12*min(t*18,1)**.75
            core=.28+.60*math.sin(math.pi*t)**.70
            for k in range(nx):
                a=math.tau*k/nx
                radius=radial*core*(1+.055*math.sin(13*t+3*a))
                verts.append((radius*math.cos(a)+.055*math.sin(9*t),
                              radius*math.sin(a)+.042*math.sin(11*t+.7),t))
                dens.append(.15*math.exp(-2.8*radial*radial)*envelope*(1+.17*math.sin(22*t+2*a+j*.2)))
                if i:
                    n=len(verts)-1;h=n-k+(k+1)%nx
                    faces.append((n-nx,h-nx,h,n))
    old=obj.data
    me=bpy.data.meshes.new(obj.name+' | axial gas density')
    me.from_pydata(verts,[],faces)
    me.update()
    attr=me.attributes.new(name='edge transmission',type='FLOAT',domain='POINT')
    attr.data.foreach_set('value',np.asarray(dens,dtype=np.float32))
    me.materials.append(old.materials[0])
    obj.data=me
    return me.materials[0]


def vents(scene,camera):
    from atmosphere import EARLY_JET,LATE_JET
    root=find(scene,'Cargo trajectory | near')
    nozzle_colour=bpy.data.materials.new('Locker | graphite correction nozzle')
    nozzle_colour.use_nodes=True
    p=nozzle_colour.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value=(.048,.058,.054,1)
    p.inputs['Metallic'].default_value=.61
    p.inputs['Roughness'].default_value=.52
    for label,trace,timing in [('Gas vent • release',EARLY_JET,
             [(2314,0),(2316,.025),(2318,.32),(2320,.78),(2322,1),
              (2324,.97),(2326,.78),(2328,.31),(2330,0)]),
            ('Gas vent • second correction',LATE_JET,
             [(2350,0),(2353,.01),(2354,.05),(2355,.57),(2356,.95),
              (2358,1),(2360,.90),(2362,.76),(2364,.54),(2366,.32),(2369,0)])]:
        jet=find(scene,label)
        socket=nozzle_mount(scene,camera,root,trace)
        dirs=[];lengths=[];radii=[]
        for f,x,y,tx,ty,width,strength in trace:
            scene.frame_set(f)
            rootmatrix=root.matrix_world.copy()
            pworld=rootmatrix@Vector(socket)
            d=camera.project(f,pworld)[2]
            start=camera.unproject(f,(x,y),d)
            tip=camera.unproject(f,(tx,ty),d)
            local=rootmatrix.inverted().to_3x3()@Vector(tip-start)
            if strength>=.70:
                dirs.append(np.array(local.normalized()))
            lengths.append(local.length)
            radii.append(width*d/camera.focal/rootmatrix.to_scale().x)
        direction=Vector(np.mean(dirs,axis=0)).normalized()
        nozzle=_B()
        base=Vector((-12,6,-6))
        mouth=Vector(socket)
        if (mouth-base).length>.1:
            nozzle.tube(base,mouth,.44,nozzle_colour,12)
        nozzle.tube(mouth-direction*.39,mouth+direction*.17,.50,nozzle_colour,16)
        bell=nozzle.finish(label+' | nozzle and elbow')
        bell.parent=root
        jet.animation_data_clear()
        jet.hide_render=False
        jet.parent=bell
        jet.matrix_parent_inverse=Matrix.Identity(4)
        jet.location=mouth+direction*.08
        jet.rotation_mode='QUATERNION'
        jet.rotation_quaternion=direction.to_track_quat('Z','Y')
        material=gas_shell(jet)
        for row,L,r in zip(trace,lengths,radii):
            jet.scale=(r,r,L)
            jet.keyframe_insert('scale',frame=row[0])
        smooth(jet)
        nt=material.node_tree
        nt.animation_data_clear()
        alpha=next(n for n in nt.nodes if n.type=='MATH').inputs[1]
        for f,k in timing:
            alpha.default_value=.44*k
            alpha.keyframe_insert('default_value',frame=f)
        smooth(nt)
    # The glint already has a measured seven-frame optical transmission decay.
    visibility(find(scene,'Optics • soft circular rim'))


def apply(scene):
    camera=Camera()
    camera.keys={k['f']:k for k in json.loads((HERE/'cam_fix.json').read_text())}
    camera.frames=np.array(sorted(camera.keys))
    calibration=json.loads((HERE/'camera_alignment.json').read_text())
    ratio=calibration['authored_depth_scale']
    depth=guide_section(scene,camera,calibration['entry_strands_world'])
    carrier(scene,camera,depth)
    shared_module(scene,camera,ratio)
    vents(scene,camera)
