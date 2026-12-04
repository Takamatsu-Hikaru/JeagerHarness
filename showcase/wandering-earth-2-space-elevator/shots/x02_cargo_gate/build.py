import math

import sys
from math import radians

sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
from pathlib import Path
from mathutils import Vector, Matrix
import sr

ROOT = r"D:\Craft\projects\shot-replica"
SHOT = "x02_cargo_gate"
F0, F1 = 54, 122
KEY = 94

# ---------------------------------------------------------------- tunables
LENS = 30.6
APRON_Z = 0.10           # apron height at its far edge (car frame), meets the dock at Y=Y_FAR
Y_FAR = 16.80            # far edge of the apron (just in front of the cargo gate)
APRON_SLOPE = 0.0468     # apron falls toward the camera (m per m of +Y)
SUN_ROT = (49.0, 0.0, 105.0)     # left-front daylight rakes the right gallery
SUN_KEY = 6.2
GRAIN = 0.006

SHOT_DIR = Path(ROOT) / "shots" / SHOT
sys.path.insert(0, str(SHOT_DIR))

# Measured rear edge of the gate bevel. Pixel values include camera motion.
GATE_EDGE = [(54,327),(62,322),(70,317),(78,312),(86,307),(94,303),
             (102,299),(110,296),(118,292),(122,290)]
GATE_BACK, GATE_FRONT = 15.12, 15.76
# Position, width, height and distance of the banks in the frame-94 composition.
BANKS = (
    (1142, 23, 284, 160, 29, (.115,.181,.184), .87, .055),
    (1204, 54, 145, 134, 27, (.18,.25,.245), .75, .075),
    (1077, -4, 169, 117, 30, (.18,.245,.24), .83, .10),
    (1201, -24, 212, 140, 27, (.51,.58,.50), .72, .54),
    (1263, 25, 122, 174, 25, (.79,.80,.66), .85, .72),
    (1234, 111, 95, 118, 28, (.54,.65,.60), .65, .52),
    (54, 39, 199, 187, 27, (.42,.52,.48), .72, .27),
    (55, 5, 154, 135, 24, (.85,.85,.71), .95, .74),
    (130, 163, 104, 198, 27, (.21,.31,.31), .65, .18),
    (169, 237, 105, 142, 29, (.25,.36,.35), .55, .26)
)


# ---------------------------------------------------------------- helpers
def unproject_plane(px, py, axis, value, frame=KEY):
    """World point on the line of sight through pixel px whose `axis` coordinate equals value."""
    a = sr.proj.unproject(cam, frame, (px, py), 50.0)
    b = sr.proj.unproject(cam, frame, (px, py), 150.0)
    ia, ib = getattr(a, axis), getattr(b, axis)
    d = 50.0 + (value - ia) / (ib - ia) * 100.0
    return sr.proj.unproject(cam, frame, (px, py), d)


def apron_z(y):
    return APRON_Z - APRON_SLOPE * (y - Y_FAR)


def ground(px, py, frame=KEY):
    """Where the line of sight through (px, py) meets the sloped apron plane."""
    a = sr.proj.unproject(cam, frame, (px, py), 40.0)
    b = sr.proj.unproject(cam, frame, (px, py), 120.0)
    dy, dz = b.y - a.y, b.z - a.z
    t = (APRON_Z - APRON_SLOPE * (a.y - Y_FAR) - a.z) / (dz + APRON_SLOPE * dy)
    return a + (b - a) * t


def at_px(px, py, depth, frame=KEY):
    return sr.proj.unproject(cam, frame, (px, py), depth)


def pivot(name, loc, parent=None):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = 'PLAIN_AXES'
    e.empty_display_size = 1.0
    bpy.context.scene.collection.objects.link(e)
    e.matrix_world = Matrix.Translation(Vector(loc))
    if parent is not None:
        e.parent = parent
        e.matrix_parent_inverse = parent.matrix_world.inverted()
    return e


# ---------------------------------------------------------------- materials
M = {}


# ---------------------------------------------------------------- car
def find_child(root, name):
    for o in root.children_recursive:
        if o.name == name or o.name.startswith(name + "."):
            return o
    return None


def tint(mat, factor, name):
    """Copy a car material and multiply its base colour (factor may be a 3-tuple)."""
    m = mat.copy()
    m.name = name
    bs = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if bs is None:
        return m
    mix = m.node_tree.nodes.new("ShaderNodeMixRGB")
    mix.blend_type = 'MULTIPLY'
    mix.inputs[0].default_value = 1.0
    fac = factor if isinstance(factor, (tuple, list)) else (factor, factor, factor)
    mix.inputs[2].default_value = (*fac, 1.0)
    src = bs.inputs["Base Color"]
    if src.is_linked:
        link = src.links[0]
        m.node_tree.links.new(link.from_socket, mix.inputs[1])
    else:
        mix.inputs[1].default_value = src.default_value
    m.node_tree.links.new(mix.outputs[0], src)
    return m


