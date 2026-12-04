"""Loading terminal for the car-facing shot, built in the calibrated frame-94 coordinates."""
import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import json
import math
import random
from pathlib import Path

import bpy
from mathutils import Euler, Vector
import sr

ASSET = "x02_terminal"
ROOT = Path(__file__).resolve().parents[2]
SHOT = ROOT / "shots/x02_cargo_gate"
EYE = Vector((-1.051, 51.273, 2.590))
ROT = Euler(tuple(map(math.radians, (91.768, -0.179, 181.158)))).to_matrix()
FOCAL = 1280 * 30.6 / 36
FRONT = ROT @ Vector((0, 0, 1))
UP = Vector((0, 0, 1))
RNG = random.Random(114)
TRACES = json.loads((SHOT / "triangulated.json").read_text())["lines"]


def point(x, y, d):
    return EYE + ROT @ Vector(((x - 640) * d / FOCAL, (282 - y) * d / FOCAL, -d))


def traced(name, defaults):
    if name in TRACES:
        return [Vector(p) for p in TRACES[name]]
    return [point(*p) for p in defaults]


def offset(edge, distance):
    return [p + distance for p in edge]


def palette():
    colors = {
        "cement": (.164, .148, .105), "coping": (.305, .291, .225),
        "shadow": (.028, .037, .035), "joint": (.066, .067, .056),
        "chalk": (.46, .462, .38), "steel": (.175, .185, .166),
        "case": (.052, .031, .024), "back": (.012, .009, .008),
        "oxblood": (.081, .029, .018), "brass": (.19, .133, .067),
        "ochre": (.28, .231, .105), "ink": (.026, .033, .031),
        "glass": (.028, .040, .040), "rubber": (.01, .014, .014),
        "suit": (.096, .092, .066), "glass_light": (.046, .062, .060),
        "cement_left": (.083, .091, .078), "steel_left": (.087, .098, .091)
    }
    mats = {k: sr.mat.paint("terminal_" + k, v, rough=.25 if "glass" in k else .73, wear=.7)
            for k, v in colors.items()}
    mats["light"] = sr.mat.emit("terminal_incandescent", (1, .47, .16), 2.2)
    return mats


class Batch:
    """Closed plates and round sections accumulated into one mesh per editable assembly."""
    def __init__(self):
        self.vertices, self.faces, self.ids, self.slots = [], [], [], []

    def solid(self, vertices, faces, material):
        base = len(self.vertices)
        self.vertices.extend(vertices)
        if material not in self.slots:
            self.slots.append(material)
        self.ids.extend([self.slots.index(material)] * len(faces))
        self.faces.extend([tuple(base + i for i in f) for f in faces])

    def plate(self, a, b, c, d, thick, mat):
        face = [a, b, c, d]
        vertices = face + [p - thick for p in face]
        self.solid(vertices, [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)], mat)

    def tube(self, a, b, r, mat, sides=8):
        direction = b - a
        if direction.length < .0001:
            return
        u = direction.normalized().cross(FRONT)
        if u.length < .001:
            u = direction.normalized().cross(UP)
        u.normalize()
        v = direction.normalized().cross(u)
        ring = [r * (u * math.cos(k*math.tau/sides) + v * math.sin(k*math.tau/sides)) for k in range(sides)]
        ends = [tuple(reversed(range(sides))), tuple(range(sides, sides*2))]
        self.solid([p+w for p in (a,b) for w in ring], ends + [(k,(k+1)%sides,(k+1)%sides+sides,k+sides) for k in range(sides)], mat)

    def finish(self, name):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.vertices, [], self.faces)
        for mat in self.slots:
            mesh.materials.append(M[mat])
        mesh.polygons.foreach_set("material_index", self.ids)
        mesh.update()
        ob = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(ob)
        return ob


