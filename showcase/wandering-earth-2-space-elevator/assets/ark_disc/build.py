import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr

import math
import random
import json
from pathlib import Path

import bpy
from mathutils import Vector


RIM_RADIUS = 1000.0
TRACE = json.loads(Path(__file__).with_name("LINES.json").read_text())["construction"]
SPINES = TRACE["spoke_azimuths_deg"]
CABLE_ROOT_RADIUS = 220
CABLE_TOP = 160
SEED = 8007
RNG = random.Random(SEED)
PALETTE = []


def paint(name, rgb, metal, rough, variation=0, scale=0.12, lamp=0):
    mat = bpy.data.materials.new("Ark | " + name)
    mat.diffuse_color = (*rgb, 1)
    mat.use_nodes = True
    tree = mat.node_tree
    surface = tree.nodes.get("Principled BSDF")
    surface.inputs['Base Color'].default_value = (*rgb, 1)
    surface.inputs['Metallic'].default_value = metal
    surface.inputs['Roughness'].default_value = rough
    if lamp:
        surface.inputs['Emission Color'].default_value = (*rgb, 1)
        surface.inputs['Emission Strength'].default_value = lamp
    if variation:
        coord = tree.nodes.new('ShaderNodeTexCoord')
        noise = tree.nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = scale
        noise.inputs['Detail'].default_value = 4
        tree.links.new(coord.outputs['Object'], noise.inputs[0])
        ramp = tree.nodes.new('ShaderNodeValToRGB')
        for el, level, factor in zip(ramp.color_ramp.elements, (0.25, 0.75),
                                     (1-variation, 1+variation)):
            el.position = level
            el.color = (*[min(1, c*factor) for c in rgb], 1)
        tree.links.new(noise.outputs['Fac'], ramp.inputs[0])
        tree.links.new(ramp.outputs[0], surface.inputs['Base Color'])
        if name.startswith("Foil"):
            bump = tree.nodes.new('ShaderNodeBump')
            bump.inputs['Strength'].default_value = .24
            bump.inputs['Distance'].default_value = .75
            tree.links.new(noise.outputs['Fac'], bump.inputs['Height'])
            tree.links.new(bump.outputs[0], surface.inputs['Normal'])
    PALETTE.append(mat)
    return len(PALETTE)-1


def make_palette():
    global WHITE, CHALK, ALLOY, GRAY, DARK, INK, GOLD, GOLD2, SOLAR, GLASS, LAMP
    WHITE = paint("Ceramic armour", (.73,.75,.66), .22,.28,.31)
    CHALK = paint("Faded deck panels", (.36,.38,.34), .34,.40,.48)
    ALLOY = paint("Bright anodized girders", (.51,.55,.49), .60,.21,.26)
    GRAY = paint("Structural steel", (.14,.17,.16), .42,.54,.42)
    DARK = paint("Gunmetal machinery", (.051,.061,.059), .37,.45,.42)
    INK = paint("Cable and expansion joints", (.012,.016,.016), .27,.52)
    GOLD = paint("Foil honey", (.42,.204,.061), .61,.22,.23,.045)
    GOLD2 = paint("Foil ochre", (.30,.143,.036), .54,.32,.28,.060)
    SOLAR = paint("Oxidised photovoltaic cells", (.29,.171,.068), .29,.50,.13)
    GLASS = paint("Observation glass", (.021,.044,.054), .61,.24)
    LAMP = paint("Occupied cabins", (.57,.77,.79), .08,.32,lamp=.65)


def polar(r, a, z=0, t=0):
    # Surveyed outer service extension swells out around the unfinished work face.
    # All chord ends, pier shoes and wing attachments follow the same rail datum.
    if r > 752:
        angle = (a - TRACE["rim_bulge_azimuth_deg"] + 180) % 360 - 180
        sector = min(1, abs(angle) / TRACE["rim_bulge_halfwidth_deg"])
        weight = math.cos(sector ** 2 * math.pi / 2) ** 2
        r += TRACE["rim_bulge_m"] * weight * min(1, (r-752)/74)
    a = math.radians(a)
    return Vector((r*math.cos(a)-t*math.sin(a), r*math.sin(a)+t*math.cos(a), z))


