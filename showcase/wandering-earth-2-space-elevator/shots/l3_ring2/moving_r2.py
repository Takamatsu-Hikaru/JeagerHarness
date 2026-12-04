"""World-space separation, coasting boosters and the close pass through the service yoke."""
import json
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
import sr
from assets.ring.fire import dim_pockets, fire_front
from sr.fx import _Graph, _combine, _cyl_coords, _over, _tube_mesh


def root(name):
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def coast(obj, p0, velocity, start, stop):
    obj.location = p0
    obj.keyframe_insert("location", frame=start)
    obj.location = Vector(p0) + Vector(velocity) * (stop - start)
    obj.keyframe_insert("location", frame=stop)
    for fc in obj.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation = "LINEAR"


def drift_arc(obj, keys):
    """Hermite tangents are in world units/frame. One transform drives an entire event."""
    for f, p, velocity in keys:
        obj.location = p
        obj.keyframe_insert("location", frame=f)
    for fc in obj.animation_data.action.fcurves:
        axis = fc.array_index
        for i, k in enumerate(fc.keyframe_points):
            f, p, velocity = keys[i]
            left = (f - keys[i-1][0]) / 3 if i else 1
            right = (keys[i+1][0] - f) / 3 if i+1 < len(keys) else 1
            k.interpolation = 'BEZIER'
            k.handle_left_type = k.handle_right_type = 'FREE'
            k.handle_left = (f-left, p[axis]-left*velocity[axis])
            k.handle_right = (f+right, p[axis]+right*velocity[axis])


def separation(cam, registration):
    # Absolute depth is set by the angular radius of the opening explosion.
    # Solve a quadratic flight in 3D against the film's centre and expansion.
    event = sr.fx.explosion('Continuing separation burst', (0,0,0), 1950, 85, 1.70, 73)
    dim_pockets(event)
    for lamp in (c.data for c in event.children if c.type == 'LIGHT'):
        for fc in lamp.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                k.co.y *= .021
                k.handle_left.y *= .021
                k.handle_right.y *= .021
    burst_keys = [
        (1980, (20.3383,-29.9146,-215.6888), (.3346,-.121,-2.3575)),
        (1988, (23.0865,-29.3858,-233.8304), (.3524,.2532,-2.178)),
        (2006, (29.4297,-24.8282,-273.0344), (.3524,.2532,-2.178)),
    ]
    event.scale = registration.to_scale()
    drift_arc(event, [(f, registration@Vector(p), registration.to_3x3()@Vector(v))
                      for f,p,v in burst_keys])
    # Detail inside the luminous gas shares the volume's flight. Its orientation
    # is fixed in space, including when the camera flies through the outer halo.
    front = fire_front('Curling separation front', event, seed=73)
    bpy.context.scene.frame_set(1983)
    front.rotation_euler = cam.matrix_world.to_quaternion().to_euler()
    front.scale = (1.60,1.92,1.60)
    front.data.materials[0].surface_render_method = 'DITHERED'
    front.data.materials[0].use_transparent_shadow = False


def vapour_streak(name, axis, length, radius, spread, opacity, seed, dissipation):
    """Optically thin, axial soot strands. Their cross-section stays attached in 3D."""
    obj = bpy.data.objects.new(name, _tube_mesh(name,length,radius,spread,rings=24,segs=32))
    bpy.context.scene.collection.objects.link(obj)
    obj.rotation_euler = axis.normalized().to_track_quat('Z','Y').to_euler()
    obj.visible_shadow = False
    mat = bpy.data.materials.new(name+' suspended vapour')
    mat.surface_render_method = 'BLENDED'
    mat.use_backface_culling = True
    obj.data.materials.append(mat)
    g = _Graph(mat)
    p = g.node('ShaderNodeTexCoord').outputs['Object']
    t = g.op('DIVIDE',g.components(p)[2],length)
    flow = g.drift(p,(0,0,-length*.008))
    lanes = _cyl_coords(g,flow,3.1,length*.63)
    noise = g.noise(lanes,1.3,2.4,.009,seed,.17)['Fac']
    fibres = g.ramp(noise,[(.22,.37),(.5,.76),(.76,1)],'Axial filaments')
    # Normalise inside the transverse plane. Raw normal·view tends to zero
    # along the axis and makes a near-axial wake look like an even grey rod.
    view = g.node('ShaderNodeVectorTransform')
    view.vector_type, view.convert_from, view.convert_to = 'VECTOR','WORLD','OBJECT'
    g.put(g.node('ShaderNodeNewGeometry').outputs['Incoming'],view.inputs[0])
    vx,vy = g.components(view.outputs['Vector'])[:2]
    px,py = g.components(p)[:2]
    lateral = g.vec('NORMALIZE',_combine(g,vx,vy,0))
    radial = g.vec('NORMALIZE',_combine(g,px,py,0))
    cosine = g.op('ABSOLUTE',g.vec('DOT_PRODUCT',lateral,radial))
    limb = g.ramp(cosine,[(0,0),(.25,.003),(.54,.035),(.74,.14),(.9,.54),(1,1)],'Feathered column and bright core')
    falloff = g.ramp(t,[(0,.26),(.035,.91),(.30,1),(.70,.74),(1,0)],'Cooling gas')
    surviving = g.node('ShaderNodeValue','Residual suspended gas').outputs[0]
    for f,amp in dissipation:
        surviving.default_value = opacity*amp
        surviving.keyframe_insert('default_value',frame=f)
    alpha = g.op('MULTIPLY',surviving,g.op('MULTIPLY',limb,g.op('MULTIPLY',fibres,falloff)))
    scattered = g.emission((.39,.45,.43,1),.9)
    g.put(_over(g,alpha,scattered),g.node('ShaderNodeOutputMaterial').inputs['Surface'])
    return obj


