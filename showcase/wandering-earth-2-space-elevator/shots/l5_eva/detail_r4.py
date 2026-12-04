"""The overhead carrier at entry and the release mechanism on the curved guideway."""
import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr

import json
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from sr.kit import _B
from solve_space import Camera

HERE = Path(__file__).resolve().parent
ENTRY_DEPTH = 330
ENTRY_DRIFT = [(2310,0,0),(2311,14,-39),(2312,21,-60),(2314,28,-113),
               (2316,42,-172),(2319,66,-290)]
COVER_STATIONS = [(533,359,46,-17),(577,345,44,-19),(621,325,44,-22),
                  (665,303,50,-25),(713,277,48,-26),(761,251,54,-28)]


def part(scene, prefix):
    return next(obj for obj in scene.objects if obj.name.startswith(prefix))


def metal(name, rgb, metallic, roughness):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (*rgb, 1)
    bsdf.inputs['Metallic'].default_value = metallic
    bsdf.inputs['Roughness'].default_value = roughness
    return material


def traced_plate(builder, face, back, material):
    layers = [[builder.bm.verts.new(pt) for pt in layer] for layer in (face, back)]
    front, rear = layers
    loops = [front, rear[::-1]]
    loops.extend([front[i-1], rear[i-1], rear[i], front[i]] for i in range(len(front)))
    for loop in loops:
        builder.bm.faces.new(loop).material_index = builder.mi(material)


def opening(scene):
    cam = scene.camera
    focal = cam.data.lens * 1280 / cam.data.sensor_width
    pixel = ENTRY_DEPTH / focal
    nt = scene.node_tree
    for frame in (2310, 2311):
        for node, socket, value in [('exposure',1,-.18),('Black first frame',0,0),
                                   ('Faint green in the space blacks',0,1)]:
            inp = nt.nodes[node].inputs[socket]
            inp.default_value = value
            inp.keyframe_insert('default_value', frame=frame)
    scene.render.dither_intensity = 1
    scene.render.keyframe_insert('dither_intensity', frame=2310)

    graphite = metal('Entry carrier | green black casting', (.0011,.0024,.0021), .17,.57)
    graphite.node_tree.nodes.get('Principled BSDF').inputs['Specular IOR Level'].default_value=.09
    trim = metal('Entry carrier | flanged edges', (.019,.026,.022), .35,.42)
    alloy = metal('Entry carrier | cast latch and piston', (.43,.45,.39), .57,.26)
    body = _B()

    def plate(points, front, depth, mat):
        traced_plate(body, [(x,-y,front) for x,y in points],
                     [(x,-y,front-depth) for x,y in points], mat)

    def tube(points, radius, mat):
        pts = [(x,-y,z) for x,y,z in points]
        for p,q in zip(pts,pts[1:]):
            body.tube(p,q,radius,mat,12)

    # The underside is a transverse channel. The latch is ahead of the web
    # and its keeper hangs below the lower flange in the 2310 silhouette.
    plate([(569,171),(1069,127),(1071,146),(1020,166),(638,192),(578,201)], 0,31,graphite)
    tube([(577,190,1),(818,171,1),(1066,143,1)],2.5,trim)
    plate([(749,106),(797,99),(928,98),(958,138),(917,157),(731,168)],7,24,graphite)
    for x,y,h in [(753,115,36),(784,110,30),(903,109,29),(931,115,24)]:
        tube([(x,y,8),(x-10,y+h,10)],4,trim)
        body.sphere(4.5,(x,-y,9),alloy,12,6)
    tube([(787,111,11),(907,103,10)],3.9,alloy)
    tube([(790,120,11),(897,113,11)],2.2,trim)
    tube([(803,143,10),(805,170,10),(887,167,10),(889,136,10)],4,graphite)
    tube([(808,178,0),(810,216,3),(879,210,3),(880,174,0)],3.4,trim)
    plate([(430,-11),(604,-12),(596,12),(572,20),(490,10),(449,15)],14,23,alloy)
    tube([(468,0,14),(527,31,14),(561,48,13),(560,128,13),(551,143,12)],4.5,alloy)
    tube([(450,11,4),(466,29,4),(531,62,9),(548,80,9)],2.8,trim)
    ob = body.finish('Overhead carrier | latch spindle and lower keeper')
    ob.parent = cam
    ob.scale = (pixel,)*3
    for f,x,y in ENTRY_DRIFT:
        ob.location = ((x-640)*pixel,(282-y)*pixel,-ENTRY_DEPTH)
        ob.keyframe_insert('location',frame=f)
    ob.hide_render = False
    ob.keyframe_insert('hide_render',frame=2310)
    ob.hide_render = True
    ob.keyframe_insert('hide_render',frame=2320)

    # Broad guide strands are behind the narrow tether highlights.
    bg = _B()
    shade = metal('Entry guides | shadowed green sheath',(.0007,.0018,.0014),.04,.81)
    guide_bsdf=shade.node_tree.nodes.get('Principled BSDF')
    guide_bsdf.inputs['Specular IOR Level'].default_value=.055
    guide_bsdf.inputs['Emission Color'].default_value=(.00072,.0018,.0014,1)
    guide_bsdf.inputs['Emission Strength'].default_value=.8
    for x,w,tilt,z in [(442,34,5,-51),(608,68,-8,-65),(758,22,3,-34),
                       (865,74,12,-74),(1008,59,23,-45),(1244,61,28,-50)]:
        bg.tube((x,220,z),(x+tilt,-790,z),w,shade,24)
    wires = bg.finish('Entry | shadowed vertical guide bundles')
    wires.parent = cam
    wire_pixel = pixel*2.0
    wires.scale = (wire_pixel,)*3
    for f,x in [(2310,0),(2320,142),(2330,315),(2340,465),(2350,626),(2364,861),(2380,1150)]:
        wires.location = ((x-640)*wire_pixel,282*wire_pixel,-2*ENTRY_DEPTH)
        wires.keyframe_insert('location',frame=f)


