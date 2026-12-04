"""Register the station survey and moving transfer hardware in one metric frame."""
import json
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
from sr.kit import _B
from sr.util import fcurves_of

from solve_space import Camera

HERE = Path(__file__).resolve().parent
TUGS = (
    ('independent approaching lower carriage','lower_carriage.chamfer',
     [2402,2418,2426,2432,2440,2446,2452,2460,2466,2470,2474]),
    ('aft service case approach','aft_deck.case_left',
     [2416,2430,2441,2448,2453,2460,2466,2470,2474]),
)


def find(scene, prefix):
    return next(ob for ob in scene.objects if ob.name.startswith(prefix))


def smooth_keys(ob):
    for curve in fcurves_of(ob):
        for key in curve.keyframe_points:
            key.interpolation = 'BEZIER'
            key.handle_left_type = key.handle_right_type = 'AUTO_CLAMPED'
        curve.update()


def erase_keys(ob, paths):
    for curve in list(fcurves_of(ob)):
        if curve.data_path in paths:
            ob.animation_data.action.fcurves.remove(curve)


def key_pose(ob, f, loc, q, last):
    if last is not None:
        q.make_compatible(last)
    ob.rotation_mode = 'QUATERNION'
    ob.location, ob.rotation_quaternion = loc, q
    for prop in ('location','rotation_quaternion'):
        ob.keyframe_insert(prop, frame=f)
    return q.copy()


def camera_basis(camera, f):
    c, q = camera.pose(f)
    return Vector(c), Matrix(q.tolist()).to_quaternion()


def relocate(old, new, f, ratio, point, orientation):
    a, qa = camera_basis(old, f)
    b, qb = camera_basis(new, f)
    twist = qb @ qa.inverted()
    return b + ratio*(twist @ (point-a)), twist @ orientation


def lock_station(scene, transform):
    root = find(scene, 'station background solve')
    root.animation_data_clear()
    root.location = transform['translation']
    root.rotation_mode = 'QUATERNION'
    root.rotation_quaternion = Matrix(transform['rotation']).to_quaternion()
    root.scale = (transform['scale'],)*3


def guide_strands(scene, camera, lines):
    # These four cross-sections were bundle-adjusted with the camera and
    # static deck landmarks. Extend each measured 3-D line through the shaft.
    root = find(scene, 'entry tether pair')
    root.animation_data_clear()
    root.matrix_basis = Matrix.Identity(4)
    obj = find(scene, 'entry bright guide strands')
    mats = list(obj.data.materials)
    builder = _B()
    side_axis = camera.pose(2310)[1][:,0]
    for (a,b), width in zip(np.asarray(lines), [3.6,1.85,2.6,1.3]):
        ends = (a-6*(b-a), b+6*(b-a))
        strand_depth = camera.project(2310,(a+b)*.5)[2]
        radius = width*strand_depth/camera.focal
        for offset, size, tag in [(-1.3,.62,'wire'),(0,1,'lip'),(1.35,.32,'coldrolled'),(2.7,.43,'structure')]:
            mat = next(m for m in mats if m.name.startswith('eva_station_'+tag))
            side = side_axis*offset*radius
            builder.tube(ends[0]+side, ends[1]+side, radius*size,mat,12)
    out = builder.finish('Surveyed entry guide strands')
    obj.data = out.data
    bpy.data.objects.remove(out,do_unlink=True)


def tugs(scene, old, new, ratio):
    for root_name, anchor_name, frames in TUGS:
        ob, anchor = find(scene,root_name), scene.objects['anchor:'+anchor_name]
        scene.frame_set(2474)
        scale = ob.scale.x
        pivot = ob.matrix_world.inverted() @ anchor.matrix_world.translation
        parts = []
        for f in frames:
            scene.frame_set(f)
            p,q = relocate(old, new, f, ratio*scale/ob.scale.x,
                           anchor.matrix_world.translation, ob.matrix_world.to_quaternion())
            parts.append((f,p,q))
        # Use translation along depth to produce the measured growth. The hardware
        # keeps its physical dimensions at every frame, including the final stitch.
        ob.animation_data_clear()
        ob.scale = (scale*ratio,)*3
        last = None
        f0, p0, q0 = parts[0]
        f1, p1, _ = parts[1]
        lead = p0 + (p1-p0)*((2310-f0)/(f1-f0))
        for f,p,q in [(2310,lead,q0.copy()),*parts]:
            last = key_pose(ob, f, p-q@(pivot*(scale*ratio)), q, last)
        smooth_keys(ob)