def spent_boosters(cam, scene_scale):
    # Three separate, coasting bells with a fixed world-space exhaust axis. The
    # film shows the residual wakes first, then the camera overtakes the bells.
    ref = 1991
    sleeve_template = next(o for o in bpy.context.scene.objects
                         if o.type == 'MESH' and o.name.startswith('booster_A1'))
    for i, (x, y, slope, width) in enumerate([
            (586,143,-.57,.15), (630,145,-.13,.16), (683,151,.20,.17)]):
        depth = (36.0 + 1.6*i)*scene_scale
        nozzle = sr.proj.unproject(cam, ref, (x,y), depth)
        near_tail = sr.proj.unproject(cam, ref, (x+510*slope,y+510), 5.6*scene_scale)
        axis = (near_tail-nozzle).normalized()
        end = sr.proj.unproject(cam, 1998, (x+58*slope,490), depth*.32)
        velocity = (end-nozzle)/(1998-ref)
        rig = root(f'Spent booster {i+1} trajectory')
        rig.scale = (scene_scale,)*3
        coast(rig, nozzle+velocity*(1980-ref), velocity, 1980, 2011)
        body = bpy.data.objects.new(f'Separated booster {i+1} sleeve and bell', sleeve_template.data)
        bpy.context.scene.collection.objects.link(body)
        body.parent = rig
        body.rotation_euler = (-axis).to_track_quat('Z','Y').to_euler()
        body.scale = (.047,)*3
        body.location = -axis*(6.65*.047)
        plume = sr.fx.jet(f'Spent bell {i+1} ignition', (0,0,0), axis,
                          .25,width*.68,(1,.42,.17),.28,81+i,
                          light=False, throat=False,
                          keys=[(1980,.15),(1987,1),(1992,.94),(2000,0)])
        plume.parent = rig
        gas = [(1982,.05),(1989,.92),(1991,1),(1995,.98 if i==1 else .47),(2001,0)]
        wake = vapour_streak(f'Spent bell {i+1} wake',axis,34,width*.72,1.1,.67 if i==1 else .51,31+i,gas)
        wake.parent = rig


def fragment_trajectory(cam):
    # Each observation is a film centroid and a depth estimated from the
    # angular diameter of one fixed-size burning nozzle. Solve one C1 quadratic
    # spline in world space against all rays, including the camera registration.
    traces = [
        (1989,681,156,164),(1995,683,159,156),(2000,681,204,146),
        (2005,683,204,133),(2010,687,207,119),(2020,696,214,96),
        (2025,698,230,87),(2035,699,249,66),(2040,713,274,57),
        (2045,725,309,48),(2050,743,351,40),(2055,755,411,31),
        (2060,787,528,24),(2065,839,677,18),
    ]
    start, stop = traces[0][0], traces[-1][0]
    duration = stop-start
    knots = (2005,2027,2042,2052,2061)
    def basis(f):
        t = (f-start)/duration
        h = np.maximum(0,(f-np.asarray(knots))/duration)
        return np.r_[1,t,t*t,h*h], np.r_[0,1,2*t,2*h]/duration
    a, b = [], []
    scene = bpy.context.scene
    for f,x,y,depth in traces:
        scene.frame_set(f)
        matrix = np.array(cam.matrix_world)
        lens = cam.data.lens*1280/cam.data.sensor_width
        # Reprojection expressed by two planes meeting along the viewing ray.
        planes = np.array([[1.,0.,(x-640)/lens],[0.,1.,(282-y)/lens],[0.,0.,-1.]]) @ matrix[:3,:3].T
        planes[:2] *= lens/depth
        planes[2] *= 10
        a.extend(np.kron(basis(f)[0],planes))
        b.extend(planes@matrix[:3,3] + (0,0,depth*10))
    coefficients = np.linalg.lstsq(a,b,rcond=None)[0].reshape(-1,3)
    keys = [(f, *(v@coefficients for v in basis(f))) for f in (start,*knots,stop)]
    _, p, velocity = keys[-1]
    keys.append((stop+25,p+25*velocity,velocity))
    return keys