def restyle_car(root):
    """Per-shot paint balance: the film has a bright upper band and a darker grey-green window
    band / cargo band; the asset uses one white for both. Also darken the band plating."""
    white = bpy.data.materials.get("car_white")
    band = bpy.data.materials.get("car_band_smooth")
    plate = bpy.data.materials.get("car_plate_white")
    bright = tint(white, (.76,.85,.84), "x02_car_white_bright")
    core = tint(white, 0.42, "x02_car_core_dark")
    band_d = tint(band, 0.52, "x02_car_band_dark") if band else None
    plate_d = tint(plate, 0.53, "x02_car_plate_dim") if plate else None
    grey = bpy.data.materials.get("car_grey")
    grey_d = tint(grey, 0.35, "x02_car_grey_dark") if grey else None
    for o in root.children_recursive:
        if o.type != 'MESH':
            continue
        nm = o.name
        for slot in o.material_slots:
            m = slot.material
            if m is None:
                continue
            if m.name == "car_white":
                if nm.startswith(("hull_upper", "hull_shoulders")):
                    slot.material = bright
                elif nm.startswith("hull_core"):
                    slot.material = core
            elif m.name == "car_band_smooth" and band_d is not None:
                slot.material = band_d
            elif m.name == "car_plate_white" and plate_d is not None:
                slot.material = plate_d
            elif m.name == "car_grey" and grey_d is not None and nm.startswith("side_doors"):
                slot.material = grey_d
    print("[x02] car paint restyled")


def build_car():
    root = sr.asset.load("car")
    for n in ("cargo_plates_py", "plate_markings_py", "number_strips_py","upper_band_markings_py"):
        o = find_child(root, n)
        if o is not None:
            o.hide_render = True
            o.hide_viewport = True
            print("[x02] hidden asset part", o.name)
    restyle_car(root)
    return root



def mesh(name, verts, faces, mat):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    sc.collection.objects.link(obj)
    data.materials.append(mat)
    return obj


def cut_loading_bay(root):
    hull = find_child(root, "hull_core")
    hull.data = hull.data.copy()
    cutter = sr.geo.box("cargo_cut", (14.76, 7.0, 6.0), loc=(0, 13.35, 1.76))
    mod = hull.modifiers.new("Recess behind the lifting door", 'BOOLEAN')
    mod.operation = 'DIFFERENCE'
    mod.solver = 'EXACT'
    mod.object = cutter
    bpy.context.view_layer.objects.active = hull
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter, do_unlink=True)