def spindle(scene, old, new, ratio):
    from atmosphere import SPINDLE
    pivot, body = find(scene,'Spindle • end-over-end'), find(scene,'Spindle • nickel')
    erase_keys(body, {'hide_render','hide_viewport'})
    body.hide_render = body.hide_viewport = False
    # Opaque sleeves share one release/occlusion envelope. The last frames
    # pass behind the oncoming station equipment.
    for slot in body.material_slots:
        mat = slot.material.copy()
        slot.link = 'OBJECT'
        slot.material = mat
        nt = mat.node_tree
        output = next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
        shader = output.inputs['Surface'].links[0].from_socket
        mix = nt.nodes.new('ShaderNodeMixShader')
        nt.links.new(nt.nodes.new('ShaderNodeBsdfTransparent').outputs[0],mix.inputs[1])
        nt.links.new(shader,mix.inputs[2])
        nt.links.new(mix.outputs[0],output.inputs['Surface'])
        for f, value in [(2416,0),(2423,1),(2464,1),(2471,0)]:
            socket = mix.inputs[0]
            socket.default_value = value
            socket.keyframe_insert('default_value',frame=f)
    # Recover the distance from the sleeve diameter and rotate the tapered tool
    # from its two endpoint bearings. The material and the tool now have one size.
    frames = [row[0] for row in SPINDLE]
    scene.frame_set(2431)
    width = pivot.scale.x
    parts = []
    for f in frames:
        scene.frame_set(f)
        factor = ratio*width/pivot.scale.x
        p,q = relocate(old,new,f,factor,pivot.matrix_world.translation,
                       pivot.matrix_world.to_quaternion())
        parts.append((f,p,q))
    pivot.animation_data_clear()
    pivot.scale = (ratio*width, ratio*width, ratio*width/1.10)
    last = None
    for i,(f,p,q) in enumerate(parts):
        if i not in (0,len(parts)-1):
            p = p*.50 + (parts[i-1][1]+parts[i+1][1])*.25
        last = key_pose(pivot,f,p,q,last)
    smooth_keys(pivot)


def lighting(scene, old, new, ratio):
    for ob in [o for o in scene.objects if o.type=='LIGHT']:
        light = ob.data
        if light.type == 'SUN':
            samples = list(range(2310,2355,5))+[2354,2356]+list(range(2360,2475,5))+[2474]
            poses = []
            for f in samples:
                scene.frame_set(f)
                _,q = relocate(old,new,f,1,Vector((0,0,0)),ob.matrix_world.to_quaternion())
                poses.append((f,q))
            ob.animation_data_clear()
            ob.rotation_mode = 'QUATERNION'
            last = None
            for f,q in poses:
                if last is not None:
                    q.make_compatible(last)
                ob.rotation_quaternion = q
                ob.keyframe_insert('rotation_quaternion',frame=f)
                last = q.copy()
            smooth_keys(ob)
            continue
        if not ob.parent:
            scene.frame_set(2427)
            p,q = relocate(old,new,2427,ratio,ob.matrix_world.translation,ob.matrix_world.to_quaternion())
            ob.location = p
            ob.rotation_mode = 'QUATERNION'
            ob.rotation_quaternion = q
            if light.type=='AREA':
                light.size *= ratio
                light.size_y *= ratio
        light.cutoff_distance *= ratio
        curves = [fc for fc in fcurves_of(light) if fc.data_path=='energy']
        if curves:
            for curve in curves:
                for pt in curve.keyframe_points:
                    pt.co.y *= ratio**2
                    pt.handle_left.y *= ratio**2
                    pt.handle_right.y *= ratio**2
                curve.update()
        else:
            light.energy *= ratio**2


def apply(scene):
    cfg = json.loads((HERE/'camera_alignment.json').read_text())
    old, new = Camera(), Camera()
    new.keys = {k['f']:k for k in json.loads((HERE/'cam_fix.json').read_text())}
    new.frames = np.array(sorted(new.keys))
    ratio = cfg['authored_depth_scale']
    lock_station(scene, cfg['station_to_world'])
    guide_strands(scene,new,cfg['entry_strands_world'])
    tugs(scene,old,new,ratio)
    spindle(scene,old,new,ratio)
    lighting(scene,old,new,ratio)
