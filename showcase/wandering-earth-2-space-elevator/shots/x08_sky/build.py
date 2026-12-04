"""Three ascending SEV-02s. All distances in metres in the fixed ground camera's world."""
import math
import os
import sys

sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
F0, F1 = 1069, 1146
FOCAL = 1088.0
SUN_ROT = (61, 0, -23)
# Low-pass samples of the original vanishing-point pitch solve (degrees).
PITCH = [(1069,11.58),(1073,14.10),(1077,16.63),(1081,19.35),
         (1085,21.10),(1089,23.78),(1093,26.57),(1097,29.74),
         (1101,32.45),(1105,35.13),(1109,38.27),(1113,41.1),
         (1117,43.34),(1121,45.35),(1125,47.36),(1129,48.91),
         (1133,50.66),(1137,52.34),(1141,53.51),(1146,54.95)]
# Body centres in the source. Distances of the two end observations set the
# absolute scale and rake of each lane. Intermediate rays determine only travel.
LANES = [
    ("Express", 640, 1740, -52, [
        (1069,660,307),(1077,669,302),(1085,672,292),(1095,673,283),
        (1104,670,276),(1115,663,269),(1125,656,265),(1135,647,273),(1146,643,287)]),
    ("East", 1960, 2540, -55, [
        (1115,916,60),(1122,950,158),(1128,987,240),(1135,1018,331),(1146,1065,450)]),
    ("Outer", 1910, 2570, -6, [
        (1108,751,87),(1115,794,243),(1122,840,370),(1128,885,474),(1131,901,514)]),
]
GROUND = -12.0
TOP = 22000.0
TOWER_CAP = 38.0
BELLY = Vector((0,0,-9))
GRADE = dict(glow=.22, grade="day_haze", vignette=.12, grain=.006,
             exposure=.02, saturation=1.08)


def camera():
    cam = sr.cam.make("Ground camera", lens=30.6, sensor=36)
    cam.data.clip_end = 60000
    cam.data.clip_start = .5
    sr.cam.set_keys(cam, [{"f":f, "loc":(0,0,0),
                           "look":(0,math.cos(math.radians(p)),math.sin(math.radians(p)))}
                          for f,p in PITCH])
    return cam


def daylight(sc):
    world = sr.sky.daylight(SUN_ROT, haze=.5, strength=1)
    nt = world.node_tree
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    src = bg.inputs["Color"].links[0].from_socket
    flat = nt.nodes.new("ShaderNodeMixRGB")
    flat.inputs[0].default_value = .97
    flat.inputs[2].default_value = (.22, .89, 1.18, 1)
    nt.links.new(src, flat.inputs[1])
    directions = nt.nodes.new("ShaderNodeTexCoord")
    separate = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(directions.outputs["Generated"],separate.inputs[0])
    haze = nt.nodes.new("ShaderNodeMapRange")
    haze.inputs["From Min"].default_value = .24
    haze.inputs["From Max"].default_value = .86
    haze.inputs["To Max"].default_value = .26
    nt.links.new(separate.outputs["Z"],haze.inputs["Value"])
    scatter = nt.nodes.new("ShaderNodeMixRGB")
    scatter.label = "Soft daylight scattered through the high layers"
    scatter.inputs[2].default_value = (.95,1.19,1.31,1)
    nt.links.new(haze.outputs[0],scatter.inputs[0])
    nt.links.new(flat.outputs[0],scatter.inputs[1])
    nt.links.new(scatter.outputs[0],bg.inputs["Color"])
    sr.light.sun("Sun on corner pods", SUN_ROT, 7.4, rgb=(1,.94,.84), angle_deg=3.2)


def bearing(cam, f, x, y):
    bpy.context.scene.frame_set(f)
    local = Vector(((x-640)/FOCAL, (282-y)/FOCAL, -1))
    return np.asarray(cam.matrix_world.to_quaternion() @ local)


def fit_lane(cam, marks, near, far):
    """Find the best great-circle plane, and a straight rail within that plane."""
    rays = np.stack([bearing(cam,*m) for m in marks])
    normal = np.linalg.svd(rays, full_matrices=False)[2][-1]
    rays -= np.outer(rays @ normal, normal)
    start, end = near*rays[0], far*rays[-1]
    direction = (end-start)/np.linalg.norm(end-start)
    travel = []
    for (frame, _, _), ray in zip(marks, rays):
        # Intersection with measured viewing ray in the fitted plane.
        dist = np.linalg.lstsq(np.column_stack((direction, -ray)), -start, rcond=None)[0][0]
        travel.append((frame,float(dist)))
    # Continue outside the field of view. Before entry use a smooth positive
    # powered climb, which keeps the distant car aloft behind the lower sky.
    if travel[0][0] > F0:
        f, s = travel[0]
        entry_speed = (travel[1][1]-s)/(travel[1][0]-f)
        for dt in (9, 20, f-F0):
            travel.append((f-dt,s-entry_speed*16*(1-math.exp(-dt/16))))
        travel.sort()
    if travel[-1][0] < F1:
        f,s = travel[-1]
        rate = (s-travel[-2][1])/(f-travel[-2][0])
        travel.append((F1,s+rate*(F1-f)))
    assert all(b[1]>a[1] for a,b in zip(travel,travel[1:]))
    return Vector(start), Vector(direction), travel