class Batch:
    """Accumulate the thousands of disconnected solids of one construction layer."""
    def __init__(self, name):
        self.name = name
        self.vertices, self.faces, self.mats = [], [], []

    def add(self, vertices, faces, mat):
        start = len(self.vertices)
        self.vertices.extend(tuple(v) for v in vertices)
        self.faces.extend(tuple(start+i for i in face) for face in faces)
        self.mats.extend([mat] * len(faces))

    def finish(self, coll):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.vertices, [], self.faces)
        for m in PALETTE:
            mesh.materials.append(m)
        mesh.polygons.foreach_set("material_index", self.mats)
        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        coll.objects.link(obj)
        return obj

    def loft(self, rings, mat):
        n = len(rings[0])
        verts = [p for ring in rings for p in ring]
        faces = [tuple(reversed(range(n))),tuple(range(len(verts)-n,len(verts)))]
        for k in range(len(rings)-1):
            for i in range(n):
                j = (i+1)%n
                faces.append((k*n+i,k*n+j,(k+1)*n+j,(k+1)*n+i))
        self.add(verts, faces, mat)

    def box(self, r, t, a, z, length, width, height, mat, bevel=0):
        c = min(bevel, length*.26,width*.26)
        def ring(x,y,z1):
            pts = [(-x,-y),(x,-y),(x,y),(-x,y)] if not c else [
                (-x+c,-y),(x-c,-y),(x,-y+c),(x,y-c),
                (x-c,y),(-x+c,y),(-x,y-c),(-x,-y+c)]
            return [polar(r+u,a,z1,t+v) for u,v in pts]
        l,w = length/2,width/2
        levels = [ring(l,w,z-height/2)]
        if c:
            b = min(height*.23,c*.55)
            levels.extend([ring(l,w,z+height/2-b),ring(l-b,w-b,z+height/2)])
        else:
            levels.append(ring(l,w,z+height/2))
        self.loft(levels, mat)

    def beam(self, p, q, radius, mat, sides=5):
        d = (q-p).normalized()
        u = d.cross(Vector((0,0,1)))
        if u.length < .01:
            u = d.cross(Vector((0,1,0)))
        u.normalize()
        v = d.cross(u)
        outline = [radius*(u*math.cos(2*math.pi*i/sides)+v*math.sin(2*math.pi*i/sides))
                   for i in range(sides)]
        self.loft([[end+offset for offset in outline] for end in (p,q)], mat)

    def wedge(self, inner, outer, a, b, z, height, mat, segments=2, chamfer=0):
        """Arc sector with optional sloping roof edges. Build strips to avoid concave ngons."""
        def cross(angle):
            if chamfer:
                pts=[(inner,z),(outer,z),(outer,z+height-chamfer),(outer-chamfer,z+height),
                     (inner+chamfer,z+height),(inner,z+height-chamfer)]
            else:
                pts=[(inner,z),(outer,z),(outer,z+height),(inner,z+height)]
            return [polar(r,angle,h) for r,h in reversed(pts)]
        self.loft([cross(a+(b-a)*i/segments) for i in range(segments+1)], mat)

    def arc(self, r, a, b, z, radius, mat, n=1):
        for k in range(n):
            self.beam(polar(r,a+(b-a)*k/n,z),polar(r,a+(b-a)*(k+1)/n,z),radius,mat)

    def axial(self, r1, r2, a, t, z, radius, mat, sides=8):
        self.beam(polar(r1,a,z,t),polar(r2,a,z,t),radius,mat,sides)


def lattice(batch, inner, outer, floor, height, bays, gap=lambda a:False):
    step = 360/bays
    for i in range(bays):
        a,b=i*step,(i+1)*step
        if gap((a+b)/2):
            continue
        for r in (inner, outer):
            for z in (floor,floor+height):
                batch.arc(r,a,b,z,2.6 if z>floor else 1.9,ALLOY if z>floor else GRAY)
            batch.beam(polar(r,a,floor),polar(r,b,floor+height),1.55,CHALK)
        batch.beam(polar(inner,a,floor+height),polar(outer,b,floor+height),1.8,CHALK)
        batch.beam(polar(inner,a,floor+height),polar(outer,a,floor+height),2.1,ALLOY)
        batch.beam(polar(outer,a,floor),polar(outer,a,floor+height),1.5,ALLOY)