def roof_recess(root):
    # Continuous sloping skin wraps the rounded ends of the dark roof recess.
    # Its lower edge lies on the asset's shoulder slope. The well has a vertical back.
    outline=[(288,-18),(297,12),(305,33),(311,43),(319,48),(332,49),
             (353,42),(378,38),(499,37),(532,35),(744,35),(778,37),
             (925,37),(944,35),(951,31),(956,23),(970,-17)]
    original=find_child(root,"hull_upper").data.materials[0]
    seal=sr.mat.paint("roof recess gasket",(.024,.034,.035),rough=.73)
    rim=sr.mat.paint("roof opening cast lip",(.35,.37,.31),rough=.49,wear=.62)
    inner=sr.mat.paint("roof well liner",(.038,.052,.055),rough=.64,wear=.60)
    view,projection=sr.proj._cam_at(cam,KEY)
    eye=view.inverted().translation
    normal=Vector((0,1,.6))
    def skin(px,py,offset):
        b=sr.proj._unproject_with(view,projection,(px,py),35)
        plane=16+.6*8.35+offset
        return eye+(b-eye)*((plane-normal.dot(eye))/normal.dot(b-eye))
    for i,((x,y),(u,v)) in enumerate(zip(outline,outline[1:])):
        strips=[(y-5,v-5,y,v,.24,seal),(y,v,y+5,v+5,.22,rim),
                (y+5,v+5,72,72,.11,original)]
        for j,(top1,top2,bt1,bt2,off,mat) in enumerate(strips):
            mesh(f"roof throat {i}.{j}", [skin(x,top1,off),skin(u,top2,off),
                 skin(u,bt2,off),skin(x,bt1,off)],[(0,3,2,1)],mat)
        # A shaded rear wall with intermittent ribs, gasket bolts and cooling slots.
        if v>0 or y>0:
            pts=[(x,-21),(u,-21),(u,v-5),(x,y-5)]
            mesh(f"well rear casing {i}",[unproject_plane(a,b,'y',13.45) for a,b in pts],
                 [(0,3,2,1)],inner)
    for i in range(39):
        px=320+i*16.5
        y=26 if 351<px<945 else 15
        p=unproject_plane(px,y,'y',13.56)
        sr.geo.box(f"roof inset slat {i}",(.041,.08,.67+(i%3)*.07),loc=p,
                   mat=rim if i%5==0 else seal)
    for i in range(7):
        x=350+i*93
        p=unproject_plane(x,22,'y',13.60)
        sr.geo.box(f"roof well equipment {i}",(2.75,.12,.18),loc=p,mat=seal)
    # Recessed tool covers and jogged panel edges interrupt the shoulder sheets.
    for side in (-1,1):
        for k,x in enumerate((91,168,238,305)):
            a=633+side*x
            direction=side*(4 if k>0 else 1)
            path=[(a+direction*2,52),(a,64),(a-direction*2,126),
                  (a-direction*5,131),(a-direction*8,142)]
            for j,((u,v),(xx,yy)) in enumerate(zip(path,path[1:])):
                mesh(f"shoulder panel break {side} {k}.{j}",
                     [skin(u,v,.021),skin(xx,yy,.021),skin(xx+.65,yy,.021),skin(u+.65,v,.021)],
                     [(0,1,2,3)],rim)
        for k in range(7):
            xx=633+side*(50+42*k)
            yy=79+(k%3)*13
            for j,w in enumerate((3.9,2.3,1.5)):
                mesh(f"inspection stencil {side}.{k}.{j}",
                    [skin(xx,yy+j*1.05,.021),skin(xx+w,yy+j*1.05,.021),
                     skin(xx+w,yy+j*1.05+.37,.021),skin(xx,yy+j*1.05+.37,.021)],[(0,3,2,1)],inner)
    # Map each glyph to its measured paint bounds on the sloping metal.
    ink=sr.mat.paint("upper hull factory stencil",(.019,.030,.031),rough=.61,wear=.42)
    for word,(x,y,w,h),font in [
         ("UEG",(143,76,117,26),"arialbi.ttf"),("SEV",(971,72,42,12),"arialbd.ttf"),
         ("02",(1027,72,101,37),"arialbd.ttf")]:
        ob=sr.geo.label(word,1.,loc=(0,0,0),mat=ink,font="C:/Windows/Fonts/"+font,extrude=.0002)
        src=[v.co.copy() for v in ob.data.vertices]
        xmin,xmax=min(p.x for p in src),max(p.x for p in src)
        ymin,ymax=min(p.y for p in src),max(p.y for p in src)
        for v,p in zip(ob.data.vertices,src):
            v.co=skin(x+w*(p.x-xmin)/(xmax-xmin),y+h*(ymax-p.y)/(ymax-ymin),.045+p.z)
        ob.name="Hull designation "+word


def build_gate():
    root = pivot("gate_root",(0,0,0))
    # From back edge to sloping top, rolled lip, jamb, and recessed apron-facing panel.
    section = [(GATE_BACK,0), (GATE_FRONT-.05,-.44), (GATE_FRONT,-.48),
               (GATE_FRONT,-.60),(GATE_FRONT-.085,-.66),(GATE_FRONT-.085,-3.82),
               (GATE_BACK,-3.82)]
    verts = [(side*(7.42 if z>-.67 else 7.13), y,z) for side in (-1,1) for y,z in section]
    n=len(section)
    faces=[tuple(range(n-1,-1,-1)),tuple(range(n,n*2))]
    faces.extend((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))
    door=mesh("Lifting cargo gate",verts,faces,M["gate"])
    door.parent=root
    edge=sr.mat.paint("gate rubbed chamfer",(.22,.235,.184),rough=.43,wear=.7)
    door.data.materials.append(edge)
    door.data.polygons[3].material_index=1
    ink=sr.mat.paint("gate washed stencil",(.026,.035,.032),rough=.75,wear=.58)
    y = GATE_FRONT-.078
    # Flat winged crane emblem printed on the central plate.
    def decal(name, points, material, offset=0):
        item=mesh(name,[(x,y+offset,z-1.79) for x,z in points],
                  [tuple(range(len(points)))],material)
        item.parent=root
    disc=[(.93*math.cos(i*math.tau/64),.46*math.sin(i*math.tau/64)) for i in range(64)]
    decal("oval gate seal",disc,ink)
    for side in (-1,1):
        for i, (reach, z) in enumerate(((2.05,.17),(1.94,.045),(1.78,-.08),(1.56,-.205))):
            decal(f"wing_{side}_{i}", [(side*x,zz) for x,zz in
                  [(.97,z),(reach,z),(reach-.07,z-.068),(.97,z-.068)]],ink)
        decal(f"seal tower {side}",[(side*x,z) for x,z in
              [(.026,.37),(.095,.07),(.194,-.14),(.46,-.33),(.26,-.29),(.075,-.08)]],
              M["gate"],.002)
    label=sr.geo.label("02",.43,loc=(-6.32,y+.007,-1.41),rot=(90,0,180),
                       mat=ink,font=r"C:\Windows\Fonts\arialbi.ttf")
    label.scale.x=1.4
    label.parent=root
    for f,py in GATE_EDGE:
        root.location.z=unproject_plane(630,py,'y',GATE_BACK,frame=f).z
        root.keyframe_insert(data_path="location",frame=f)
    return root