def at_height(point, axis, height):
    return point + axis*((height-point.z)/axis.z)


def tower(cap):
    white = sr.mat.paint("Guide tower ceramic", (.77,.78,.73), rough=.48, wear=.12)
    edge = sr.mat.metal_bright("Guide tower collars")
    for i,q in enumerate(cap):
        base = Vector((q.x,q.y,GROUND))
        sr.geo.tube(f"Tower leg {i+1}",base,q,1.8,verts=16,mat=white)
        sr.geo.tube(f"Tower collar {i+1}",q-Vector((0,0,1.7)),q+Vector((0,0,.6)),2.2,mat=edge)
        sr.geo.tube(f"Tower top frame {i+1}",q,cap[(i+1)%4],1.05,verts=8,mat=white)


def empty(name, parent=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    return obj


def travel_driver(owner, prop, index, slider, expression):
    curve = owner.driver_add(prop, index)
    driver = curve.driver
    var = driver.variables.new()
    var.name = "s"
    var.type = "SINGLE_PROP"
    var.targets[0].id = slider
    var.targets[0].data_path = "location.z"
    driver.expression = expression


def mount_pod(children, root, pod, guide_rel, slider, spread):
    # The four fixed chords get slightly closer together halfway up the span.
    # Each entire corner assembly slides that small distance on its neck.
    shoe = empty(root.name+" sliding corner "+pod, root)
    for name in ("pod_"+pod,"pod_markings_"+pod,"guide_"+pod,
                 "booster_"+pod+"1","booster_"+pod+"2"):
        part = children[name]
        part.parent = shoe   # shoe starts at the asset origin
    for i, offset in enumerate(guide_rel[:2]):
        travel_driver(shoe,"location",i,slider,f"{offset}*({spread}-1)")
    return shoe


def flight_keel(parts):
    # The launch configuration shows a deeper keel, with a stowed equipment
    # pallet directly against its foot. Transform the actual shared asset parts
    # around their mating surfaces; each loaded mesh remains intact.
    sill, old_foot = -1.8, -13.4
    depth = 1.72
    new_foot = sill+(old_foot-sill)*depth
    keel = (Matrix.Translation((0,0,sill)) @ Matrix.Diagonal(Vector((1.04,1.52,depth,1)))
            @ Matrix.Translation((0,0,-sill)))
    pallet = (Matrix.Translation((0,0,new_foot+1.6)) @ Matrix.Diagonal(Vector((.84,1.14,.47,1)))
              @ Matrix.Translation((0,0,-old_foot)))
    for name in ("belly","belly_seams","belly_markings_py","belly_markings_ny"):
        parts[name].matrix_basis = keel @ parts[name].matrix_basis
    machinery = parts["underside_machinery"]
    machinery.matrix_basis = pallet @ machinery.matrix_basis


def climb(cam, spec, index):
    label, near, far, azimuth, marks = spec
    origin, axis, travel = fit_lane(cam, marks, near, far)
    lane = empty(label+" cable bundle")
    lane.location = origin
    lane.rotation_mode = 'QUATERNION'
    lane.rotation_quaternion = Vector((0,0,1)).rotation_difference(axis)
    slider = empty(label+" rail travel",lane)
    for frame,dist in travel:
        slider.location.z = dist
        slider.keyframe_insert("location",index=2,frame=frame)
    for key in slider.animation_data.action.fcurves[0].keyframe_points:
        key.handle_left_type = key.handle_right_type = 'AUTO_CLAMPED'

    platform = empty(label+" carriage alignment",slider)
    platform.rotation_mode = 'QUATERNION'
    pitch = (-8,-24,-14)[index]
    attitude = Quaternion((1,0,0),math.radians(pitch))
    platform.rotation_quaternion = lane.rotation_quaternion.inverted() @ attitude
    turn = empty(label+" guide heading",platform)
    # In plan, corresponding endpoints are rotated by theta. At distance
    # fraction t each straight chord intersects (1-t)*P + t*R(theta)*P.
    # Its polar angle is the heading and its modulus the corner spacing.
    theta = math.radians(azimuth if index==0 else 0)
    span = travel[-1][1]
    t = f"(s/{span})"
    x = f"(1+{math.cos(theta)-1:.12f}*{t})"
    y = f"({math.sin(theta):.12f}*{t})"
    spread = f"sqrt({x}**2+{y}**2)"
    if index==0:
        travel_driver(turn,"rotation_euler",2,slider,f"atan2({y},{x})")
    else:
        turn.rotation_euler.z = math.radians(azimuth)

    root = sr.asset.load("car",name=label+" SEV-02",scale=(1,1.48,1) if index==0 else (1.16,1.58,1.16))
    root.parent = turn
    root.location = -(root.scale*BELLY)
    children = {ob.name.split(".")[0]:ob for ob in root.children_recursive}
    flight_keel(children)
    anchor = empty("anchor:"+label.lower()+".belly",root)
    anchor.location = BELLY
    scene = bpy.context.scene
    scene.frame_set(marks[0][0])
    line_mat = sr.mat.paint(label+" guide steel", (.045,.068,.081),rough=.8,wear=0)
    feet = []
    for i,pod in enumerate("ABCD"):
        guide = children["guide_"+pod]
        if index==0:
            mount_pod(children,root,pod,guide.location.copy(),slider,spread)
            bpy.context.view_layer.update()
        # Read the ends of this particular straight rope from the layout of
        # the real guide mouths. All intermediate contacts follow the chord.
        scene.frame_set(marks[0][0])
        p0 = guide.matrix_world.translation.copy()
        scene.frame_set(marks[-1][0])
        p1 = guide.matrix_world.translation.copy()
        strand = (p1-p0).normalized()
        scene.frame_set(marks[0][0])
        foot = at_height(p0,strand,GROUND)
        feet.append((foot,strand))
        sr.geo.tube(label+" guide "+pod,foot,at_height(foot,strand,TOP),
                    .38 if index==0 else .17,verts=8,mat=line_mat)
        # Swivel the barrel at its mouth around the stationary running cable.
        # The carriage heading is around the base plate normal; sleeve direction
        # is supplied by the world-space strand for the whole ride.
        barrel = children["pod_sleeve_"+pod]
        scene.frame_set(marks[0][0])
        rest = barrel.matrix_world.copy()
        hinge = empty(label+" swivel "+pod)
        follow = hinge.constraints.new('COPY_LOCATION')
        follow.target = guide
        bpy.context.view_layer.update()
        local_up = (root.matrix_world.to_3x3() @ Vector((0,0,1))).normalized()
        swivel = local_up.rotation_difference(strand).to_matrix().to_4x4()
        barrel.parent = hinge
        barrel.matrix_parent_inverse.identity()
        barrel.matrix_basis = swivel @ Matrix.Translation(-p0) @ rest
        nozzle = children["nozzle_"+pod+"1"]
        jet = sr.fx.jet(label+" plume "+pod,(0,0,0),(0,0,1),
                        length=12 if index==0 else 6,radius=2.05, strength=5.8,seed=17*index+i,
                        spread=.55,core=1.3,streaks=.7,flicker=.08,light=index==0,
                        light_power=.022,tail=60 if index==0 else 2,
                        tail_rgb=(.87,.93,.96),tail_density=.98 if index==0 else .45,
                        tail_spread=1.75)
        jet.parent = nozzle
    if index==0:
        tower([at_height(foot,strand,TOWER_CAP) for foot,strand in feet])
    print(label,"upward axis",tuple(axis),"travel",travel,flush=True)


def main():
    sc = sr.scene.reset("x08_sky",F0,F1)
    cam = camera()
    daylight(sc)
    from support_fix import add_suspension_cables
    from clouds_fix import setup_clouds
    add_suspension_cables()
    setup_clouds(sc)
    for index,spec in enumerate(LANES):
        climb(cam,spec,index)
    sr.comp.setup(sc,**GRADE)
    tree = sc.node_tree
    output = next(n for n in tree.nodes if n.type=="COMPOSITE")
    source = output.inputs["Image"].links[0].from_socket
    optics = tree.nodes.new("CompositorNodeBlur")
    optics.label = "Daylight lens diffusion"
    optics.filter_type = "GAUSS"
    optics.size_x = optics.size_y = 2
    tree.links.new(source,optics.inputs[0])
    tree.links.new(optics.outputs[0],output.inputs["Image"])
    sc.frame_set(F0)
    sr.scene.save(os.path.join(HERE,"scene.blend"))


if __name__=="__main__":
    main()