def build_well(coll):
    m=Batch("01 | Axial well and recessed elevator bearings")
    for i in range(48):
        a=i*7.5
        m.wedge(22,182,a,a+7.50,-101,9,INK,2)
        m.wedge(44,137,a+.5,a+7.05,-92,3,DARK if i%6==1 else INK)
        if i%3==0:
            m.wedge(57,157,a+.55,a+1.1,-89,4,GRAY)
        m.wedge(176,205,a+.06,a+7.4,-100,136,DARK,2,4)
        for r,z,w,mat in [(176,17,4,ALLOY),(197,35,9,CHALK),(152,-53,8,GRAY)]:
            m.wedge(r,r+w,a,a+7.5,z,6,mat)
        m.box(185,0,a,38,15,9,8,GRAY)
    for a in (13,82,158,222,284):
        m.box(107,0,a,-49,146,16,16,GRAY,3)
        m.box(117,0,a,-39,98,9,6,CHALK,2)
        m.box(157,0,a,-33,24,21,13,ALLOY,3)
        for rr in (71,94,128):
            m.box(rr,0,a,-35,4,18,5,ALLOY)
        m.beam(polar(39,a,-51),polar(169,a+11,-60),2.5,GRAY)
        m.axial(64,164,a,10,-39,2.2,ALLOY)
    for r,z0,z1,mat in [(42,-104,-46,DARK),(34,-46,-34,GRAY),(22,-34,-27,DARK),
                         (13,-27,-21,ALLOY),(6,-21,-19,INK)]:
        m.beam(Vector((0,0,z0)),Vector((0,0,z1)),r,mat,40)
    m.finish(coll)


def build_inner_girders(coll):
    m=Batch("02 | Inner annular truss and pressure drums")
    lattice(m,218,254,12,34,54)
    lattice(m,288,353,-18,31,66)
    for i in range(72):
        a=i*5
        m.wedge(213,222,a,a+4.90,47,8,WHITE)
        m.wedge(347,360,a,a+4.90,12,11,WHITE)
        if i%18 not in (2,3,4,11):
            m.wedge(342,367,a+.10,a+4.92,23,5.5,CHALK,2,2)
        if i%16 in (3,4,5,6,11,12,13):
            m.wedge(215,238,a+.12,a+4.95,53,7.5,WHITE,2,2)
        if i%8 not in (0,1):
            m.wedge(266,284,a+.15,a+4.8,-9,19,GRAY,2,3)
            m.box(275,0,a+2.5,13,14,16,8,CHALK,2)
        if i%3==0:
            m.beam(polar(252,a,19),polar(289,a+3,0),3.3,ALLOY)
            m.box(324,0,a,16,25,10,5,DARK,2)
    # Pressure accumulators sit proud of alternating bays; their cylindrical shoulders
    # break the silhouette of the upper race in the close pass.
    for a in (-31,-12,51,89,134,178,232,270,304):
        p,q=polar(336,a,98),polar(336,a+16,98)
        m.beam(p,q,18,CHALK,18)
        for h in (.06,.14,.84,.93):
            m.beam(p.lerp(q,h),p.lerp(q,h+.028),19.6,ALLOY,18)
        for h in (.19,.73):
            pt=p.lerp(q,h)
            m.beam(pt-Vector((0,0,69)),pt,5.3,DARK,8)
        m.beam(q,polar(335,a+18.6,89),11,GRAY,10)
    m.finish(coll)


def build_membranes(coll):
    m=Batch("03 | Recessed foil fields and restraint cables")
    for inner,outer,z,count,rows in TRACE["foil_bands_m"]:
        step=360/count
        for i in range(count):
            a=i*step
            if inner>600 and (i in (4,5,6,12,18,19,20,35,36,39,52,53)):
                continue
            for j in range(rows):
                r0=inner+(outer-inner)*j/rows
                r1=inner+(outer-inner)*(j+1)/rows
                if inner>600:
                    if (24<a<83 or 81<a<153 or 198<a<239) and (j==1 or i%3==1):
                        continue
                    if j==1:
                        r1-=21+(i%3)*6
                        if i%7==1:
                            continue
                # One lifted seam and a sparse run of creases per trapezoid.
                # Varying surface normals return broken warm glints at grazing angles.
                tint = GOLD if RNG.random()>.29 else GOLD2
                rise = RNG.uniform(-1.8,3.8)
                crown = RNG.uniform(1.1,4.4)
                strips = []
                for u,h in ((0,0),(.24,.28*crown),(.44,crown),(.60,.22*crown),(1,rise)):
                    theta = a+.21+(step-.42)*u
                    strips.append([polar(r0+1,theta,z+h),polar(r1-.6,theta,z+h+rise)])
                for left,right in zip(strips,strips[1:]):
                    m.add([left[0],left[1],right[1],right[0]],[(0,1,2,3)],tint)
                if i%3!=1:
                    m.beam(strips[1][0],strips[2][1],.52,GOLD2,4)
            m.axial(inner,outer,a,0,z+5,2.9,DARK)
            m.arc(inner+2,a,a+step,z+6,1.5,GRAY,2)
            if inner>600 or i%3==0:
                m.beam(polar(inner,a+.3,z+5),polar(outer,a+step*.55,z+16),1.6,ALLOY)
                m.beam(polar(outer,a+step*.55,z+16),polar(inner,a+step-.3,z+5),1.6,ALLOY)
            else:
                for fraction in (.24,.77):
                    m.beam(polar(inner,a+step*fraction,z+6),
                           polar(outer,a+step*(fraction+.1),z+6),.7,DARK)
    m.finish(coll)