class Facade:
    """Ruled front surface between its surveyed upper and lower edges."""
    def __init__(self, upper, lower):
        self.upper, self.lower = upper, lower

    def p(self, u, v, front=0):
        a = self.upper[0].lerp(self.upper[1], u)
        b = self.lower[0].lerp(self.lower[1], u)
        return a.lerp(b, v) + FRONT * front

    def tile(self, batch, u0, u1, v0, v1, mat, front=0, thickness=.04):
        batch.plate(self.p(u0,v0,front), self.p(u1,v0,front), self.p(u1,v1,front),
                    self.p(u0,v1,front), FRONT*thickness, mat)

    def rod(self, batch, u0, v0, u1, v1, r, mat, front=.02):
        batch.tube(self.p(u0,v0,front), self.p(u1,v1,front), r, mat)


def retaining_walls():
    for left in (True, False):
        tag = "left" if left else "right"
        far = point(318,365,31) if left else point(908,363,30)
        near = point(-25,381,16) if left else point(1305,374,15)
        lower = [point(-25,528,16), point(318,406,31)] if left else [point(908,415,30),point(1305,559,15)]
        wall = Facade([near,far] if left else [far,near], lower)
        b = Batch()
        wall.tile(b,0,1,0,1,"joint",thickness=.38)
        for j in range(10):
            lo,hi = j/10,(j+1)/10
            wall.tile(b,lo+.001,hi-.001,.019,.91,"cement_left" if left else "cement",.045,.045)
            wall.tile(b,lo+.001,lo+.008,.005,.93,"steel_left" if left else "coping",.075,.03)
            wall.tile(b,lo,hi,.91,1.025,"coping",.1,.17)
            for y in (.08,.82):
                wall.rod(b,lo+.005,y,lo+.005,y+.013,.014,"joint",.086)
            if j%3==0:
                wall.tile(b,lo+.04,lo+.06,.29,.36,"joint",.048,.012)
                for i in range(3):
                    wall.rod(b,lo+.042,.303+i*.019,lo+.058,.303+i*.019,.006,"steel",.061)
        wall.tile(b,0,1,-.015,.015,"coping",.05,.18)
        wall.tile(b,0,1,-.045,-.016,"steel",.01,.24)
        b.finish(tag+"_retaining_wall")


def enclosed_bridges():
    specs = [
        ("left", ((10,115,17),(155,141,25)), ((10,201,17),(155,212,25))),
        ("right", ((1090,142,25),(1260,108,16)), ((1092,213,25),(1260,194,16))),
    ]
    for tag, top, bottom in specs:
        face = Facade(traced(tag+"_bridge.roof",top),traced(tag+"_bridge.sill",bottom))
        b = Batch()
        frame = "steel_left" if tag=="left" else "chalk"
        outer = (-.98, 0) if tag=="left" else (1,1.66)
        face.tile(b,min(0,outer[0]),max(1,outer[1]),0,1,"shadow",-.12,.53)
        face.tile(b,*outer,.08,.89,"glass",-.07)
        face.tile(b,*outer,-.035,.06,frame,.07,.48)
        face.tile(b,*outer,.895,1.015,frame,.08,.40)
        for k in range(1,6):
            u=outer[0]+(outer[1]-outer[0])*k/6
            face.tile(b,u,u+.009,.05,.97,frame,.03)
            face.rod(b,u,.88,u+.09,.13,.014,frame)
        n = 8
        for i in range(n):
            l,r=i/n,(i+1)/n
            face.tile(b,l+.008,r-.008,.08,.89, "glass_light" if i%3==0 else "glass",-.07)
            face.tile(b,l,l+.009,.045,.964,frame,.03)
            if i%3!=1:
                face.rod(b,l+.012,.88 if i%2 else .11,r-.012,.11 if i%2 else .88,.013,frame,.04)
        face.tile(b,-.01,1.01,-.035,.06,frame,.07,.48)
        face.tile(b,-.01,1.01,.895,1.015,frame,.08,.40)
        face.tile(b,-.01,1.01,.973,1.01,"steel",.1)
        for u in (0,.05,.975,1):
            face.tile(b,u-.009,u+.009,.03,.99,frame,.085,.22)
        for u in (.18,.78):
            p = face.p(u,1,.09)
            pts = [p,p+Vector((0,0,-.35)),p+Vector((.075,0,-.44)),p+Vector((.14,0,-.34)),p+Vector((.15,0,-.045))]
            for a,c in zip(pts,pts[1:]):
                b.tube(a,c,.014,"rubber")
        b.finish(tag+"_bridge_motion")