def replace_shape(obj, builder):
    mesh_obj = builder.finish(obj.name.split(' | ')[-1]+' fittings')
    obj.data = mesh_obj.data
    bpy.data.objects.remove(mesh_obj,do_unlink=True)


def release_wrist(scene):
    alloy = metal('Release | satin nickel forgings',(.63,.65,.61),.53,.24)
    pin = metal('Release | bright pin lands',(.79,.83,.76),.67,.16)
    graphite = metal('Release | oxidised hinges',(.052,.061,.054),.45,.41)
    rubber = metal('Release | servo return hose',(.047,.058,.051),.06,.61)

    def bearing(b,x,z,r,front=.083):
        # Pin axes face the viewer. The small dark recess separates the
        # polished captive washer from the shoulder of the casting.
        for y1,y2,k,mat in [(-.05,front-.015,1,graphite),(front-.015,front,.93,alloy),
                             (front,front+.005,.69,pin),(front+.005,front+.012,.24,graphite)]:
            b.tube((x,y1,z),(x,y2,z),r*k,mat,24)

    def hose(b,points,radius,mat):
        for start,end in zip(points,points[1:]):
            b.tube(start,end,radius,mat,12)
        for center in points[1:-1]:
            b.sphere(radius,center,mat,12,6)

    def cheek(b,points,width,face,mat):
        # Local Z runs from the last bearing to the tip. X spans the fork.
        traced_plate(b, [(x,face,z) for x,z in points],
                     [(x,face-width,z) for x,z in points],mat)

    def forging(b,sections,mat):
        # A rounded casting bulges around the bearing and tapers into a shank.
        rings=[]
        for x,y,z,rx,ry in sections:
            rings.append([b.bm.verts.new((x+rx*math.cos(i*math.tau/20),
                                          y+ry*math.sin(i*math.tau/20),z)) for i in range(20)])
        faces=[rings[0][::-1],rings[-1]]
        for low,high in zip(rings,rings[1:]):
            faces.extend([[low[i-1],low[i],high[i],high[i-1]] for i in range(20)])
        for loop in faces:
            b.bm.faces.new(loop).material_index=b.mi(mat)

    arm = part(scene,'Release manipulator | hydraulic wrist')
    b = _B()
    outline=[(-.092,.02),(-.087,.12),(-.040,.35),(-.036,.65),(-.078,.88),
             (-.071,.97),(.026,1),(.073,.92),(.027,.66),(.030,.46),(.073,.19),(.081,.07)]
    for y in (-.022,.052):
        cheek(b,outline,.034,y,alloy)
    hose(b,[(.043,.005,.04),(.139,.009,.23),(.161,.013,.47),(.139,.01,.70),
            (.078,.009,.88),(.044,.008,.95)],.02,rubber)
    b.tube((-.015,.066,.14),(-.04,.065,.55),.033,graphite,16)
    b.tube((-.04,.065,.53),(-.035,.06,.85),.017,pin,16)
    for z in (.18,.46,.54):
        b.tube((-.02,.065,z),(-.021,.065,z+.023),.038,alloy,16)
    bearing(b,0,.048,.092)
    bearing(b,0,.934,.072)
    forging(b,[(0,.052,.025,.080,.042),(-.008,.060,.105,.106,.062),
               (-.026,.063,.23,.099,.047),(-.045,.062,.49,.064,.044),
               (-.041,.058,.70,.053,.042),(-.020,.060,.87,.082,.057),
               (-.003,.060,.95,.060,.042)],alloy)
    for z,r in [(.056,.065),(.925,.050)]:
        b.sphere(r,(0,.106,z),pin,24,12)
    replace_shape(arm,b)

    jaw = part(scene,'Release manipulator | cupped gripper')
    b = _B()
    palm=[(-.047,-.02),(-.073,.08),(-.068,.22),(-.040,.30),(.042,.29),(.065,.18),(.054,.01)]
    cheek(b,palm,.086,.047,alloy)
    forging(b,[(0,.03,-.005,.053,.046),(0,.045,.06,.083,.073),
               (-.01,.055,.16,.086,.064),(0,.047,.30,.054,.056),
               (.014,.04,.40,.035,.04)],alloy)
    bearing(b,0,.06,.059,.064)
    for x,y in [(.034,.044),(-.033,.064),(.016,-.026)]:
        side = 1 if x>0 else -1
        zs = (.19,.47,.77,.99) if y>.04 else (.16,.42,.62,.83)
        xs = [x,side*.077,side*.087,side*.038]
        if side<0:
            xs = [x,-.117,-.141,-.086]
            zs = (.18,.39,.60,.80)
        if y<0:
            # The thumb folds across the open fork, closer to the camera.
            xs=[.012,.005,-.048,-.016]
            zs=(.16,.38,.55,.73)
            y=.078
        xs=[value*.72 for value in xs]
        for j in range(3):
            x0,x1 = xs[j:j+2]
            z0,z1 = zs[j:j+2]
            r = (.031,.021,.014)[j]
            shape=[(x0-r,z0),(x0+r,z0-.011),(x1+r*.6,z1-.02),
                   (x1+r*.62,z1),(x1-r*.63,z1+.006),(x0-r,z0+.06)]
            cheek(b,shape,.030,y,alloy if j!=2 else pin)
            forging(b,[(x0,y+.012,z0,r*.69,.020),
                       (x0*.72+x1*.28,y+.025,z0*.72+z1*.28,r,.028),
                       (x1,y+.015,z1,r*.58,.016)],pin)
            if j<2:
                bearing(b,x0,z0,r*1.42,y+.013)
            if j==1:
                hose(b,[(x0+side*.020,y+.005,z0+.035),(x1+side*.012,y+.002,z1-.05)],.009,graphite)
        hose(b,[(x*.8,y-.02,.10),(x*1.19,y-.02,.28),(xs[1]-.012*side,y-.02,zs[1])],.018,pin)
    replace_shape(jaw,b)

    # A nearby white equipment face produces one long reflection on the wrist.
    # Limit its reflection to the articulated link and jaws.
    scene.frame_set(2427)
    cam = scene.camera.matrix_world.to_quaternion()
    focus = arm.matrix_world.translation.lerp(jaw.matrix_world.translation,.65)
    light = sr.light.area('Release | elongated housing reflection',focus+cam@Vector((-16,15,30)),
                          focus,19,12500,(.96,1,.98))
    light.data.shape='RECTANGLE'
    light.data.size_y=5.3
    light.data.diffuse_factor=.44
    group=bpy.data.collections.new('Release | reflecting parts')
    for obj in (arm,jaw):
        group.objects.link(obj)
    light.light_linking.receiver_collection = group
    for f,energy in [(2310,0),(2415,0),(2422,70000),(2425,70000),(2430,28500),(2432,24000),(2436,0)]:
        light.data.energy=energy
        light.data.keyframe_insert('energy',frame=f)