def build_habitat(coll):
    m=Batch("04 | Segmented habitation belt with roof hatches and ports")
    lattice(m,494,579,-41,32,72)
    for i in range(72):
        a=i*5
        if i in (12,13,30,44,45,62):
            continue
        m.wedge(498,588,a+.13,a+4.89,-19,48,CHALK,2,6)
        m.wedge(500,587,a+.25,a+4.73,28,8,WHITE,2,2)
        m.wedge(505,523,a+.45,a+4.55,36,2.8,WHITE)
        m.wedge(527,574,a+.6,a+4.45,36,2.5,DARK)
        mat = DARK if i%11 in (0,3,4,6,9) else (WHITE if i%4 else CHALK)
        m.wedge(529,572,a+.85,a+4.19,38,4.5,mat,2,1.2)
        m.box(554,0,a+1.28,43,8,3,2.8,GRAY)
        # Latches, the two raised perimeter strips and the recessed lip read
        # as separate surfaces even at a shallow viewing angle.
        for r in (530.5,570.4):
            m.arc(r,a+.92,a+4.12,42.9,1.2,ALLOY)
        for r in (507,518,578):
            m.box(r,0,a+3.71,38.2,4,3.5,1.6,GRAY)
        m.wedge(505,515,a+.58,a+1.0,39,1.2,CHALK,1)
        if mat==DARK:
            for j in range(5):
                m.box(534+j*7.3,0,a+2.5,43,2,23,2,GRAY)
        for j in range(5):
            p=a+.55+j*.85
            m.wedge(587,589,p,p+.63,2,9,LAMP if (i*7+j)%29==0 else GLASS,1)
        if i%4==0:
            for r in (492,594):
                m.beam(polar(r,a,-14),polar(r,a,26),2.6,ALLOY)
    m.finish(coll)


def build_utility_lane(coll):
    m=Batch("05 | Plumbing and equipment lane")
    for r,z in [(597,-4),(607,7),(659,-24),(684,-19)]:
        for i in range(90):
            m.arc(r,i*4,(i+1)*4,z,2.6,ALLOY if r<650 else GRAY)
    for i in range(90):
        a=i*4+1
        m.box(614,0,a,-3,27,15,13,DARK,3)
        if i%9!=2:
            for t in (-6,6):
                m.axial(603,632,a,t,9,3.3,WHITE,8)
                m.beam(polar(632,a,9,t),polar(636,a,2,t),3.4,CHALK,8)
                m.axial(611,615,a,t,9,4.7,GRAY,8)
                m.axial(626,630,a,t,9,4.7,ALLOY,8)
        if i%5==1:
            m.box(652,0,a,0,69,51,29,CHALK,10)
            m.box(650,0,a,16,61,46,5,WHITE,7)
            m.box(650,0,a,19,53,38,4,GRAY,7)
            m.box(648,0,a,22,28,22,4,DARK,3)
            for j in range(5):
                m.box(637+j*5.5,0,a,25,1.8,18,1.6,ALLOY)
        if i%3==0:
            m.axial(675,712,a,0,-14,6.5,ALLOY)
            for r in (679,688,698,706):
                m.axial(r,r+2,a,0,-14,7.6,DARK)
    m.finish(coll)