def deck(tag, top, bottom, side, n):
    face = Facade(top, bottom)
    b=Batch()
    face.tile(b,0,1,0,1,"steel_left" if side=="left" else "coping",.03,.50)
    face.tile(b,0,1,.56,.64,"joint",.045,.02)
    for i in range(n):
        face.tile(b,i/n,i/n+.004,.02,.99,"joint",.041)
    # Folded channel frame and grating across the deck, extending away from the aisle.
    inward = Vector((.8 if side=="left" else -.8,0,0))
    b.plate(top[0], top[1],top[1]+inward,top[0]+inward,UP*.085,"steel")
    b.finish(tag+"_balcony_fascia")
    sr.kit.truss_beam(bottom[0]-UP*.11,bottom[1]-UP*.11,.19,seed=31,bays=n,name=tag+"_support_lattice")
    return face


def service_walks():
    left_coping=traced("left_wall.coping", ((18,369,17),(229,347,26)))
    right_coping=traced("right_wall.coping",((1015,337,23),(1141,341,20)))
    for side, edge, fallback_lower,count in (
        ("left",left_coping,[(18,382,17),(229,357,26)],10),
        ("right",right_coping,[(1015,351,23),(1141,356,20)],7)):
        lower=offset(edge,-UP*.205)
        deck(side+"_open",edge,lower,side,count)
        if side=="left":
            extend=edge[0].lerp(edge[1],-1.14)
            deck("left_approach",[extend,edge[0]], [extend-UP*.205,edge[0]-UP*.205],side,8)
            sr.kit.railing([extend,edge[0]],height=.74,radius=.018,spacing=1.12,name="left_approach_rail")
        rail = sr.kit.railing(offset(edge,FRONT*.06),height=.74,radius=.018,spacing=1.12,name=side+"_walk_rail")
        if side=="left":
            for slot in rail.material_slots:
                slot.material=M["steel_left"]

    roof=traced("right_cage.roof",((945,257,29.2),(1019,254,23)))
    sill=traced("right_cage.sill",((944,316,29.2),(1014,332,23)))
    a=Facade(roof,sill)
    b=Batch()
    for i in range(9):
        u=i/8
        # Tubular roof curves away from the aisle and returns down the rear screen.
        head,foot=a.p(u,0),a.p(u,.94)
        b.tube(foot,head-UP*.10,.026,"chalk")
        path=[head-UP*.1,head-FRONT*.06,head-FRONT*.16+UP*.045,head-FRONT*.56+UP*.045,head-FRONT*.68,head-FRONT*.72-UP*.10,foot-FRONT*.72]
        for p,q in zip(path,path[1:]):
            b.tube(p,q,.026,"chalk")
    for v in (.04,.15,.42,.59,.93):
        a.rod(b,0,v,1,v,.018,"chalk")
    for i in range(5):
        u=.09+i*.19
        a.tile(b,u,u+.08,.52,.75,"chalk",.026,.014)
        a.tile(b,u+.012,u+.056,.57,.6,"ochre",.034,.012)
    b.finish("right_cage_ribs")
    deck("right_cage",sill,offset(sill,-UP*.16),"right",8)
    # Open right balcony behind the crowd. Film shows the edge of its roof as
    # two straight pale lines over dark window panels; the deck itself is open.
    a=Facade([point(1015,259,32),point(1142,258,28.6)],
             [point(1015,334,32),point(1142,341,28.6)])
    b=Batch()
    a.tile(b,0,1,.04,.92,"glass_light",-.74,.12)
    a.tile(b,0,1,.23,.43,"steel_left",-.72,.045)
    a.tile(b,0,1,.92,1.01,"coping",.04,.51)
    a.tile(b,-.014,1.012,0,.045,"chalk",.03,.64)
    a.tile(b,-.012,1.012,.14,.185,"chalk",.03,.58)
    a.tile(b,0,1,.052,.135,"steel",-.07,.45)
    for u in (.01,.39,.72,.98):
        a.tile(b,u,u+.014,.01,.97,"chalk",.02,.25)
    a.rod(b,0,.61,1,.61,.021,"steel",.06)
    b.finish("right_balcony_canopy_and_glazing")
    sr.light.area("walkway_sky_bounce",(-4.7,25.6,7.7),(-11.7,26.2,1.4),5.4,1050,(1,.94,.75))

    # Left passage back wall and posts, also the deeper shaded steelwork behind the crowd.
    for side in ("left","right"):
        b=Batch()
        if side=="left":
            a=Facade([point(-8,209,17),point(89,214,23)],[point(-8,355,17),point(89,342,23)])
        else:
            a=Facade([point(1138,213,21),point(1285,194,16)],[point(1138,340,21),point(1285,355,16)])
        frame="steel_left" if side=="left" else "steel"
        for u in (0,.10,.49,.57,.96,1):
            a.tile(b,u,u+.025,0,1,frame,.02,.36)
        a.tile(b,0,1,0,.07,frame,thickness=.52)
        a.tile(b,0,1,.91,1,frame,thickness=.65)
        for y in (.20,.31,.62,.82):
            a.rod(b,.015,y,.975,y,.018,frame,-.36)
        a.tile(b,.06,.93,.10,.91,"shadow",-.81,.10)
        for j in range(14):
            a.rod(b,.11,.20+j*.044,.46,.20+j*.044,.022,frame,-.73)
        if side=="right":
            for j in range(12):
                u=.58+j*.037
                v=.87-j*.055
                a.tile(b,u,u+.17,v,v+.025,"chalk",.035,.52)
            a.rod(b,.58,.70,1.05,.02,.029,"chalk",.04)
            a.rod(b,.58,.83,1.05,.15,.025,"chalk",.04)
        b.finish(side+"_gallery_supports")
    # Secondary walkway extends back to the jambs behind the two visible terminal ends.
    for side,x0,x1,z in (("left",88,331,332),("right",920,945,319)):
        a=point(x0,z,27.0 if side=="left" else 31)
        c=point(x1,z-9,33.5 if side=="left" else 29)
        deck(side+"_rear",[a,c],[a-UP*.18,c-UP*.18],side,9)
        sr.kit.railing([a,c],height=.68,radius=.015,spacing=.96,name=side+"_rear_rail")