def residual_ember(cam):
    ember = root('Ejected glowing fragment')
    drift_arc(ember, fragment_trajectory(cam))
    # The separated twin bells visibly emerge from the cold wake. It points
    # back into the ring while the burning fragment moves towards the lens.
    ref = 2060
    head = sr.proj.unproject(cam,ref,(787,528),24)
    tail = sr.proj.unproject(cam,ref,(707,182),41)
    axis = (tail-head).normalized()
    bpy.context.scene.frame_set(ref)
    right = cam.matrix_world.to_quaternion() @ Vector((1,0,0))
    front = cam.matrix_world.to_quaternion() @ Vector((0,0,1))
    template = next(o for o in bpy.context.scene.objects if o.type=='MESH' and o.name.startswith('booster_A1'))
    for i,sign in enumerate((-1,1)):
        body = bpy.data.objects.new('Split fragment oxidiser bell '+str(i),template.data)
        bpy.context.scene.collection.objects.link(body)
        body.parent = ember
        body.rotation_euler = axis.to_track_quat('Z','Y').to_euler()
        body.scale = (.074,)*3
        body.location = axis*(6.65*.074) + right*(sign*.104)
        wake = vapour_streak('Fragment cooling streak '+str(i),axis,24,.12,1.54,.39,91+i,
                             [(1989,.44),(2035,.96),(2061,1),(2070,0)])
        wake.parent = ember
        wake.location = right*(sign*.089) + axis*.26
    spill = sr.light.point('Fragment fire spill',front*.21,6,(1,.29,.075),.15)
    spill.data.use_shadow = False
    spill.parent = ember
    # Layer small jets around the broken nozzle. Their separate turbulent
    # profiles give a lumpy orange ember, still visible beside the climbing car.
    for i,(offset,direction,length,radius) in enumerate([
            ((-.035,0,0),(-.19,.42,-.92),.51,.067),
            ((.055,.031,-.033),(.31,.34,-.91),.32,.084),
            ((.019,.024,.012),(-.55,.14,-.82),.38,.060)]):
        flame = sr.fx.jet('Broken igniter tongue '+str(i),Vector(offset)*1.98,direction,
                          length*1.23,radius*1.3,(1,.24,.052),1.25,18+i,
                          spread=.80, core=.42, flicker=.26, light=False, throat=True)
        flame.parent = ember