def build_rim(coll):
    m=Batch("06 | Incomplete outer rail and radial ties")
    def gap(a):
        lo,hi = TRACE["rim_break_deg"]
        return 5<a<28 or 150<a<179 or 202<a<212 or 232<a<260 or lo<a<hi
    lattice(m,770,788,-38,30,120)
    lattice(m,802,813,-46,24,120)
    lattice(m,971,998,-52,32,128,gap)
    for i in range(96):
        a=i*3.75
        if not gap(a+1.8):
            if 47<a<146:
                m.wedge(960,1000,a+.03,a+3.74,-22,12,WHITE,2,2)
                m.wedge(959,966,a,a+3.75,-20,6,GRAY,2)
                m.wedge(980,985,a+.04,a+3.68,-10,2,CHALK,2)
            elif 177<a<241 or 270<a<316 or 329<a<360:
                m.wedge(973,999,a+.09,a+3.66,-20,5,CHALK if i%6 else WHITE)
            if i%3==0:
                m.box(988,0,a,-12,18,8,11,ALLOY)
        elif i%8 in (0,1,2):
            m.arc(989,a,a+3.75,-46,2.3,GRAY)
    for i in range(38):
        a=i*(360/38)+4
        for off in (-8,8):
            m.beam(polar(780,a,-13,off),polar(983,a,-34,off*1.7),3.6,ALLOY)
            m.beam(polar(786,a,-43,off),polar(979,a,-25,off*1.7),2.3,GRAY)
        m.axial(799,978,a,0,-48,1.4,GRAY)
        if not 311<a<362:
            m.beam(polar(807,a,-41),polar(988,a+8,-43),1.15,GRAY)
        if i%3==0 or 321<a<357:
            m.box(888,0,a,-24,141,18,13,CHALK,3)
            for j in range(4):
                m.box(841+j*32,0,a,-16,24,10,4,GRAY)
    # Narrow machinery piers in the unfinished quadrant seen broadside at 3040.
    for pier,a in enumerate((-33.4,-23.8,-13.7,-4.4)):
        for t in (-8,8):
            m.axial(789,1041,a,t,-5,4.2,ALLOY,8)
            m.box(918,t,a,-11,191,9,12,CHALK,2)
        for j in range(7):
            r=807+33*j
            m.box(r,0,a,0,5,28,8,GRAY,2)
            m.box(r+2,4,a,5,3,12,2,WHITE)
        # The double-width centre dock is flanked by narrow pipe skids.
        length = (56,42,71,48)[pier]
        m.box(1011,0,a,-3,length,18,15,CHALK,3)
        m.box(1015,-3,a,6,length*.67,8,3,ALLOY,2)
        for t in (-8,8):
            m.axial(828,1019,a,t,4,3.3,WHITE,8)
            for r in (859,882,931,980):
                m.axial(r,r+3,a,t,4,4.5,DARK,8)
    m.finish(coll)


