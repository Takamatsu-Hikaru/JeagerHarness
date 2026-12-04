"""Camera-visible additions to the traced A7 assembly, in its original solve coordinates."""
import math
import random
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
import sr

HERE = Path(__file__).resolve().parent
Z = Vector((0, 0, 1))
# The 2614 underside and bracket use the measured deck_k7 lines.
LIP_FRAME = 2614
LIP_DEPTH = 1.2
OPEN_FOCAL = 38.747979 * 1280 / 36


def visibility(obj, start, end):
    for f, hidden in ((start-1, True), (start, False), (end, False), (end+1, True)):
        obj.hide_render = hidden
        obj.keyframe_insert("hide_render", frame=f)


def camera_layer(cam, name, depth, path):
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = cam
    unit = depth / OPEN_FOCAL
    for frame, x, y, zoom in path:
        obj.location = ((x-640)*unit, (282-y)*unit, -depth)
        obj.scale = (unit*zoom,)*3
        for prop in ("location","scale"):
            obj.keyframe_insert(prop, frame=frame)
    return obj


def end_hardware(cam):
    """Reuse the actual L6 end skins, evaluated in their source camera at 2609."""
    sc = bpy.context.scene
    with bpy.data.libraries.load(str(HERE.parent/"l6_cargo"/"scene.blend"), link=False) as (src, dst):
        dst.objects = [n for n in ("end_blade", "end_hull", "Angled recessed window cassette", "Machinery behind near spar lip") if n in src.objects]
    items = dst.objects
    parents = set()
    for obj in items:
        p = obj.parent
        while p:
            parents.add(p)
            p = p.parent
    for obj in list(parents) + items:
        sc.collection.objects.link(obj)
    sc.frame_set(2609)
    eye = next(o for o in parents if o.type=="CAMERA")
    view = eye.matrix_world.inverted()
    saved = [(o, view @ o.matrix_world) for o in items]
    ratio = eye.data.lens/cam.data.lens
    for obj, local in saved:
        blade = obj.name.startswith(("end_blade","Machinery behind near spar"))
        depth = max(.01, -local.translation.z)
        target = 1.32 if blade else 2.65
        path = ([(2610,640,282,1),(2611,645,304,1.0),(2612,619,326,1.0),
                 (2614,610,69,1.0),(2617,560,-400,.97)] if blade else
                [(2610,640,282,1),(2613,607,298,.98),(2616,573,370,.96),(2621,485,625,.9),(2626,430,970,.85)])
        group = camera_layer(cam, "L6 exit | "+obj.name, target, path)
        pixels = OPEN_FOCAL/depth
        obj.animation_data_clear()
        obj.parent = group
        obj.matrix_parent_inverse = Matrix.Identity(4)
        local.translation.z += depth
        obj.matrix_basis = Matrix.Diagonal((pixels*ratio,pixels*ratio,pixels,1)) @ local
        visibility(obj,2610,2618 if blade else 2626)
        obj.hide_viewport=False
        if obj.name.startswith("end_hull"):
            for slot in obj.material_slots:
                mat=slot.material
                if not mat.name.startswith("l6_endhull"):continue
                nt=mat.node_tree
                out=next(n for n in nt.nodes if n.type=="OUTPUT_MATERIAL")
                mix=nt.nodes.new("ShaderNodeMixShader")
                black=nt.nodes.new("ShaderNodeEmission");black.inputs[1].default_value=0
                mix.inputs[0].default_value=.86
                nt.links.new(out.inputs[0].links[0].from_socket,mix.inputs[1])
                nt.links.new(black.outputs[0],mix.inputs[2]);nt.links.new(mix.outputs[0],out.inputs[0])
    for p in parents:
        sc.collection.objects.unlink(p)
    sc.camera = cam