def service_pass(cam):
    # The separation of the collar and its right-hand bearing at 2126/2127
    # fixes an 11.3-unit collar depth in the registered camera. A separate
    # 2128/2129 bearing track places the aft shoe at 7.9 on the last frame.
    fixture_scale = 3.63
    aft_scale = 3.44
    graphite = sr.mat.paint('Graphite guide frame',(.047,.067,.060),rough=.54,wear=.55)
    edge = sr.mat.metal_dark('Machined guide sill edge',rough=.41)
    bare = sr.mat.metal_bright('Burnished roller edges',rough=.40)
    group = root('Fixed exit service frame')
    scene = bpy.context.scene
    scene.frame_set(2126)
    orientation = cam.matrix_world.to_quaternion()
    frame = cam.matrix_world.copy()
    scale = fixture_scale
    def section(name, profile, depth, thickness, mat, bevel=.012):
        # Coordinates describe the distinct front faces at 2126; extrusion is
        # along the station's structure, and each web has a physical rear face.
        depth *= scale
        thickness *= scale
        verts = []
        for d in (depth,depth+thickness):
            for x,y in profile:
                verts.append(frame @ Vector(((x-640)*depth/1860.68,(282-y)*depth/1860.68,-d)))
        n = len(profile)
        # Screen Y points down. Order the front outward towards the view.
        if sum(x*profile[(i+1)%n][1]-y*profile[(i+1)%n][0]
               for i,(x,y) in enumerate(profile)) > 0:
            verts = verts[:n][::-1] + verts[n:][::-1]
        faces = [tuple(range(n)), tuple(range(2*n-1,n-1,-1))]
        faces += [(i,n+i,n+(i+1)%n,(i+1)%n) for i in range(n)]
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(verts,[],faces)
        mesh.materials.append(mat)
        obj = bpy.data.objects.new(name,mesh)
        scene.collection.objects.link(obj)
        obj.parent = group
        mod = obj.modifiers.new('Rolled metal lip','BEVEL')
        mod.width = bevel*scale
        mod.segments = 2
        obj.modifiers.new('Face normals','WEIGHTED_NORMAL')
    # Open web and its projecting, forked cheek. Gaps reveal the cable bundle.
    section('Left return web',[(-520,119),(412,33),(460,86),(424,139),(-520,248)],5.10,.42,graphite)
    section('Lower cross sill',[(-510,264),(415,182),(478,205),(455,243),(-506,356)],4.55,.55,graphite)
    section('Joint collar',[(360,-124),(456,-119),(492,182),(453,240),(410,246),(384,160)],2.98,.43,edge)
    section('Undercut transverse brace',[(428,249),(568,276),(604,308),(574,329),(435,289)],3.46,.31,graphite)
    section('Upper yoke cheek',[(572,-138),(722,-132),(683,56),(703,145),(671,236),(618,360),(582,354),(568,302)],3.36,.56,graphite)
    section('Bridge across opening',[(669,163),(1284,139),(1312,257),(1132,251),(1034,223),(706,224)],4.30,.51,graphite)
    section('Diagonal shoe',[(870,-142),(1031,-148),(1206,217),(1189,355),(1117,427),(1063,314)],3.08,.64,edge)
    section('Lower diagonal strut',[(641,310),(673,289),(1115,362),(1101,388)],3.92,.19,graphite)
    section('Steel lip on transverse sill',[(-513,144),(386,49),(393,60),(-515,159)],5.09,.07,edge,.004)
    section('Polished cut edge',[(583,-38),(598,-67),(579,86),(566,111)],3.35,.06,bare,.003)
    # The second jaw has a different depth; it is still passing at the cut.
    scene.frame_set(2129)
    frame = cam.matrix_world.copy()
    scale = aft_scale
    section('Aft shoe casting',[(717,589),(760,470),(798,430),(809,354),(841,303),
             (910,313),(924,328),(1020,308),(1098,283),(1195,289),(1223,268),
             (1268,306),(1330,385),(1360,658)],2.3,.80,graphite,.023)
    section('Aft shoe bevel',[(815,372),(826,308),(853,282),(905,300),(912,316),
            (854,307),(840,332),(833,375)],2.28,.17,edge,.009)
    section('Upper shoe retaining lip',[(912,310),(1058,284),(1134,281),(1150,294),
            (1057,301),(923,327)],2.27,.045,edge,.005)
    section('Stepped cheek at aft jaw',[(982,383),(1046,364),(1105,367),(1144,407),
            (1135,478),(1108,501),(1009,511),(987,490)],2.24,.085,graphite,.009)
    section('Aft jaw return rib',[(1222,307),(1237,302),(1287,390),(1295,448),
            (1279,457),(1264,396)],2.23,.11,edge,.007)
    for i in range(4):
        roller = sr.geo.cyl('Aft shoe exposed bearing',.049*scale,.105*scale,
                            frame@(Vector(((1140+28*i-640)*2.3/1860.68,-.025,-2.27))*scale),
                            (0,0,0),verts=16,bevel=.007*scale,mat=edge)
        roller.rotation_euler = orientation.to_euler()
        roller.parent = group
    # The film's grazing light picks out the jaw bevels as the camera passes
    # through the cross-frame. The sockets and open slots retain deep shadow.
    collection = bpy.data.collections.new('Service yoke light receivers')
    bpy.context.scene.collection.children.link(collection)
    for obj in group.children:
        collection.objects.link(obj)
    for label,ref,offset,aim,size,power,rgb in [
        ('Service frame blue-grey bounce',2126,(-1.85,1.38,-.72),(.02,0,-3.40),1.76,14.2,(.65,.83,.89)),
        ('Service frame grazing edge',2127,(1.62,1.85,-2.82),(.12,-.04,-3.02),.74,21.6,(.84,.94,.96)),
        ('Aft jaw side bounce',2129,(-.86,.71,-.37),(.41,-.20,-2.32),1.12,4.7,(.73,.84,.85)),
    ]:
        scene.frame_set(ref)
        basis = cam.matrix_world
        scale = aft_scale if ref==2129 else fixture_scale
        lamp = sr.light.area(label,basis@(Vector(offset)*scale),basis@(Vector(aim)*scale),
                             size*scale,power*scale**2,rgb)
        lamp.light_linking.receiver_collection = collection
    # The camera focuses down the cables as foreground steel sweeps by.
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = 65
    for f, aperture in ((1980,60),(2116,60),(2123,14),(2129,5.6)):
        cam.data.dof.aperture_fstop = aperture
        cam.data.dof.keyframe_insert('aperture_fstop',frame=f)


def effects(cam):
    registration = Matrix(json.loads(Path(__file__).with_name('camera_fix.json').read_text())['fx_matrix'])
    separation(cam,registration)
    spent_boosters(cam,registration.to_scale().x)
    residual_ember(cam)
    service_pass(cam)