def curved_track(scene):
    import rail

    # Keep the separately triangulated end shoe and the original animation.
    # Its front/back vertices lie on the surveyed constant-depth faces; the
    # long arc's vertices were projected onto a different plane.
    camera = rail.station_camera()
    rail.BG = camera
    traces = json.loads((HERE/'rail_lines.json').read_text())['frames']
    end = camera.triangulate({f:traces[str(f)]['anchors']['guideway.clamp_corner'] for f in (2380,2430)})
    depth = camera.project(2430,end)[2]
    planes = depth + np.array([0,4.8,-.05,.24,-.08,1.82,-.41,-.16])
    obj = part(scene,'curved twin track and projecting brake housings')
    data = obj.data.copy()
    bm = bmesh.new()
    bm.from_mesh(data)
    centre, axes = camera.pose(2430)
    discard = [v for v in bm.verts if
               abs((np.asarray(v.co)-centre) @ axes[:,2]-planes).min() > .002]
    bmesh.ops.delete(bm,geom=discard,context='VERTS')
    if not bm.faces:
        raise ValueError('Surveyed end shoe has no faces on its depth planes')
    bm.to_mesh(data)
    bm.free()
    obj.data = data

    chart = rail.Chart(2430,y_plane=2.5)
    lower = np.array([[140,549],[238,543],[288,537],
                      *traces['2430']['lines']['guideway.lower_chord']['pts'],
                      [982,301],[1110,221],[1260,99],[1400,-54],[1510,-191]],float)
    coat = metal('Guideway | blue black outer strap',(.004,.011,.009),.15,.67)
    cast = metal('Guideway | phosphate-coated castings',(.009,.017,.014),.20,.62)
    for material in (coat,cast):
        material.node_tree.nodes.get('Principled BSDF').inputs['Specular IOR Level'].default_value=.16
    flange = metal('Guideway | rubbed edges',(.083,.109,.094),.43,.36)
    iron = metal('Guideway | brake shoe back iron',(.009,.014,.014),.24,.53)
    b = _B()

    def position(p, relief):
        # Beyond the projecting shoe the rail continues behind its white lip.
        recess = 22 * np.clip((p[0]-824)/140,0,1)
        return chart.pt(*p, relief-recess)

    def panel(points, front, thickness, material):
        traced_plate(b,[position(p,front) for p in points],
                     [position(p,front-thickness) for p in points],material)

    def strut(a,c,width,material,relief=.18):
        b.tube(position(a,relief),position(c,relief),width,material,10)

    for p,q in zip(lower,lower[1:]):
        # The dark backing only occupies the far rim. Stars show through the
        # lattice between it and the narrow lower flange.
        top=np.array([0.,86.])
        panel([p-top,q-top,q-top-[0,35],p-top-[0,35]],-.67,1.45,coat)
        panel([p,q,q-[0,6],p-[0,6]],.12,.44,flange)
        strut(p-[0,49],q-[0,49],.14,cast)
        strut(p-top,q-top,.18,iron)
        count=max(1,round(np.linalg.norm(q-p)/55))
        for k in range(count):
            a=p+(q-p)*k/count
            c=p+(q-p)*(k+1)/count
            strut(a-[0,5],c-top,.105,cast)
            strut(a-[0,5],a-top,.085,iron)
            nub=position(a-[0,4],.38)
            b.sphere(.12,nub,flange,8,4)

    for index,(x,y,w,h) in enumerate(COVER_STATIONS):
        a=np.array([x,y],float)
        v=np.array([w,h],float)
        back=np.array([-38.,-43.])
        corners=[a+[4,2],a+v-[4,0],a+v+back-[4,4],a+back+[3,0]]
        panel(corners,.31,1.2,cast)
        inside=[a+v*u+back*t for u,t in [(0.08,.16),(.9,.16),(.9,.86),(.08,.86)]]
        panel(inside,.37,.09,coat)
        strut(a+.10*v+.10*back,a+.90*v+.10*back,.085,flange,.52)
        strut(a+.13*v+.95*back,a+.89*v+.95*back,.091,iron,.54)
        lower_edge=np.interp(x,lower[:,0],lower[:,1])
        for frac in (.16,.77):
            socket=a+frac*v
            foot=np.array([socket[0]+10,lower_edge-32.])
            strut(socket,foot,.18,iron)
            strut(foot,foot+np.array([4,-12]),.21,cast)
            panel([socket+[1,21],socket+[7,23],foot+[6,1],foot+[-3,3],
                   socket+[-6,33]],-.12,.64,cast)
            point=position(socket+back*.23,.48)
            b.sphere(.12,point,flange,8,4)
        # The hinge block occupies the slot below each cover. Only the two
        # lower links remain visible beneath the deep dark side cheek.
        drop=np.array([10.,32.+(index%3)*5])
        panel([a+.06*v,a+.97*v,a+.84*v+drop,a+.20*v+drop],-.22,.9,iron)
        panel([a+.16*v+drop,a+.74*v+drop,a+.64*v+drop+[1,9],
               a+.28*v+drop+[1,10]],-.17,.49,cast)
        strut(a+.12*v+.3*back,a+.68*v+.3*back,.065,iron,.56)
    # A recessed housing behind the diagonal rod forest is visible as a
    # broad, shadowed strip. Its upper edge disappears under the brake shoes.
    for p,q in zip(lower,lower[1:]):
        if p[0]>920:
            break
        panel([p-[0,70],q-[0,70],q-[0,32],p-[0,32]],-.77,1.46,iron)
        strut(p-[0,41],q-[0,41],.20,coat,-.31)
    rails=b.finish('Guideway | open arc, flanged brake shoes and hinge links')
    rails.parent=obj

    # The cylindrical return on the mounting shoe catches a long white
    # reflection. A strip of reflected irradiance follows its lower bevel;
    # the upper body and access cover remain in the recessed shadow.
    face_chart=rail.Chart(2430,depth)
    edge=np.array(traces['2430']['lines']['guideway.clamp_lip']['pts'],float)
    xs=np.linspace(858,1135,80)
    levels=(0,3,7,12,18,26,39,54,73,98,129)
    verts,faces,values=[],[],[]
    for x in xs:
        y=np.interp(x,edge[:,0],edge[:,1])
        for h in levels:
            u=x-h*.085
            verts.append(face_chart.pt(u,y-h,.72+.15*math.sin(math.pi*h/129)))
            broad=math.exp(-((x-1011)/60)**2-(h/46)**2)
            sharp=math.exp(-((x-996)/34)**2-((h-6)/6)**2)
            value=.005+.73*broad+1.75*sharp
            if (974<x<982 and h>7) or (1026<x<1059 and 10<h<33):
                value*=.15
            values.append((value*.90,value,value*.94,1))
    rows=len(levels)
    for i in range(len(xs)-1):
        for j in range(rows-1):
            n=i*rows+j
            faces.append((n,n+rows,n+rows+1,n+1))
    me=bpy.data.meshes.new('End shoe | curved polished return')
    me.from_pydata(verts,[],faces)
    me.update()
    colors=me.color_attributes.new(name='Reflected housing',type='FLOAT_COLOR',domain='POINT')
    colors.data.foreach_set('color',np.asarray(values,dtype=np.float32).ravel())
    reflected=metal('End shoe | blackened aluminium catching bounce',(.035,.044,.039),.42,.32)
    tree=reflected.node_tree
    attr=tree.nodes.new('ShaderNodeVertexColor')
    attr.layer_name=colors.name
    bsdf=tree.nodes.get('Principled BSDF')
    tree.links.new(attr.outputs[0],bsdf.inputs['Base Color'])
    tree.links.new(attr.outputs[0],bsdf.inputs['Emission Color'])
    bsdf.inputs['Emission Strength'].default_value=.47
    me.materials.append(reflected)
    shoe=bpy.data.objects.new(me.name,me)
    scene.collection.objects.link(shoe)
    shoe.parent=obj


def apply(scene):
    opening(scene)
    release_wrist(scene)
    curved_track(scene)