def pavement(name,paint=None):
    # Oil collects in shallow hollows. The wheel paths polish the aggregate lengthwise.
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    graph=mat.node_tree
    new=graph.nodes.new
    link=graph.links.new
    bs=graph.nodes.get("Principled BSDF")
    coord=new("ShaderNodeNewGeometry").outputs["Position"]
    vec=new("ShaderNodeVectorMath")
    vec.operation='MULTIPLY'
    link(coord,vec.inputs[0])
    vec.inputs[1].default_value=(1.8,.23,1)
    def noise(socket,scale,detail):
        n=new("ShaderNodeTexNoise")
        link(socket,n.inputs["Vector"])
        n.inputs["Scale"].default_value=scale
        n.inputs["Detail"].default_value=detail
        return n.outputs["Fac"]
    fine=noise(coord,25,3)
    tracks=noise(vec.outputs[0],1.1,4)
    pools=noise(coord,.57,3)
    def ramp(socket,stops):
        r=new("ShaderNodeValToRGB")
        link(socket,r.inputs[0])
        col=r.color_ramp
        for i,(pos,rgb) in enumerate(stops):
            e=col.elements[i] if i<2 else col.elements.new(pos)
            e.position=pos
            e.color=(*rgb,1)
        return r.outputs[0]
    stops=[(.19,(.057,.052,.032)),(.78,(.275,.240,.152)),
           (.45,(.148,.139,.091)),(.58,(.18,.169,.114))]
    if paint:
        stops=[(.24,(.12,.108,.071)),(.62,paint),(.47,tuple(c*.67 for c in paint))]
    else:
        stops=[(p,(r*.47,g*.435,b*.32)) for p,(r,g,b) in stops]
    link(ramp(tracks,stops),bs.inputs["Base Color"])
    link(ramp(pools,[(.29,(.32,)*3),(.58,(.83,)*3)]),bs.inputs["Roughness"])
    bump=new("ShaderNodeBump")
    bump.inputs["Strength"].default_value=.28
    bump.inputs["Distance"].default_value=.015
    link(fine,bump.inputs["Height"])
    link(bump.outputs[0],bs.inputs["Normal"])
    return mat


def build_apron():
    road=pavement("Wet ochre service concrete")
    white=pavement("worn chalk paint",(.40,.40,.305))
    yellow=pavement("worn amber lane paint",(.38,.28,.073))
    # One common plane for concrete, painted marks, trolley tyres and feet.
    mesh("sloped loading apron",[(x,y,apron_z(y)) for x,y in
         [(-40,15.8),(-40,53),(40,53),(40,15.8)]],[(0,3,2,1)],road)
    def stripe(name,a,b,width,mat,broken=False):
        p,q=ground(*a),ground(*b)
        direction=(q-p).normalized()
        side=Vector((-direction.y,direction.x,0)).normalized()*width*.5
        spans=[(0.,1.)] if not broken else [(i/12,(i+.54)/12) for i in range(12)]
        faces,verts=[],[]
        for t0,t1 in spans:
            k=len(verts)
            for v in [p.lerp(q,t0)-side,p.lerp(q,t0)+side,p.lerp(q,t1)+side,p.lerp(q,t1)-side]:
                verts.append((v.x,v.y,apron_z(v.y)+.003))
            faces.append((k,k+1,k+2,k+3))
        mesh(name,verts,faces,mat)
    stripe("centreline",(608,570),(646,413),.082,yellow)
    stripe("port loading lane",(478,573),(565,481),.09,yellow)
    stripe("loading dashes left",(365,568),(530,439),.06,white,True)
    stripe("loading dashes centre",(528,567),(594,453),.064,white,True)
    stripe("loading dashes starboard",(959,562),(836,447),.062,white,True)
    for i in range(31):
        y=25.5+i*.37
        x=-6.28
        a=[(x-.83,y-.22),(x,y+.22),(x,y+.30),(x-.83,y-.14)]
        mesh(f"pedestrian hatch {i}",[(x,y,apron_z(y)+.005) for x,y in a],[(0,1,2,3)],white)
    # Rubber expansion seals running across the apron.
    joint=sr.mat.paint("lane joint",(.05,.048,.031),rough=.91)
    for y in (24.3,29.5,34.4,39.3):
        mesh(f"apron joint {y}",[(x,yy,apron_z(yy)+.002) for x,yy in
             [(-20,y),(-20,y+.017),(20,y+.017),(20,y)]],[(0,1,2,3)],joint)