def build_spines(coll):
    for i,a in enumerate(SPINES):
        m=Batch("07.%d | Forked transfer spine"%i)
        for t in (-32,32):
            for z in (17,44):
                m.axial(211,906,a,t,z,4.9,ALLOY,6)
            for j in range(14):
                r=215+j*49
                m.beam(polar(r,a,17,t),polar(r+46,a,44,t),2.5,WHITE)
                m.beam(polar(r,a,42,t),polar(r+44,a,42,-t),2.0,GRAY)
        m.axial(214,868,a,-9,25,11,GRAY,12)
        m.axial(226,887,a,15,29,6,CHALK,10)
        for r in (253,301,409,463,555,698,802,858,886):
            m.box(r,0,a,40,11,75,10,CHALK,2)
            m.axial(r-3,r+4,a,-9,26,13,DARK,12)
        for r,w,l,z in [(239,78,72,62),(324,77,115,47),(481,55,86,44),
                         (593,62,69,45),(753,67,105,47),(881,42,80,52)]:
            m.box(r,0,a,z,l,w,27,CHALK,8)
            m.box(r-4,0,a,z+16,l*.71,w*.75,7,WHITE,4)
            for t in (-w*.39,w*.39):
                m.box(r,t,a,z+12,l*.67,5,5,DARK,1)
            if r in (324,753):
                for j in range(8):
                    m.box(r-19+j*5,0,a,z+21,2.0,w*.55,3.2,GRAY)
        for t in (-28,28):
            m.box(231,t,a,82,64,15,34,WHITE,5)
            m.box(232,t,a,100,40,10,5,DARK,2)
        # Inclined elevator support rising back across the inner race. Its outer
        # buttresses sit a deck lower, exposing a long dark void beneath the crown.
        def deck(r):
            return 390-.46*(r-220)
        for t in (-39,39):
            m.beam(polar(215,a,deck(215),t),polar(747,a,deck(747),t),6.9,ALLOY,8)
            m.beam(polar(268,a,deck(268)-38,t),polar(753,a,deck(753)-38,t),4.8,CHALK,6)
            for j in range(10):
                r=241+j*47
                m.beam(polar(r,a,deck(r),t),polar(r+46,a,deck(r+46)-38,t),3.9,GRAY)
        for t in (-29,21):
            m.beam(polar(230,a,deck(230)+4,t),polar(713,a,deck(713)+4,t),8.3,CHALK,10)
            for r in range(234,701,24):
                m.beam(polar(r,a,deck(r)+5,t),polar(r+3.7,a,deck(r+3.7)+5,t),9.4,
                       DARK if (r//24)%3 else ALLOY,10)
        for r in (230,316,417,569,689):
            m.box(r,0,a,deck(r)-4,33,103,25,WHITE,7)
            m.box(r,0,a,deck(r)+12,20,72,7,GRAY,3)
        for sign in (-1,1):
            m.beam(polar(306,a,deck(306),sign*42),polar(508,a,167,sign*109),13,CHALK,10)
            m.beam(polar(462,a,deck(462)-29,sign*35),polar(508,a,167,sign*109),6,ALLOY)
            m.box(496,sign*106,a,174,88,29,28,CHALK,5)
            m.box(496,sign*106,a,190,66,21,4,GRAY,3)
        for r in (248,397,476):
            m.box(r,0,a,deck(r)-4,62,61,21,GRAY,6)
            for j in range(9):
                rr=r-23+j*5.2
                m.box(rr,-1,a,deck(r)+9,2.4,44,5,CHALK)
        for r in (270,519,671):
            m.beam(polar(r,a,51,34),polar(r+18,a,deck(r)-22,38),6.5,GRAY)
            m.beam(polar(r,a,51,-34),polar(r+18,a,deck(r)-22,-38),6.5,GRAY)
        # The broad white transfer head bridges both rails. Its side cheeks
        # spread toward the docking end and leave the central service bed open.
        for side in (-1,1):
            def cheek_profile(r,inner,outer,bottom,top):
                return [polar(r,a,z,side*t) for t,z in
                        ((inner,bottom),(outer,bottom),(outer,top-7),
                         (outer-6,top),(inner,top))]
            sections = [cheek_profile(r,inside,outside,h-30,h)
                        for r,inside,outside,h in
                        ((281,35,65,343),(362,43,85,319),(481,56,104,262),
                         (562,44,107,235),(609,41,82,213))]
            if side<0:
                sections=[profile[::-1] for profile in sections]
            m.loft(sections,WHITE)
            for r,t in ((355,69),(486,81),(538,82)):
                h=deck(r)+1
                m.box(r,side*t,a,h,47,24,9,CHALK,3)
                m.box(r-8,side*t,a,h+5,10,19,3,GRAY)
            m.box(510,side*60,a,deck(510)+22,78,51,26,CHALK,6)
            m.box(507,side*60,a,deck(510)+37,58,37,7,WHITE,3)
        m.box(561,0,a,deck(561)+9,48,134,32,WHITE,6)
        for r in (369,405,442):
            m.box(r,0,a,deck(r)+15,31,76,12,DARK,3)
            for rr in range(-13,14,3):
                m.box(r+rr,0,a,deck(r)+22,1.65,67,3,ALLOY)
        for side in (-1,1):
            for t in (21,29):
                m.beam(polar(227,a,deck(227)+14,side*t),
                       polar(690,a,deck(690)+14,side*t),3.5,ALLOY,10)
        for t in (-20,17):
            m.axial(735,1015,a,t,100,13,CHALK,10)
            for r in range(756,997,30):
                m.axial(r,r+5,a,t,100,14.5,ALLOY,10)
        nose = 1015 if a==36 else 991
        m.box(nose,0,a,103,44,66 if a==36 else 56,28,WHITE,6)
        m.finish(coll)


def build_cable_starters(coll):
    for i,a in enumerate(SPINES):
        for j,(t,rad) in enumerate(((-8,1.7),(0,2.7),(8,1.7))):
            m=Batch(f"cable_{i}_{j}")
            p=polar(CABLE_ROOT_RADIUS,a,88,t)
            m.beam(p,polar(CABLE_ROOT_RADIUS,a,CABLE_TOP,t),rad,INK,8)
            for z in (89,94):
                m.beam(polar(CABLE_ROOT_RADIUS,a,z,t),polar(CABLE_ROOT_RADIUS,a,z+2,t),rad+1.3,GRAY,8)
            m.finish(coll)


def build_crown_bridge(coll):
    m = Batch("08 | Pier crowns and perforated cross-well arc")
    # The bright head at the end of each inclined service spine is a skewed
    # pair of pressed panels above the lower rails, flanked by cable shoes.
    for a in SPINES:
        def face(points,z):
            return [polar(r,a,z,t) for r,t in points]
        outline = [(202,-6),(237,-57),(269,-61),(329,19),(349,63),
                   (339,82),(291,103),(215,41),(192,10)]
        m.loft([face(outline,455),face(outline,478)],GRAY)
        m.loft([face(outline,478),face(outline,490)],WHITE)
        port=[(207,0),(241,-52),(265,-55),(290,-19),(249,38),(218,25)]
        starboard=[(252,42),(294,-13),(324,23),(342,63),(335,76),(293,95)]
        for plate in (port,starboard):
            m.loft([face(plate,490),face(plate,496)],WHITE)
        for shift in (0,10):
            flash=[(266+shift,42-shift),(273+shift,34-shift),
                   (305+shift,69-shift),(298+shift,77-shift)]
            m.add(face(flash,496.6),[(0,1,2,3)],GOLD)
        for rr,tt in ((231,-22),(317,61)):
            for off in (-18,18):
                m.beam(polar(268,a,369,off),polar(rr,a,466,tt+off),6.2,CHALK,8)
        m.box(216,9,a,497,26,31,11,GRAY,3)
        for off in (-12,12):
            m.axial(201,234,a,9+off,505,3.4,ALLOY)
    # A separate, raised bridge cuts across the opening. Its perforations
    # remain open; the upper zig-zag and lower flanges catch grazing light.
    cx,cy,r,z = TRACE["crown_arc_xy_radius_height"]
    def node(angle,radial,level):
        return Vector((cx,cy,z))+polar(r+radial,angle,level)
    for start,end in TRACE["crown_arc_sectors"]:
        bays=max(1,round((end-start)/4.5))
        for i in range(bays):
            a=start+(end-start)*i/bays
            b=start+(end-start)*(i+1)/bays
            for dr in (-8,8):
                for zz in (-7,6):
                    m.beam(node(a,dr,zz),node(b,dr,zz),2.7,ALLOY,6)
                m.beam(node(a,dr,-7),node(b,dr,6),2.5,GRAY,6)
                m.beam(node(a,dr,-7),node(a,dr,6),2.1,CHALK,6)
            m.beam(node(a,-8,6),node(b,8,6),2.2,ALLOY,6)
            m.beam(node(a,-8,6),node(a,8,6),2.1,WHITE,6)
            if i%5==0:
                m.beam(node(a,-9,7),node(a,9,7),3,CHALK,6)
    for a,end in ((36,45),(149,145),(-88,266)):
        for t in (-8,8):
            m.beam(polar(239,a,485,21+t),node(end,t,-7),5.2,GRAY,8)
    m.finish(coll)


def build_appendages(coll):
    m=Batch("09 | Solar paddles, outboard docks and working satellites")
    for index,(a,end) in enumerate(TRACE["paddles_deg_m"]):
        m.axial(953,end,a,0,-27,4.5,GRAY,6)
        for t in (-28,28):
            m.box((997+end)/2,t,a,-25,end-997,46,8,GRAY)
            for k in range(10):
                r=1002+(end-1008)*(k+.5)/10
                m.box(r,t,a,-19,(end-1008)/10-1.2,43,3.8,SOLAR)
            m.axial(992,end,a,t-23,-19,1.35,ALLOY)
            m.axial(992,end,a,t+23,-19,1.35,ALLOY)
    for i,(a,length) in enumerate(((3,220),(46,123),(52,240),(58,207),(76,181),(81,225),
                                    (121,203),(128,239),(135,197),(186,257),(193,247),
                                    (198,184),(207,221),(231,164),(248,217),(266,155),
                                    (277,181),(286,253),(318,228),(330,192),(351,232))):
        if a in (318,330):
            continue  # The shared close-pass dock occupies these two mounting points.
        r0=956 if i%4==0 else 990
        z=-36+(i%3)*8
        for t in (-10,10):
            m.axial(r0,r0+length,a,t,z,3.1,ALLOY)
            m.axial(r0+length*.33,r0+length,a,t,z+6,6.2,CHALK,8)
            for j in range(6):
                r=r0+length*(.33+.11*j)
                m.axial(r,r+5,a,t,z+6,7,DARK)
        if i%5!=1:
            for t in (-20,20):
                m.box(r0+.52*length,t,a,z+1,.83*length,12,11,GRAY,2)
                for j in range(5):
                    r = r0+length*(.19+.16*j)
                    m.box(r,t,a,z+10,.15*length,14,13,CHALK,2)
                    m.box(r,t,a,z+17,.085*length,8,2.5,ALLOY)
        for j in range(3):
            r=r0+length*(.37+.23*j)
            m.box(r,0,a,z+4,16,34,16,GRAY,3)
            m.box(r+1,0,a,z+13,11,28,3,WHITE)
    for a,l in [(171,385),(7,120),(92,143),(259,117),(48,119)]:
        m.axial(956,1000+l,a,0,-17,2.8,ALLOY)
        m.axial(1000+l-32,1000+l,a,0,-17,7,CHALK)
        for j in range(3):
            r=1008+j*l*.25
            m.beam(polar(r,a,-18,-18),polar(r,a,-18,22),2.2,CHALK)
            if a==171:
                m.box(r,32 if j%2 else -35,a,-17,19,50,3,SOLAR)
    for a,r,t,z in [(24,1094,-10,-61),(173,1099,18,-64)]:
        m.box(r,t,a,z,28,19,15,CHALK,4)
        m.axial(r-24,r+21,a,t+7,z+4,2.8,GRAY)
    # Service cranes in incomplete rail sectors. Booms overhang the open black bays.
    for a,r,reach in ((-23,838,74),(54,931,61),(167,810,86),(248,951,48)):
        foot=polar(r,a,-19)
        head=polar(r+12,a,31)
        tip=polar(r+reach,a,46,19)
        m.box(r,0,a,-12,25,19,15,DARK,3)
        for t in (-5,5):
            m.beam(polar(r,a,-12,t),head,2.1,ALLOY)
            m.beam(polar(r+2,a,4,t),tip,1.75,CHALK)
        m.beam(head,tip,2.3,ALLOY)
        m.beam(tip,polar(r+reach,a,8,19),.75,INK)
        m.box(r+reach,19,a,6,13,10,6,CHALK,2)
    m.finish(coll)


def build_elevated_guide(coll):
    from assets.ark_disc.guide import build_guides

    pieces = build_guides()
    guide = sr.geo.collection("Ark elevated guide assembly", pieces)
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    triangles = 0
    for obj in pieces:
        mesh = obj.evaluated_get(depsgraph).data
        mesh.calc_loop_triangles()
        triangles += len(mesh.loop_triangles)
    bpy.context.scene.collection.children.unlink(guide)
    instance = bpy.data.objects.new("10 | Elevated guide ring and risers",None)
    instance.instance_type = 'COLLECTION'
    instance.instance_collection = guide
    coll.objects.link(instance)
    return triangles


def main():
    sr.scene.reset("ark_disc",1,1)
    make_palette()
    coll=bpy.data.collections.new("ark_disc")
    bpy.context.scene.collection.children.link(coll)
    for make in (build_well,build_inner_girders,build_membranes,build_habitat,build_utility_lane,
                 build_rim,build_spines,build_cable_starters,build_crown_bridge,build_appendages):
        make(coll)
    triangles=0
    for obj in coll.objects:
        mesh=obj.data
        mesh.calc_loop_triangles()
        triangles+=len(mesh.loop_triangles)
    triangles+=build_elevated_guide(coll)
    coll["triangles"]=triangles
    coll["outer_rail_radius_m"]=RIM_RADIUS
    coll["cable_top_m"]=CABLE_TOP
    sr.asset.save(coll,"ark_disc")
    print("[ark] triangles:",triangles)

if __name__=="__main__":
    main()