def opening(cam):
    end_hardware(cam)
    rng=random.Random(2614)
    # Backing is rendered from L6's Blender scene with the three near skins removed.
    # Its separate depth lets the blade and hull overtake the distant cargo roof.
    me=bpy.data.meshes.new("Receding cargo projection")
    me.from_pydata([(0,-564,0),(1280,-564,0),(1280,0,0),(0,0,0)],[],[(0,1,2,3)])
    uv=me.uv_layers.new()
    for loop,coord in zip(uv.data,((0,0),(1,0),(1,1),(0,1))):loop.uv=coord
    mat=sr.mat.image("L6 distant module",HERE/"cargo_backing.exr",coords="uv")
    nt=mat.node_tree
    tex=next(n for n in nt.nodes if n.type=="TEX_IMAGE")
    emission=nt.nodes.new("ShaderNodeEmission")
    emission.inputs["Strength"].default_value=.92
    nt.links.new(tex.outputs["Color"],emission.inputs["Color"])
    nt.links.new(emission.outputs[0],next(n for n in nt.nodes if n.type=="OUTPUT_MATERIAL").inputs["Surface"])
    me.materials.append(mat)
    bg=bpy.data.objects.new("Distant cargo and moorings",me)
    bpy.context.scene.collection.objects.link(bg)
    bg.parent=camera_layer(cam,"Cargo opening",3.65,[(2610,0,0,1),(2612,-8,3,1.01),(2615,-155,71,1.04),(2620,-1560,340,1.10)])
    bg.visible_shadow=False
    visibility(bg,2610,2620)
    d=json_lines()["2614"]["lines"]
    lip=d["deck_k7.lip_underside"]["pts"]
    bracket=d["deck_k7.bracket"]["pts"]
    b=sr.kit._B()
    skin=sr.mat.paint("Rolled gallery rim",(.11,.13,.124),rough=.49)
    rim_bs=next(n for n in skin.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
    rim_bs.inputs["Emission Color"].default_value=(.036,.043,.039,1)
    rim_bs.inputs["Emission Strength"].default_value=.7
    bay=sr.mat.hull_grey("Gallery service cases",.035,.8)
    iron=sr.mat.paint("Gallery inner frame",(.032,.046,.042),rough=.63)
    def pt(x,y,z=0): return (x,-y,z)
    # The two edges share the bracket at the tapered left end. The gallery deepens to camera right.
    for (x,y),(xx,yy) in zip(lip,lip[1:]):
        b.bar(pt(x,y,10),pt(xx,yy,10),13,15,skin)
        b.bar(pt(x,y-104,0),pt(xx,yy-145,0),19,18,skin)
        b.bar(pt(x,y-44,-13),pt(xx,yy-64,-13),87,36,bay)
        for j in range(8):
            t=(j+.5)/8
            q=x+(xx-x)*t; v=y+(yy-y)*t
            b.box((rng.uniform(11,34),rng.uniform(26,61),rng.uniform(9,22)),pt(q,v-46,0),(0,0,-16),rng.choice((bay,iron,iron)))
            if j%2==0:
                b.box((rng.uniform(26,57),rng.uniform(49,100),14),pt(q-10,v-119,-7),(0,0,-16),iron)
                b.bar(pt(q,v-78,3),pt(q-24,v-160,-2),6,7,bay)
            if j%3==1:b.bar(pt(q,v-4,10),pt(q-8,v-83,5),5,7,skin)
    for a,c in zip(bracket,bracket[1:]):
        b.bar(pt(*a,2),pt(*c,2),7,9,skin)
    near=b.finish("Passing curved gallery | rails, deep bays and end bracket")
    near.parent=camera_layer(cam,"Near gallery passage",LIP_DEPTH,[(2610,160,-675,1.03),(2611,90,-164,1.02),
        (2612,38,-56,1.01),(2614,0,0,1),(2618,-48,118,.98),(2623,-110,265,.92),(2631,-195,675,.88)])
    visibility(near,2610,2632)


def json_lines():
    import json
    return json.loads((HERE/"LINES.json").read_text())["frames"]


def surface(name, rgb, rough=.55, metal=.25):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    bs=m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value=(*rgb,1)
    bs.inputs["Roughness"].default_value=rough
    bs.inputs["Metallic"].default_value=metal
    bs.inputs["Specular IOR Level"].default_value=.15
    return m


def surface_breakup(root,D):
    rng=random.Random(2740)
    deep=surface("A7 graphite",(.005,.009,.010))
    blue=surface("A7 blue steel",(.019,.028,.028))
    grey=surface("A7 tarnished silver",(.11,.135,.128),.36,.62)
    def meshes(prefix):
        return [o for o in root.children if o.type=="MESH" and o.name.split(".")[0] in prefix]
    grating=walkway_grating()
    for o in meshes(("decks","frame","top","ring_road","arms","frame_walls","low_arms","collar")):
        mesh=o.data
        base=o.name.split(".")[0]
        start=len(mesh.materials)
        for m in (deep,blue,grey,grating): mesh.materials.append(m)
        for poly in mesh.polygons:
            p=poly.center
            old=mesh.materials[poly.material_index].name
            az=math.atan2(p.y-D.A.y,p.x-D.A.x)
            patch=math.sin(az*5+p.z*.21)+.63*math.sin(az*13-p.z*.26)
            k=None
            if base=="decks":
                if old in ("dock_lip","dock_floor","dock_grey","dock_white") and patch<(.94 if p.y<D.DECK_C.y else -.80):
                    k=0 if patch<-.35 else 1
            elif base=="frame":
                if old=="dock_grey" and abs(poly.normal.z)>.7: k=3
                if p.z<-18 and math.sin(az*3+.2)<.58: k=1
                elif old=="dock_truss" and patch<-.55: k=2
            elif base in ("ring_road","top"):
                if old=="dock_grey" and p.z>99: k=1
                if old=="dock_gold" and p.z>51: k=1
                if old=="dock_teal_mid" or (old=="dock_grey" and p.z<63) or old=="dock_lit_cool" and patch<1.3: k=0 if patch<.6 else 1
            elif base in ("arms","low_arms"):
                if "grey" in old or old=="dock_white" and poly.normal.z<.4: k=1 if patch<.6 else 2
            elif base=="frame_walls" and old=="dock_white" and patch<-.43: k=2
            if k is not None: poly.material_index=start+k
    return deep,blue,grey


def dock_equipment(cam,D,metals):
    deep,blue,grey=metals
    m=D.mats()
    rng=random.Random(2781)
    b=sr.kit._B()
    for k in range(1,11):
        z=D.DECK_TOP-k*D.DECK_H
        r=D.deck_rout(k)
        for j in range(22):
            az=12+j*6.3+rng.uniform(-1,1)
            q=D.P(r-.25,az,z+.9,D.DECK_C)
            t=Vector((-math.sin(math.radians(az)),math.cos(math.radians(az)),0))
            n=Vector((t.y,-t.x,0))
            length=rng.uniform(1.4,3.8)
            height=rng.uniform(.7,2.6)
            b.box((1.2,length,height),q,(0,0,az),rng.choice((blue,grey,m["grey"],m["grey"])))
            b.box((.22,length*.79,height*.58),q+n*.68,(0,0,az),deep)
            for s in (-1,1):
                b.tube(q+t*s*length*.4-Z*.47+n*.8,q+t*s*length*.4+Z*.5+n*.8,.08,grey)
            if j%4==0:
                b.tube(q+n*.4-t*1.8+Z*height*.61,q+n*.4+t*1.8+Z*height*.61,.24,grey,verts=12)
    # Raking foreground beam outside the wall throws broken diagonal shadows across ribs.
    for i in (5,0):
        t,n=D.side_frame(i)
        a=D.side_pts(i,.12,-14)+n*3
        c=D.side_pts(i,.90,-4)+n*3
        b.bar(a,c,.62,.75,blue)
        for j in range(7):
            q=a.lerp(c,(j+.35)/7)
            b.bar(q,q+Z*3.6+t*1.2,.24,.32,grey)
        for j in range(5):
            q=D.side_pts(i,.2+.112*j,-11.4-j%2*1.45)-n*.20
            angle=math.degrees(math.atan2(t.y,t.x))
            b.box((2.8,.9,1.5),q,(0,0,angle),deep)
            for k in range(6):
                b.box((.22,.15,.95),q+t*(k-2.5)*.37+n*.55,(0,0,angle),grey)
    for j in range(216):
        az=j*360/216
        b.bar(D.P(24.14,az,2.8),D.P(24.14,az,49.6),.05,.065,grey)
    for j in range(60):
        az=j*6+rng.uniform(-1,1)
        for r,z in ((29.4,31.3),(25.7,52.7)):
            D.rbox(b,r,az,z,(rng.uniform(1,3),rng.uniform(1.1,3.2),rng.uniform(.5,1.6)),rng.choice((blue,deep,grey)))
            b.tube(D.P(r-.75,az,z+.52),D.P(r-.75,az+3,z+.52),.20,grey,verts=10)
    # Larger feet, arched clamps and dark heat shrouds around the two near canisters.
    for az,r,z,top in ((28,92,64,90),(149,85,64,91.5),(-93,88,52,66)):
        q=D.P(r,az,z)
        t=Vector((-math.sin(math.radians(az)),math.cos(math.radians(az)),0))
        n=Vector((t.y,-t.x,0))
        for s in (-1,1):
            p=q+t*s*5+n*2
            b.tube(p-Z*1.7,p+Z*4,.95,grey,verts=12)
            b.tube(p+Z*3.5,q-n*4+t*s*4+Z*7,.72,blue,verts=12)
            for j in range(4):
                offset=(j-1.5)*.74
                b.bar(q+t*s*3+Z*1.5+n*offset,q+t*s*3+Z*(top-z-1)+n*offset,.34,.32,grey if j==0 else blue)
        for j in range(11):
            h=rng.uniform(1,4)
            p=q+t*rng.uniform(-6,6)+n*rng.uniform(-9,2)
            b.box((2.1,2.7,h),p+Z*h/2,(0,0,az),rng.choice((deep,grey,m["grey"])))
    return b.finish("Dock service cassettes, shadow frames, slats and canister saddles")


def specks(cam):
    rng=random.Random(2738)
    view,proj=sr.proj._cam_at(cam,2739)
    mats=[sr.mat.emit("Reflecting dust "+str(i),(.83,.90,.86),v) for i,v in enumerate((.18,.43,1.15))]
    b=sr.kit._B()
    for j in range(100):
        depth=rng.uniform(22,73)
        pt=sr.proj._unproject_with(view,proj,(rng.uniform(-750,1980),rng.uniform(-380,900)),depth)
        size=rng.uniform(.016,.05)
        b.box((size,size*rng.uniform(1.2,2.6),size*.65),pt,(16,20,rng.uniform(0,180)),rng.choice(mats))
    ob=b.finish("Floating reflective flakes")
    visibility(ob,2716,2755)
    for f,delta in ((2716,(0,0,0)),(2755,(.36,-.24,.68))):
        ob.location=delta
        ob.keyframe_insert("location",frame=f)


def grade(sc):
    nt=sc.node_tree
    output=nt.nodes["out"].inputs[0]
    incoming=output.links[0].from_socket
    toe=nt.nodes.new("CompositorNodeMixRGB")
    toe.name="Reflected green-black film floor"
    toe.blend_type='ADD'
    toe.inputs[0].default_value=1
    toe.inputs[2].default_value=(.0022,.0041,.0034,1)
    nt.links.new(incoming,toe.inputs[1])
    nt.links.new(toe.outputs[0],output)


def passages(cam,D,metals):
    deep,blue,grey=metals
    m=D.mats()
    b=sr.kit._B()
    # Lower frame's apron: the near upper/lower chords and their large gusseted triangles pass at 2660.
    # Depth from coaming corner tracks in 2658..2662, about 22 solve units.
    v,P=sr.proj._cam_at(cam,2660)
    def wp(x,y,z): return sr.proj._unproject_with(v,P,(x,y),z)
    def chord(t,drop):
        return wp(-320+1900*t,130+350*t+drop,20.2+5.4*t)
    for j in range(8):
        t,u=j/8,(j+1)/8
        for offset in (0,152):
            b.bar(chord(t,offset),chord(u,offset),.32,.37,m["lip"])
            b.bar(chord(t,offset)+Z*.18,chord(u,offset)+Z*.18,.29,.06,sr.mat.emit("Reflected apron rim",(.093,.112,.104),.78))
        b.bar(chord(t,142),chord(u,10),.29,.33,m["lip"])
    b.bar(wp(80,-300,20.9),wp(127,188,21.5),.46,.63,m["lip"])
    apron=b.finish("Lower frame service apron")
    # Side pools graze the deck plates behind the apron. The close deck occludes most of the left source.
    for name,f,xy,d,power,size,tangent in (
            ("Cargo deck port bounce",2630,(105,210),19,1300,6,(-4,-3,2)),
            ("Sunlit deck cassette bank",2665,(997,364),45,13500,6,(8,4,5)),
            ("Ring cavity pickups",2740,(583,344),96,6800,7,(-5,-4,9))):
        aim=sr.proj.unproject(cam,f,xy,d)
        obj=sr.light.area(name,aim+Vector(tangent),aim,size,power,(.90,.93,.88))
    # On the 2690 wall the shadow exits towards screen-right; there are separate slivers in the open truss.
    for f,px,dep,window in (
        (2690,[(-400,-200),(470,-150),(625,710),(-400,710)],33,(2677,2705)),
        (2670,[(940,-400),(1690,-400),(1620,740),(858,740)],26,(2652,2681))):
        shutter=sr.proj.quad_at("Upper gantry shadow "+str(f),cam,f,px,dep,m["ink"])
        shine=sr.util.euler_deg((55,0,-75)).to_matrix()@Vector((0,0,-1))
        shutter.location-=shine*72
        shutter.visible_camera=False
        visibility(shutter,*window)
    # Near-side saddle below the central drum and oblique transfer ribs between the two rings.
    detail=sr.kit._B()
    for az in (-165,-145,-130,-110,-72):
        tip=D.P(34.5,az,-11.5)
        head=D.P(22.8,az,-2.1)
        D.box_truss(detail,head,tip,1.8,1.2,blue,bay=2.0,chord=.19,web=.115)
        D.rbox(detail,31.9,az,-9.7,(4.6,2.4,1.6),blue,tilt=18)
    # Tapered hoist trunks, triangulated in XY from their centre lines at 2790 and 2804.
    # The port trunk is the very broad mass near the crown, narrowing to a service rail above it.
    for track,r in (
        ([(2770,1850),(2774,1415),(2778,1130),(2782,1040),(2786,847),(2790,645),(2794,502),(2798,395),(2804,295)],4.55),
        ([(2770,2150),(2778,1820),(2786,1350),(2790,1085),(2794,920),(2798,759),(2804,564)],3.95),
        ([(2770,2360),(2782,1940),(2790,1390),(2798,1120),(2804,933)],2.75)):
        trunk=sr.kit._B()
        for za,zb,ra,rb in ((-180,122,r,r),(122,162,r,r*.62),(162,490,r*.62,r*.62)):
            x,y=0.,0.
            trunk.cyl(ra,zb-za,(x,y,(za+zb)/2),m=blue,verts=14,r2=rb)
            for a in (180,214,252):
                angle=math.radians(a)
                a0=Vector((x+ra*math.cos(angle),y+ra*math.sin(angle),za))
                a1=Vector((x+rb*math.cos(angle),y+rb*math.sin(angle),zb))
                trunk.tube(a0,a1,.095 if a==214 else .23,grey if a==214 else deep)
        ob=trunk.finish("Near transit stay")
        for f,px in track:
            point=sr.proj.unproject(cam,f,(px,282),117)
            ob.location=(point.x,point.y,0)
            ob.keyframe_insert("location",frame=f)
        visibility(ob,2770,2810)
    for az,r,z,rad in ((28,92,64,3.4),(149,85,64,3.2)):
        for j in range(7):
            D.rbox(detail,r-6,az+(j-3)*.89,z-.1,(13,1.21,.85),grey if j%3 else m["white"])
        q=D.P(r,az,z+10)
        detail.cyl(rad*1.51,20,q,m=grey,verts=20)
        for j in range(12):
            a=math.tau*j/12
            base=q+Vector((rad*1.55*math.cos(a),rad*1.55*math.sin(a),0))
            detail.bar(base-Z*10,base+Z*10,.23,.32,m["teal"])
    detail.finish("Radial transfer ribs and canister surrounds")
    fittings=sr.kit._B()
    rng=random.Random(2665)
    for f,pixel,depth,count in ((2667,(930,360),43,11),(2630,(74,127),20,5)):
        pivot=sr.proj.unproject(cam,f,pixel,depth)
        phi=math.degrees(math.atan2(pivot.y-D.DECK_C.y,pivot.x-D.DECK_C.x))
        radius=math.hypot(pivot.x-D.DECK_C.x,pivot.y-D.DECK_C.y)
        paint=sr.mat.paint("Dock access doors "+str(f),(.61,.64,.61),.41,.6)
        bs=next(n for n in paint.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
        bs.inputs["Emission Color"].default_value=(.54,.57,.54,1)
        bs.inputs["Emission Strength"].default_value=.45 if f==2667 else .095
        for j in range(count):
            az=phi+(j-count/2)*4
            z=pivot.z+.44*math.sin(j*.83)
            D.rbox(fittings,radius,az,z,(1.30,1.56,1.53),paint,c=D.DECK_C)
            D.rbox(fittings,radius+.68,az,z+.18,(.14,1.38,.30),blue,c=D.DECK_C)
            D.rbox(fittings,radius+.15,az,z+.89,(1.49,1.83,.23),grey,c=D.DECK_C)
            if j%3==0: D.rbox(fittings,radius+.74,az,z-.34,(.12,.24,.23),deep,c=D.DECK_C)
    fittings.finish("Two banks of illuminated inspection hatches")


def quay_finish(cam):
    """The incoming spine survey resolves the port fork and the flat-sided cap at the far end of A7."""
    import sys,json
    sys.path.insert(0,str(HERE.parents[1]/"assets"/"spine"))
    import rings
    rings.KEYS={k["f"]:k for k in json.loads((HERE.parent/"l8_spine"/"cam_dense.json").read_text())}
    rings.MAT=rings.palette()
    rings.MAT[1]=surface("Gunmetal on quay cheeks",(.055,.072,.069),.46,.38)
    rings.MAT[2]=surface("Rubbed quay plate",(.19,.21,.19),.38,.49)
    b=rings.Fabrication("A7 fork, quays and crown fittings")
    rings.port_berth(b)
    for side in (-1,1):
        for j in range(10):
            x=side*(89+33*j)
            y=-2.1*j*j+(88*math.cos(j*.24) if side<0 else 0)
            z=-48-.145*(abs(x)-80)+(30*math.sin(j*.34) if side<0 else 0)
            b.box((x,y,z),(36,28,12),3 if j%4 else 1,-side*.045*j,3)
            if j>0:
                b.tube(last,(x,y,z-9),8,3,n=5)
                b.tube((last[0],last[1]+11,last[2]-7),(x,y+11,z-16),4,1,n=5)
            last=(x,y,z-9)
            b.box((x+2,y-1,z+7),(22,16,3),3,-side*.04*j,2)
            if j%3==0:
                b.cyl(x-5,y+2,z+10,5,10,2,n=10)
                b.tube((x-10,y-11,z+9),(x+9,y-11,z+9),1.5,5,n=6)
        b.box((side*55,0,-2),(21,101,11),1,bevel=4)
        b.box((0,side*54,-2),(105,20,11),1,bevel=4)
        for j in (-1,0,1):
            b.box((side*55,j*28,4),(12,19,2),3,bevel=2)
    # Machinery behind the fork joins its bearing to the rising strut; the bracket is seen obliquely.
    for dx in (-10,12):
        b.tube((-420+dx,33,-97),(-339+dx,70,-11),5,3,n=5)
        b.tube((-337+dx,70,-9),(-297+dx,78,-43),4,1,n=5)
    b.box((-351,68,-38),(114,55,14),3,-.2,5)
    # Vertex projection between the 98.61 and 38.75 mm cameras preserves the cut silhouette.
    # A separate axial scale keeps the fork ahead of its supporting quay.
    pos8,rot8=rings.camera_pose(2805)
    centre,q,scale=rings.pose(2805,649,436,182,.57,0)
    v7,p7=sr.proj._cam_at(cam,2804)
    bore=Vector((19.5,3.3,100.6))
    depth=-(v7@bore).z
    ob=b.output()
    for vert in ob.data.vertices:
        c8=rot8.transposed()@(centre+q@(vert.co*scale[0])-pos8)
        d=-c8.z
        px=640+rings.FOCAL*c8.x/d
        py=282-rings.FOCAL*c8.y/d-15
        vert.co=sr.proj._unproject_with(v7,p7,(px,py),depth*d/182-.9)
    ob.data.update()


def rake_light(cam,root):
    """The corner of the white frame comes out from the dark side of the overhanging deck at 2680."""
    transforms=[sr.proj._cam_at(cam,f) for f in (2670,2690)]
    for ob in root.children:
        if ob.name.split('.')[0] not in ('frame','frame_walls'):continue
        me=ob.data
        at=me.color_attributes.new(name="Overhang and reflected sun",type='FLOAT_COLOR',domain='POINT')
        for v in me.vertices:
            px=[]
            for view,proj in transforms:
                p=proj@(view@v.co).to_4d()
                px.append((p.x/p.w+1)*640 if p.w>0 else -3000)
            shade=max(0,min(1,(px[0]-813)/125))
            lit=max(0,min(1,(px[1]-408)/225))
            at.data[v.index].color=(shade,lit,0,1)
        for i,original in enumerate(list(me.materials)):
            if not original or not original.use_nodes:continue
            mat=original.copy()
            mat.name=ob.name+" | "+original.name
            me.materials[i]=mat
            nt=mat.node_tree
            out=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
            original_shader=out.inputs['Surface'].links[0].from_socket
            attr=nt.nodes.new("ShaderNodeVertexColor");attr.layer_name=at.name
            sep=nt.nodes.new("ShaderNodeSeparateRGB");nt.links.new(attr.outputs[0],sep.inputs[0])
            current=original_shader
            for channel,rgb,keys in ((0,(.012,.019,.018),((2650,0),(2665,.92),(2674,.92),(2683,0))),
                        (1,(1.45,1.52,1.36) if 'truss' in original.name else (.64,.69,.63),
                           ((2678,0),(2687,.31),(2696,.34),(2705,0)))):
                mask=nt.nodes.new("ShaderNodeMath");mask.operation='MULTIPLY'
                nt.links.new(sep.outputs[channel],mask.inputs[0])
                for f,val in keys:
                    mask.inputs[1].default_value=val
                    mask.inputs[1].keyframe_insert("default_value",frame=f)
                glow=nt.nodes.new("ShaderNodeEmission");glow.inputs[0].default_value=(*rgb,1)
                mix=nt.nodes.new("ShaderNodeMixShader")
                nt.links.new(mask.outputs[0],mix.inputs[0]);nt.links.new(current,mix.inputs[1]);nt.links.new(glow.outputs[0],mix.inputs[2])
                current=mix.outputs[0]
            nt.links.new(current,out.inputs['Surface'])


def walkway_grating():
    mat=surface("Open steel walkway grating",(.24,.27,.25),.46,.5)
    nt=mat.node_tree
    tc=nt.nodes.new("ShaderNodeTexCoord")
    separate=nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs['Object'],separate.inputs[0])
    masks=[]
    for coordinate,freq,cutoff in (("X",2.25,.22),("Y",3.5,.30)):
        wave=nt.nodes.new("ShaderNodeMath");wave.operation='MULTIPLY';wave.inputs[1].default_value=freq
        nt.links.new(separate.outputs[coordinate],wave.inputs[0])
        frac=nt.nodes.new("ShaderNodeMath");frac.operation='FRACT';nt.links.new(wave.outputs[0],frac.inputs[0])
        gate=nt.nodes.new("ShaderNodeMath");gate.operation='LESS_THAN';gate.inputs[1].default_value=cutoff
        nt.links.new(frac.outputs[0],gate.inputs[0]);masks.append(gate.outputs[0])
    union=nt.nodes.new("ShaderNodeMath");union.operation='MAXIMUM'
    for i,m in enumerate(masks):nt.links.new(m,union.inputs[i])
    nt.links.new(union.outputs[0],nt.nodes["Principled BSDF"].inputs['Alpha'])
    return mat