def light_yard():
    sr.look.day(sc,sun_rot_deg=SUN_ROT,key=SUN_KEY,haze=.6,sky_strength=.47,
                fog=0,grade_strength=.90,glow=.20,vignette=.12,grain=GRAIN,
                exposure=-.22,haze_rgb=(.23,.33,.31))
    sr.look._depth_haze(sc,sc.node_tree,.00095,(.23,.33,.31),cap=.052)
    bpy.data.objects['look_sun'].data.angle=radians(8.5)
    # The open strip between the overhead docks admits warm daylight at the hull centre.
    well=bpy.data.lights.new("Open daylight shaft",'SPOT')
    lamp=bpy.data.objects.new(well.name,well)
    sc.collection.objects.link(lamp)
    lamp.location=(.6,23,14.8)
    lamp.rotation_euler=(Vector((0,15,9.7))-lamp.location).to_track_quat('-Z','Y').to_euler()
    well.energy=18600
    well.color=(1,.98,.66)
    well.spot_size=radians(118)
    well.spot_blend=.8
    well.shadow_soft_size=1.15
    sr.light.area("Left gallery sky bounce",(5,29,4.2),(12,26,2.4),5,800,(.63,.81,.84))
    sr.light.area("Apron reflected sky",(1,28,10),(0,31,-.3),11,240,(.84,.90,.85))
    # The end bays of the terminal shade the two hull shoulders.
    for x in (-13.2,30.8):
        sr.geo.box(f"upper dock canopy {x}",(25,17,.41),loc=(x,16.4,18),mat=M["rail"])
    # The gantry crosses the approach short of the parking marks.
    sr.geo.box("overhead service gallery",(31,2.4,.40),loc=(12,27.8,13.7),mat=M["rail"])
    # The wider port gallery shades the left half of the route. The gap between
    # two spans leaves a transverse strip of daylight near the front wheels.
    sunward=bpy.data.objects['look_sun'].rotation_quaternion @ Vector((0,0,1))
    shift=sunward*(23/sunward.z)
    for j,outline in enumerate((
        [(237,385),(623,385),(599,439),(584,481),(310,484)],
        [(-380,525),(535,516),(502,592),(-380,600)])):
        pts=[ground(x,y)+shift for x,y in outline]
        mesh(f"port overhead gallery span {j}",pts,[tuple(range(len(pts)))],M["rail"])
    bounce=sr.light.area("Truck roof skylight",(7,38.5,6.8),(5,33.8,1.1),4.5,760,(.86,.91,.85))
    bounce.data.specular_factor=.055
    # Yard members outside the view cast the foreground cross-shadow and slatted bands.
    for i,(x,y,z,sx,sy) in enumerate(((4.3,37,11,7,.35),(5,37.8,11,8,.21),
                                      (-3,40,13,13,.65),(-3,40.8,13,13,.2))):
        sr.geo.box(f"Upper yard crossbeam {i}",(sx,sy,.35),loc=(x,y,z),mat=M["rail"])