def cargo_opening():
    box=sr.geo.box
    header=traced("cargo.header",((414,260,35.7),(848,260,35.7)))
    b=Batch()
    b.plate(header[0],header[1],header[1]+UP*.24,header[0]+UP*.24,FRONT*.62,"shadow")
    b.finish("bay_recessed_lintel")
    box("bay_back",(15.4,.22,4.6),loc=(0,10.35,2.5),mat=M["back"])
    box("bay_ceiling",(15.9,4.85,.11),loc=(0,12.68,4.88),mat=M["shadow"])
    box("bay_shelf_slab",(15,4.3,.20),loc=(0,12.9,2.15),mat=M["shadow"])
    for sign in (-1,1):
        box("bay_reveal",(0.33,4.6,4.9),loc=(sign*7.40,12.75,2.40),mat=M["back"])
        for z in (2.6,3.68):
            sr.geo.tube("service_line",(sign*7.15,10.7,z),(sign*7.15,14.8,z),.045,mat=M["steel"])
        # Recessed side machinery and the guides standing ahead of it.
        for loc, size in [((sign*5.12,12.4,3.32),(.60,.64,1.98)),((sign*4.52,12.1,2.47),(.95,.92,.42))]:
            sr.kit.hull_block(size,seed=14,loc=loc,name="winch_station",dirty=True,markings=False)
        sr.kit.truss_beam((sign*5.75,13.9,2.20),(sign*5.43,13.5,4.62),.10,seed=7,bays=4,name="hoist_guide")
        sr.geo.tube("tension_cable",(sign*5.64,14.05,4.73),(sign*4.76,14.04,2.31),.021,mat=M["rubber"])
        for j in range(3):
            x=sign*(3.42+.31*(j%2)); z=2.53+.41*(j//2)
            ob=sr.kit.cargo_cube((.53,.47,.44),seed=12+j,name="stacked_service_case",loc=(x,13.62,z))
            for ms in ob.material_slots:
                if ms.material.name.startswith("kit_hull"):
                    ms.material=M["steel"]
        # Two levels of small, dim practical bulbs, with light cast over flanking equipment.
        for z in (3.1,4.22):
            box("aisle_light_recess",(.14,.05,.10),loc=(sign*2.67,13.53,z),mat=M["rubber"])
            box("aisle_light",(.075,.018,.027),loc=(sign*2.67,13.57,z),mat=M["light"])
        sr.light.point("bay_worklight",(sign*3.3,13.98,3.93),70,(1,.54,.29),radius=.25)
        for j,t in enumerate(("2","3","5","7")):
            zz=(3.48,3.00,2.46,.91)[j]
            sr.geo.label(t,.32,loc=(sign*7.75,15.255,zz),rot=(90,0,180),mat=M["ink"])
        box("number_stile",(1.00,.20,4.42),loc=(sign*7.75,15.12,2.29),mat=M["cement"] )
        for k in range(10):
            box("level_tick",(.26 if k%2==0 else .12,.022,.028),
                loc=(sign*8.02,15.25,.46+k*.40),mat=M["joint"])
        # Adjacent equipment door with ventilation header, latch, and faded car number.
        box("maintenance_panel",(5.02,.17,3.17),loc=(sign*13.22,15.12,2.1),mat=M["steel_left"])
        for j in range(4):
            box("service_louvre",(.91,.03,.21),loc=(sign*(11.37+j*1.16),15.23,3.42),mat=M["shadow"])
        sr.geo.label("SEV" if sign>0 else "UEG",.74,loc=(sign*13.2,15.24,2.24),rot=(90,0,180),mat=M["ink"])
    # Container stack: central mass fills most of the dark gap, with two skewed flanking aisles.
    for i in range(3):
        x=(i-1)*1.56
        box("freight_container",(1.53,1.25,2.25),loc=(x,12.25,3.31),mat=M["case" if i==1 else "oxblood"],bevel=.035)
        for off in (-.62,.62):
            sr.geo.tube("container_lock_bar",(x+off,12.908,2.30),(x+off,12.908,4.29),.024,mat=M["joint"])
            for h in (2.52,3.72):
                box("lock_clamp",(.15,.06,.055),loc=(x+off,12.91,h),mat=M["brass"])
        for j in range(6):
            box("container_rib",(.035,.048,1.84),loc=(x-.49+j*.20,12.883,3.32),mat=M["case"])
    sr.light.area("freight_ceiling_bounce",(0.5,14.86,4.56),(0,12.65,3.45),2.4,155,(1,.67,.48))
    # Small helmeted cargo crew visible only in the flanking pools of light.
    for idx,(x,y) in enumerate(((-5.1,14.2),(4.91,13.84),(5.34,13.62))):
        z=2.24
        h=.81 if idx==1 else .73
        b=Batch()
        hip=Vector((x,y,z+.40*h))
        for s in (-1,1):
            b.tube(hip+Vector((s*.034,0,0)),Vector((x+s*.08,y+.02*s,z)),.028,"shadow")
        b.tube(hip,hip+UP*.30*h,.081,"suit")
        b.tube(hip+UP*.30*h,hip+UP*.44*h,.062,"ochre")
        b.tube(hip+UP*.29*h,hip+Vector((.10,.03,-.01)),.024,"suit")
        b.finish("cargo_handler_"+str(idx))


sr.scene.reset()
M=palette()
retaining_walls()
enclosed_bridges()
service_walks()
cargo_opening()
objects=list(bpy.context.scene.objects)
sr.asset.save(sr.geo.collection(ASSET,objects),ASSET)