def gallery_glazing(dock):
    # Above the battered white curb, figures remain visible through the safety
    # screens. A separate opaque rear wall gives the gallery its warm backing.
    wall=find_child(dock,"right_retaining_wall")
    bpy.context.view_layer.update()
    eye=cam.matrix_world.translation.copy()
    # The retained concrete assembly now forms the rear wall of the narrow passage.
    wall.data=wall.data.copy()
    transform=wall.matrix_world
    restore=transform.inverted()
    for v in wall.data.vertices:
        point=transform@v.co
        v.co=restore@(eye+1.20*(point-eye))
    cement=bpy.data.materials["terminal_cement"]
    for slot in wall.material_slots:
        if slot.material==cement:
            slot.material=tint(cement,(.59,.56,.48),"dock backing in shade")
    smoked=bpy.data.materials.new("Dusty safety glazing")
    smoked.use_nodes=True
    g=smoked.node_tree
    shader=g.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value=(.213,.24,.187,1)
    shader.inputs["Roughness"].default_value=.36
    te=g.nodes.new("ShaderNodeTexNoise")
    te.inputs["Scale"].default_value=2.7
    te.inputs["Detail"].default_value=3
    vec=g.nodes.new("ShaderNodeVectorMath")
    vec.operation='MULTIPLY'
    vec.inputs[1].default_value=(2,2,.19)
    g.links.new(g.nodes.new("ShaderNodeNewGeometry").outputs["Position"],vec.inputs[0])
    g.links.new(vec.outputs[0],te.inputs["Vector"])
    alpha=g.nodes.new("ShaderNodeMath")
    alpha.operation='MULTIPLY_ADD'
    alpha.inputs[1].default_value=.33
    alpha.inputs[2].default_value=.065
    g.links.new(te.outputs["Fac"],alpha.inputs[0])
    g.links.new(alpha.outputs[0],shader.inputs["Alpha"])
    smoked.surface_render_method='BLENDED'
    curb=sr.mat.hull_white("Abraded concrete barrier",wear=.91,panel=2.75)
    g=curb.node_tree
    bs=next(n for n in g.nodes if n.type=='BSDF_PRINCIPLED')
    noise=g.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value=2.0
    scale=g.nodes.new("ShaderNodeVectorMath")
    scale.operation='MULTIPLY'
    scale.inputs[1].default_value=(2.6,2.6,.3)
    g.links.new(g.nodes.new("ShaderNodeNewGeometry").outputs["Position"],scale.inputs[0])
    g.links.new(scale.outputs[0],noise.inputs["Vector"])
    streak=g.nodes.new("ShaderNodeValToRGB")
    streak.color_ramp.elements[0].position=.33
    streak.color_ramp.elements[0].color=(.22,.26,.22,1)
    streak.color_ramp.elements[1].position=.71
    g.links.new(noise.outputs["Fac"],streak.inputs[0])
    mix=g.nodes.new("ShaderNodeMixRGB")
    mix.blend_type='MULTIPLY'
    mix.inputs[0].default_value=1
    g.links.new(bs.inputs["Base Color"].links[0].from_socket,mix.inputs[1])
    g.links.new(streak.outputs[0],mix.inputs[2])
    g.links.new(mix.outputs[0],bs.inputs["Base Color"])
    rail=sr.mat.paint("Barrier galvanised channel",(.23,.25,.22),rough=.42,wear=.75)
    top=[at_px(909,360,30),at_px(1305,371,15)]
    bottom=[at_px(909,418,30),at_px(1305,558,15)]
    for i in range(13):
        a,b=i/13,(i+1)/13
        t0,t1=top[0].lerp(top[1],a),top[0].lerp(top[1],b)
        p0,p1=bottom[0].lerp(bottom[1],a),bottom[0].lerp(bottom[1],b)
        h0,h1=p0.lerp(t0,.153),p1.lerp(t1,.153)
        inward=Vector((.23,.045,0))
        # Raked cast-concrete foot catches daylight across its broad bevel.
        mesh(f"plinth bevel {i}",[p0+inward,p1+inward,h1,h0],[(0,1,2,3)],curb)
        mesh(f"laminated barrier {i}",[h0,h1,t1,t0],[(0,1,2,3)],smoked)
        sr.geo.tube(f"barrier upright {i}",h0,t0+Vector((0,0,.03)),.036,
                    verts=8,mat=rail)
        sr.geo.tube(f"barrier foot gasket {i}",h0,h1,.022,verts=8,mat=rail)
    for name in ("glass","glass_light"):
        material=bpy.data.materials.get("terminal_"+name)
        bs=next(n for n in material.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        bs.inputs["Specular IOR Level"].default_value=.13
    for ob in dock.children_recursive:
        if ob.type=='LIGHT' and ob.name.startswith("freight_ceiling_bounce"):
            ob.data.energy*=.42
    # Service risers and their elbows remain visible through the side galleries.
    # The narrow, pale vertical strips beneath the bridge catch the low sun.
    steel=bpy.data.materials["terminal_steel"]
    chalk=bpy.data.materials["terminal_chalk"]
    for side,columns,depth in (("port",[19,32,38,57,69,83],17),
                                ("starboard",[1146,1154,1165,1194,1237],19)):
        for i,x in enumerate(columns):
            z0=203+i%3*3 if side=="port" else 204-i*2.7
            z1=330-i*1.2 if side=="port" else 330+i*1.15
            a=at_px(x,z0,depth)
            b=at_px(x+1,z1,depth)
            r=.022+(i%3)*.012
            mat=steel if side=="port" else chalk
            sr.geo.tube(f"{side} service riser {i}",a,b,r,8,mat)
            for j,pos in enumerate((.14,.19,.62,.67)):
                mid=a.lerp(b,pos)
                sr.geo.cyl(f"{side} riser flange {i}.{j}",r*1.5,.031,loc=mid,verts=10,mat=rail)
            sr.geo.tube(f"{side} riser elbow {i}",b,b+Vector((.27,0,-.08)),r,8,mat)


def build_steam():
    for i,(px,py,w,h,depth,rgb,density,ms) in enumerate(BANKS):
        u=depth/(1280*LENS/36)
        puff=sr.fx.smoke_volume(f"rolling vapour {i}",at_px(px,py,depth),
            (w*u,4.6,h*u),density,rgb,noise_scale=1.22,drift=(.61,.05,.42),
            ms=ms,kind="bank",seed=7.9+i*1.31)
        puff.visible_shadow=False
    for px,py,w,h,depth in [(585,413,860,132,26),(303,453,390,113,25),(809,458,340,95,23)]:
        u=depth/1088
        sr.fx.smoke_volume(f"ground mist {px}",at_px(px,py,depth),(w*u,2.8,h*u),
            .112,(.60,.65,.56),noise_scale=1.1,drift=(-.52,.2,.045),ms=.85,seed=px)
    vapour_fringe()
    ground_dust()


def ground_dust():
    """Shallow windblown dust across the wheel contact patches, thickening as the truck approaches."""
    from sr.fx import _Graph
    domain=sr.geo.box("Ground-level dust", (45,28,4.7),loc=(0,30,.12))
    medium=bpy.data.materials.new("Suspended yard dust")
    domain.data.materials.append(medium)
    g=_Graph(medium)
    coord=g.node("ShaderNodeTexCoord").outputs["Generated"]
    xyz=g.components(coord)
    # The road falls 1.31 m along the volume; follow its surface.
    height=g.op('ADD',g.op('MULTIPLY',xyz['Z'],4.7),
         g.op('ADD',-2.36,g.op('MULTIPLY',xyz['Y'],1.31)))
    profile=g.ramp(height,[(0,.96),(.32,.88),(.65,.52),(.99,.035)],"Dust height above apron")
    shifted=g.drift(coord,(.0014,0,-.0007))
    field=g.noise(shifted,4.3,3.4,.003,12.4)['Fac']
    holes=g.ramp(field,[(.23,.29),(.66,.94)],"Thin channels in settling dust")
    envelope=g.op('MULTIPLY',profile,holes)
    strength=g.node("ShaderNodeValue","Traffic dust buildup")
    strength.outputs[0].driver_add("default_value").driver.expression="0.045+0.050*min(max((frame-54)/68,0),1)"
    sunlit_lane=g.ramp(xyz["X"],[(.44,1),(.61,.31)],"Dock shadow over port lane")
    density=g.op('MULTIPLY',strength.outputs[0],g.op('MULTIPLY',envelope,sunlit_lane))
    volume=g.node("ShaderNodeVolumePrincipled")
    g.put(density,volume.inputs["Density"])
    volume.inputs["Density Attribute"].default_value=""
    volume.inputs["Color Attribute"].default_value=""
    volume.inputs["Color"].default_value=(.72,.68,.48,1)
    volume.inputs["Emission Color"].default_value=(.49,.50,.35,1)
    g.put(g.op('MULTIPLY',density,.66),volume.inputs["Emission Strength"])
    g.put(volume.outputs[0],g.node("ShaderNodeOutputMaterial").inputs["Volume"])


def vapour_fringe():
    # Small backlit rolling edges fall below the volumetric grid size. A cross-section
    # of continuous advected noise on each fringe supplies their extinction and light.
    from sr.fx import _Graph
    colours=[(.071,.125,.132),(.23,.32,.30),(.62,.69,.59),(1.44,1.54,1.22)]
    layers=[
        (1145,21,340,158,26.3,0),(1190,32,198,178,25.9,0),
        (1110,-16,204,139,25.7,1),(1257,78,155,142,25.4,1),
        (1200,-15,170,124,25.2,2),(1256,19,134,150,24.9,3),
        (1289,94,124,151,24.7,3),(1238,90,90,81,24.6,2),
        (1033,-31,143,109,25.7,2),(1114,-29,94,89,25.4,2),
        (87,63,164,194,25.2,1),(82,5,180,147,24.9,2),
        (54,33,129,161,24.7,3),(40,0,143,151,24.6,3),
        (12,91,87,114,24.4,2),(129,185,98,158,26.2,0),
        (158,230,95,106,25.7,0),(143,166,69,111,25.4,0),
        (1282,13,169,173,24.3,3),(1283,61,114,145,24.2,3),
        (-6,11,121,161,24.0,3)]
    for i,(px,py,w,h,depth,level) in enumerate(layers):
        m=bpy.data.materials.new(f"Aerosol fringe {i}")
        g=_Graph(m)
        uv=g.node("ShaderNodeTexCoord").outputs["UV"]
        plane=g.vec('SUBTRACT',g.vec('MULTIPLY',uv,(2,2,0)),(1,1,0))
        adv=g.drift(plane,(.006,0 if i%3 else -.004,0))
        big=g.noise(adv,1.3,3,.003,4.2+i*.91,distortion=.45)
        fine=g.noise(adv,3.3,3.3,.005,2.53+i*1.7,distortion=.33)['Fac']
        warp=g.vec('MULTIPLY',g.vec('SUBTRACT',big['Color'],(.5,.5,.5)),(.78,.78,0))
        radius=g.vec('LENGTH',g.vec('ADD',plane,warp))
        field=g.op('ADD',g.op('SUBTRACT',.79,radius),g.op('MULTIPLY',g.op('SUBTRACT',fine,.5),.65))
        density=.42 if i in (15,16,17) else .98
        alpha=g.ramp(field,[(0,0),(.11,.20*density),(.34,.85*density),(.55,density)],"Turbulent boundary")
        light=g.op('ADD',g.op('MULTIPLY',fine,.77),g.op('MULTIPLY',big['Fac'],.35))
        rgb=colours[level]
        color=g.ramp(light,[(.31,tuple(a*.55 for a in rgb)),(.51,rgb),
                      (.72,tuple(a*1.63 for a in rgb))],"Sunlit curls")
        shader=g.node("ShaderNodeMixShader")
        g.put(alpha,shader.inputs[0])
        g.put(g.node("ShaderNodeBsdfTransparent").outputs[0],shader.inputs[1])
        g.put(g.emission(color,1.),shader.inputs[2])
        g.put(shader.outputs[0],g.node("ShaderNodeOutputMaterial").inputs["Surface"])
        m.surface_render_method='BLENDED'
        ob=sr.proj.quad_at(f"Sheared vapour {i}",cam,KEY,
              [(px-w/2,py+h/2),(px+w/2,py+h/2),(px+w/2,py-h/2),(px-w/2,py-h/2)],depth,mat=m)
        ob.visible_shadow=False
        start=ob.location.copy()
        wind=Vector((.16,.03,.21))*(.8+i%4*.15)
        for frame in (F0,F1):
            ob.location=start+wind*((frame-KEY)/30.)
            ob.keyframe_insert("location",frame=frame)


def lens_finish():
    tree=sc.node_tree
    grade=tree.nodes["grade_neutral"]
    grade.inputs["Color Lift"].default_value=(1.004,1.013,1.022,1)
    grade.inputs["Color Gamma"].default_value=(.973,1.031,1.032,1)
    grade.inputs["Color Gain"].default_value=(1.00,1.019,.987,1)
    output=tree.nodes.get("out")
    image=output.inputs["Image"].links[0].from_socket
    # Native gate on the source print leaves a 12 px black edge at either side.
    mask=tree.nodes.new("CompositorNodeBoxMask")
    mask.x=.5
    mask.y=.5
    mask.mask_width=1256/1280
    mask.mask_height=1.
    mul=tree.nodes.new("CompositorNodeMixRGB")
    mul.blend_type='MULTIPLY'
    mul.inputs[0].default_value=1
    tree.links.new(image,mul.inputs[1])
    tree.links.new(mask.outputs[0],mul.inputs[2])
    tree.links.new(mul.outputs[0],output.inputs[0])


sc = sr.scene.reset(SHOT,F0,F1)
sc.eevee.volumetric_start=7.0
sc.eevee.volumetric_end=47.0
sc.eevee.volumetric_sample_distribution=.27
from camera_r2 import build_camera, bind_dock
from cabin_r2 import build as build_cabin_face
from traffic_r2 import build_traffic
M["gate"] = sr.mat.paint("x02_gate", (.060,.069,.061), rough=.61, wear=.65)
M["rail"] = sr.mat.metal_dark("x02_rail", rough=.57)
cam=build_camera()
sc.frame_set(KEY)
car=build_car()
cut_loading_bay(car)
roof_recess(car)
build_cabin_face(cam)
build_gate()
build_apron()
light_yard()
build_steam()
terminal=sr.asset.load("x02_terminal")
bind_dock(terminal)
gallery_glazing(terminal)
build_traffic(globals())
lens_finish()
sc.frame_set(KEY)
sr.scene.save(SHOT_DIR/"scene.blend")
