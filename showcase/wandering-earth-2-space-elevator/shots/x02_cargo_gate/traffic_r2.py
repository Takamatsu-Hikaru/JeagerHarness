"""Service traffic for x02. Positive local Y points through the truck's grille.
Screen measurements are in full-resolution reference pixels, feet at the ground plane.
"""
import math
import random

import bpy
from mathutils import Matrix, Vector

import sr

FIRST, LAST, HERO = 54, 122, 94
FOCAL_PX = 1280 * 30.6 / 36
# Each observation is the centre of the low front bumper.
TRUCK_BUMPER = [(54, 293, 492), (78, 270, 500), (94, 247, 513), (110, 224, 525),
                (122, 202, 540)]
# Two tiers on each electric pallet carrier. Feet pixels follow the castor/road contact.
TROLLEYS = [
    ("near", (742, 478, 115, 95), (748, 483, 121, 101), (751, 487, 126, 105), 7),
    ("far", (548, 434, 82, 67), (542, 431, 83, 65), (538, 430, 83, 64), 6),
]
# start and end foot pixels, frame-94 apparent height, vest, depth for raised decks (metres).
WALKERS = [
    ((431,484), (416,476), 78, 1, 0),
    ((925,483), (938,483), 79, 0, 0),
    ((962,482), (974,481), 79, 1, 0),
    ((875,442), (882,430), 45, 0, 0),
    ((974,452), (990,446), 57, 0, 0),
    ((1031,461), (1041,454), 65, 1, 0),
    ((1153,500), (1178,495), 80, 0, 0),
    ((1190,521), (1220,518), 96, 0, 0),
    ((1179,376), (1190,377), 70, 1, 17.6),
    ((1068,340), (1083,340), 45, 0, 21.3),
    ((1117,340), (1128,339), 43, 0, 20.5),
    ((1027,341), (1047,341), 40, 0, 22.5),
]
# Farther away, the small left-platform group stays behind the rail.
LEFT_CREW = [
    ((62,363),(58,363),64,1,18.2), ((85,360),(98,355),59,1,20.1),
    ((111,334),(139,333),43,0,24), ((138,333),(159,333),44,0,24.4),
    ((190,335),(190,334),40,0,25.7),
]


def paint(name, rgb, rough=.68, wear=.55):
    return sr.mat.paint("x02_traffic_" + name, rgb, rough=rough, wear=wear)


def palette():
    return {
        "ivory": paint("ivory", (.37,.381,.318)),
        "pale": paint("pale", (.48,.491,.402)),
        "patch": paint("patch", (.216,.232,.195)),
        "mid": paint("mid", (.125,.144,.124)),
        "shadow": paint("rim", (.042,.047,.043)),
        "rubber": paint("rubber", (.016,.019,.016), .9),
        "windscreen": paint("windscreen", (.030,.052,.051), .24,.08),
        "black": paint("black", (.013,.017,.014)),
        "bare": paint("bare", (.262,.273,.231),.32),
        "lamp": paint("lens", (.46,.45,.35),.22),
        "orange": paint("safety_orange", (.50,.177,.045)),
        "tape": paint("vest_tape", (.58,.54,.393)),
        "suit": paint("suit", (.26,.267,.223),.83),
        "suit_light": paint("suit_light", (.47,.476,.394),.78),
        "suit_dark": paint("suit_dark", (.128,.142,.125),.85),
        "bottle": paint("cylinder_enamel", (.62,.625,.49),.42),
        "valve": paint("valve", (.193,.167,.09),.39),
    }


class Part:
    """Batch buffers for a rigid body, independently rotating wheel or mannequin joint."""
    def __init__(self, materials):
        self.m = materials
        self.v, self.faces, self.ids, self.smooth = [], [], [], []
        self.mi = {}
    def mesh(self, verts, faces, mat, smooth=False):
        base = len(self.v)
        self.v.extend(verts)
        self.faces.extend([tuple(base+i for i in face) for face in faces])
        index = self.mi.setdefault(mat, len(self.mi))
        self.ids.extend([index]*len(faces))
        self.smooth.extend([smooth]*len(faces))
    def plate(self, verts, mat):
        self.mesh(verts, [tuple(range(len(verts)))], mat)
    def box(self, center, size, mat):
        x,y,z=center
        a,b,c=[v/2 for v in size]
        self.mesh([(x+i*a,y+j*b,z+k*c) for k in (-1,1) for j in (-1,1) for i in (-1,1)],
                  [(0,2,3,1),(4,5,7,6),(0,1,5,4),(2,6,7,3),(1,3,7,5),(0,4,6,2)], mat)
    def lathe(self, origin, axis, rings, mat, n=12, aspect=1.):
        org=Vector(origin); axis=Vector(axis).normalized()
        side=axis.cross(Vector((0,1,0)))
        if side.length < .01: side=axis.cross(Vector((1,0,0)))
        side.normalize()
        up=axis.cross(side)
        vs=[org+axis*h+side*(r*math.cos(2*math.pi*j/n))+up*(r*aspect*math.sin(2*math.pi*j/n))
            for h,r in rings for j in range(n)]
        faces=[(i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j)
               for i in range(len(rings)-1) for j in range(n)]
        faces.extend([tuple(reversed(range(n))),tuple(range(len(vs)-n,len(vs)))])
        self.mesh(vs,faces,mat,True)
    def rod(self, a, b, r, mat, n=8):
        d=Vector(b)-Vector(a)
        self.lathe(a,d,[(0,r),(d.length,r)],mat,n)
    def finish(self, name, parent=None, loc=(0,0,0)):
        me=bpy.data.meshes.new(name)
        me.from_pydata(self.v,[],self.faces); me.update()
        for mat in self.mi: me.materials.append(self.m[mat])
        me.polygons.foreach_set("material_index", self.ids)
        me.polygons.foreach_set("use_smooth", self.smooth)
        ob=bpy.data.objects.new(name,me); bpy.context.scene.collection.objects.link(ob)
        ob.parent=parent; ob.location=loc
        return ob


class ShotProjection:
    def __init__(self, ctx):
        self.ctx=ctx
        self.frames={}
        scene=bpy.context.scene
        old=scene.frame_current
        for f in sorted({54,78,94,110,122}):
            scene.frame_set(f)
            ev=ctx["cam"].evaluated_get(bpy.context.evaluated_depsgraph_get())
            self.frames[f]=ev.matrix_world.normalized().copy()
        scene.frame_set(old)
    def ray(self, px, py, f):
        return self.frames[f].to_3x3()@Vector(((px-640)/FOCAL_PX,(282-py)/FOCAL_PX,-1))
    def at(self, xy, f, depth):
        return self.frames[f].translation+self.ray(*xy,f)*depth
    def apron(self, xy, f, above=0):
        org=self.frames[f].translation; d=self.ray(*xy,f)
        slope=self.ctx["APRON_SLOPE"]
        t=(self.ctx["apron_z"](org.y)+above-org.z)/(d.z+slope*d.y)
        return org+d*t
    def world_per_px(self, p, f):
        return -(self.frames[f].inverted()@p).z/FOCAL_PX


def empty(name):
    ob=bpy.data.objects.new(name,None); bpy.context.scene.collection.objects.link(ob)
    ob.empty_display_size=.15
    return ob


def chassis_section(p, rows, mat):
    # Three YZ cross-sections make a continuous shoulder from the nose along the hood.
    sections=[]
    for y,half,bottom,shoulder,top in rows:
        sections.append([(-half,y,bottom),(half,y,bottom),(half,y,shoulder),
                         (half-.055,y,top),(-half+.055,y,top),(-half,y,shoulder)])
    faces=[tuple(range(6)),tuple(reversed(range((len(rows)-1)*6,len(rows)*6)))]
    for k in range(len(rows)-1):
        for j in range(6):
            faces.append((6*k+j,6*(k+1)+j,6*(k+1)+(j+1)%6,6*k+(j+1)%6))
    p.mesh([v for ring in sections for v in ring],[tuple(reversed(f)) for f in faces],mat)


def service_truck(project, mats):
    root=empty("x02_armoured_service_truck")
    body=Part(mats)
    body.box((0,-1.79,.45),(1.41,3.77,.24),"shadow")
    # Steering wheels sit under the raised outer mudguards. Bottom of the bumper stays open.
    chassis_section(body,[(.00,.94,.78,1.06,1.11),(-.70,.99,.74,1.39,1.46),
                          (-1.85,.99,.67,1.36,1.43)],"ivory")
    chassis_section(body,[(-.68,.985,1.36,1.43,1.48),(-.96,.94,1.36,2.03,2.11),
                          (-1.19,.97,1.36,2.21,2.26),(-1.85,.97,1.36,2.23,2.28)],"ivory")
    # Split armoured glass with rubber surround and sloped A-pillars.
    for s in (-1,1):
        body.plate([(s*.012,-.674,1.48),(s*.942,-.674,1.48),(s*.898,-.918,2.045),
                    (s*.012,-.918,2.045)],"shadow")
        body.plate([(s*.026,-.671,1.505),(s*.921,-.671,1.505),(s*.882,-.904,2.024),
                    (s*.026,-.904,2.024)],"windscreen")
        body.rod((s*.12,-.65,1.47),(s*.66,-.701,1.53),.012,"black")
        # Hood vents and fender latches follow the bonnet's inclined top.
        for k in range(3):
            yy=-.17-k*.073; zz=1.116+(-yy)*.5
            body.plate([(s*.55,yy,zz),(s*.75,yy,zz),(s*.75,yy-.041,zz+.020),
                        (s*.55,yy-.041,zz+.020)],"mid")
        body.box((s*.735,.007,.932),(.275,.032,.236),"bare")
        for j in range(4):
            body.box((s*.735+(j-1.5)*.052,.025,.944),(.018,.012,.16),"mid")
        body.box((s*.855,.024,.814),(.089,.015,.039),"lamp")
        x=s*.995
        body.plate([(x,-.74,1.448),(x,-1.12,2.062),(x,-1.68,2.067),(x,-1.68,1.455)],"shadow")
        body.plate([(x*1.002,-.799,1.482),(x*1.002,-1.159,2.021),(x*1.002,-1.634,2.021),
                    (x*1.002,-1.634,1.482)],"windscreen")
        body.box((s, -1.39,1.27),(.035,.165,.049),"shadow")
        body.rod((x,-.81,1.415),(s*1.14,-.72,1.57),.016,"mid")
        body.box((s*1.145,-.72,1.69),(.09,.058,.228),"ivory")
        body.box((s*1.145,-.755,1.70),(.065,.018,.177),"windscreen")
        body.box((s*.975,-1.43,.698),(.13,1.04,.082),"shadow")
    # Grille inset, narrow bumper guard tube, registration plate, three bonnet louvres.
    body.box((0,.012,.922),(1.18,.044,.221),"black")
    for j in range(5): body.box((0,.042,.835+j*.042),(1.18,.018,.014),"mid")
    body.box((0,.055,.69),(1.93,.11,.101),"mid")
    body.rod((-.998,.13,.735),(.998,.13,.735),.027,"bare",12)
    for x in (-.795,.795):
        body.rod((x,.00,.77),(x,.135,.73),.021,"shadow")
    body.box((-.04,.119,.625),(.47,.027,.091),"pale")
    for j in range(3):
        yy=-.25-j*.051; zz=1.122-yy*.50
        body.plate([(-.23,yy,zz),(.23,yy,zz),(.23,yy-.03,zz+.015),(-.23,yy-.03,zz+.015)],"mid")
    # A stepped, desaturated camouflage pattern crosses the brow and bonnet.
    # Each small rectangle follows the actual slope of its armour panel.
    rng=random.Random(208)
    for front,back,zfront,gradient,count in ((-.96,-1.16,2.11,.15/.23,24),
                                               (-.06,-.63,1.14,.5,25)):
        for _ in range(count):
            x=rng.uniform(-.89,.75); y=rng.uniform(back+.038,front)
            w=rng.uniform(.05,.20); d=rng.uniform(.025,.055)
            z=zfront+(front-y)*gradient+.003
            body.plate([(x,y,z),(x+w,y,z),(x+w,y-d,z+d*gradient),
                        (x,y-d,z+d*gradient)],rng.choice(("pale","patch")))
    # Taller, square communications body, corner caps, side shutters and digital camo paint.
    chassis_section(body,[(-1.86,1.064,.77,2.443,2.472),(-4.29,1.064,.77,2.443,2.472)],"ivory")
    for s in (-1,1):
        xx=s*1.068
        body.box((xx,-3.075,.824),(.046,2.44,.098),"mid")
        for y in (-2.12,-3.08,-3.93):
            body.box((xx,y,1.86),(.012,.70,.53),"shadow")
            body.box((s*1.08,y,1.86),(.019,.62,.45),"windscreen")
            body.box((s*1.092,y,1.86),(.010,.034,.45),"mid")
        for y in (-2.73,-3.8):
            body.box((xx,y,1.56),(.018,.021,1.51),"mid")
            body.box((s*1.08,y-.07,1.39),(.021,.09,.028),"shadow")
        for _ in range(21):
            y=rng.uniform(-4.2,-1.98)
            z=rng.choice((1.0,1.1,1.24,1.43,2.23,2.33))
            body.box((xx,y,z),(.009,rng.uniform(.07,.41),rng.uniform(.06,.16)),
                     rng.choice(("pale","patch")))
    for _ in range(18):
        x=rng.uniform(-.92,.92); z=rng.uniform(2.288,2.412)
        body.box((x,-1.852,z),(rng.uniform(.06,.25),.009,rng.uniform(.039,.09)),
                 rng.choice(("pale","patch")))
    # The frame-94 roof and brow sit lower than the military truck's tall box sides suggest.
    for i,(x,y,z) in enumerate(body.v):
        body.v[i]=(x,y,.75+(z-.75)*.91 if z>.75 else z)
    body.finish("truck_armour_body",root)
    wheel=Part(mats)
    wheel.lathe((0,0,0),(1,0,0),[(-.115,.292),(-.096,.354),(-.062,.371),(.065,.371),
                                     (.105,.345),(.116,.29)],"rubber",24)
    for side in (-1,1):
        wheel.lathe((side*.119,0,0),(side,0,0),[(0,.205),(.02,.189),(.033,.117)],"mid",16)
        for j in range(6):
            th=math.pi*j/3
            wheel.rod((side*.143,.147*math.cos(th),.147*math.sin(th)),
                      (side*.16,.147*math.cos(th),.147*math.sin(th)),.021,"bare")
    wheels=[]
    for s in (-1,1):
        for idx,y in enumerate((-.66,-3.68)):
            w=wheel.finish(f"truck_wheel_{s}_{idx}",root,(s*.852,y,.372)); wheels.append(w)
    root.rotation_euler.z=math.radians(6.8)
    for f,px,py in TRUCK_BUMPER:
        pos=project.apron((px,py),f,.735)
        root.location=pos-Vector((0,.13,.735))
        root.keyframe_insert("location",frame=f)
    for w in wheels:
        for f,rot in ((54,0),(122,-8.3)):
            w.rotation_euler.x=rot; w.keyframe_insert("rotation_euler",frame=f)
    return root


def bottle(p,x,y,z,r,h):
    # Rounded steel shoulders taper into a narrow valve guard.
    p.lathe((x,y,z),(0,0,1),
            [(0,r*.86),(.035*h,r),(h*.76,r),(.845*h,r*.93),(.895*h,r*.65),
             (.92*h,r*.40)],"bottle",12)
    p.lathe((x,y,z+h*.92),(0,0,1),[(0,r*.35),(.043*h,r*.32)],"valve",8)
    p.rod((x-r*.35,y,z+h*.93),(x-r*.35,y,z+h),r*.11,"bare")
    p.rod((x+r*.35,y,z+h*.93),(x+r*.35,y,z+h),r*.11,"bare")
    p.rod((x-r*.35,y,z+h),(x+r*.35,y,z+h),r*.12,"bare")


def trolley(proj,m,kind,a,b,c,num):
    root=empty("carrier_"+kind)
    base=proj.apron(b[:2],HERO)
    unit=proj.world_per_px(base,HERO); width=b[2]*unit; height=b[3]*unit
    root.scale=(width,)*3
    h=height/width
    p=Part(m)
    p.box((0,-.08,.087),(.95,.52,.10),"shadow")
    pitch=.94/num
    for level in range(2):
        z=.14+level*(h-.13)/2
        p.box((0,-.11,z),(.985,.42,.036),"mid")
        for col in range(num):
            x=-.47+pitch*(col+.5); bh=(h-.155)/2
            bottle(p,x,.045,z+.018,pitch*.422,bh)
            bottle(p,x,-.14,z+.018,pitch*.422,bh*.99)
        for s in (-1,1):
            p.box((s*.474,-.03,z+.115),(.025,.02,.26),"bare")
    for s in (-1,1):
        p.box((s*.47,-.24,.47*h),(.025,.038,.88*h),"mid")
        p.lathe((s*.40,-.16,.088),(1,0,0),[(-.044,.085),(.044,.085)],"rubber",12)
        p.box((s*.235,-.56,h*.72),(.038,.038,h*1.35),"shadow")
        p.box((s*.263,-.56,h*.72),(.017,.034,h*1.35),"bare")
    p.box((0,-.55,h*1.39),(.63,.39,.043),"mid")
    p.box((0,-.47,.40*h),(.57,.49,.37*h),"mid")
    p.box((0,-.56,.72*h),(.235,.17,.30*h),"suit_dark")
    p.lathe((0,-.54,.96*h),(0,0,1),[(0,.04),(.035,.055),(.072,.044),(.082,.016)],"pale")
    p.finish("carrier_"+kind+"_bottles_cage_and_mast",root)
    for f,tar in ((FIRST,a),(HERO,b),(LAST,c)):
        root.location=proj.apron(tar[:2],f)
        unit_f=proj.world_per_px(root.location,f)
        root.scale=(tar[2]*unit_f,)*3
        root.keyframe_insert("location",frame=f); root.keyframe_insert("scale",frame=f)


def person(proj,m,index,spec):
    start,end,height,vest,deck_depth = spec
    fraction=(HERO-FIRST)/(LAST-FIRST)
    middle=tuple(a+(b-a)*fraction for a,b in zip(start,end))
    base=(proj.at(middle,HERO,deck_depth) if deck_depth else proj.apron(middle,HERO))
    scale=proj.world_per_px(base,HERO)*height/1.76
    root=empty("walking_crew_%02d"%index)
    root.scale=(scale,)*3
    root.rotation_euler.z=math.radians((9,-13,7,-76,21,-6,17,12,8,53,72,65)[index%12])
    for f,xy in ((FIRST,start),(LAST,end)):
        root.location=proj.at(xy,f,deck_depth) if deck_depth else proj.apron(xy,f)
        root.keyframe_insert("location",frame=f)
    cloth=("suit","suit_light","suit_light","suit","suit_dark")[index%5]
    gear="orange" if vest else cloth
    torso=Part(m)
    torso.lathe((0,0,0),(0,0,1),
                [(0,.145),(.13,.163),(.29,.198),(.40,.178),(.45,.105)],
                gear,12,.68)
    torso.lathe((0,0,0),(0,0,1),[(.01,.157),(.045,.163)],"shadow",12,.71)
    if vest:
        for z,rad in ((.125,.172),(.266,.198)):
            torso.lathe((0,0,0),(0,0,1),[(z,rad),(z+.029,rad+.004)],"tape",12,.72)
    torso.lathe((0,0,.44),(0,0,1),[(0,.058),(.087,.068)],"suit_dark")
    torso.lathe((0,.006,.496),(0,0,1),[(0,.063),(.035,.09),(.142,.095),(.18,.076)],"suit_dark",12,.90)
    torso.lathe((0,.006,.568),(0,0,1),[(0,.108),(.071,.11),(.113,.086),(.135,.045)],"ivory",12,.94)
    torso.lathe((0,.012,.563),(0,0,1),[(0,.121),(.024,.12)],"mid",12,.99)
    torso.box((0,.096,.55),(.158,.019,.066),"windscreen")
    trunk=torso.finish("crew_%02d_torso_helmet"%index,root,loc=(0,0,.96))
    gait=[]
    for s in (-1,1):
        upper=Part(m)
        upper.lathe((0,0,0),(0,0,-1),[(0,.084),(.16,.091),(.40,.067),(.445,.066)],cloth,10)
        hip=upper.finish(f"crew_{index}_thigh_{s}",root,(s*.088,0,.94))
        lower=Part(m)
        lower.lathe((0,0,0),(0,0,-1),[(0,.071),(.18,.077),(.39,.05)],cloth,10)
        lower.box((0,.045,-.401),(.125,.222,.097),"shadow")
        knee=lower.finish(f"crew_{index}_shin_boot_{s}",hip,(0,0,-.44))
        sleeve=Part(m)
        sleeve.lathe((0,0,0),(0,0,-1),[(0,.067),(.05,.076),(.27,.056)],cloth,10)
        shoulder=sleeve.finish(f"crew_{index}_upper_arm_{s}",trunk,(s*.184,0,.36))
        glove=Part(m)
        glove.lathe((0,0,0),(0,0,-1),[(0,.059),(.18,.047),(.235,.04)],cloth,10)
        glove.lathe((0,0,-.235),(0,0,-1),[(0,.043),(.068,.046),(.095,.033)],"mid",8)
        elbow=glove.finish(f"crew_{index}_hand_{s}",shoulder,(0,0,-.27))
        gait.append((s,hip,knee,shoulder,elbow))
    phase0=index*2.17
    # A complete gait every 26–35 frames. Knee bends on swing, planted leg extends.
    for f in range(50,129,3):
        phase=(f-FIRST)*2*math.pi/(28+index%7)+phase0
        trunk.location.z=.97+.014*math.cos(2*phase); trunk.keyframe_insert("location",frame=f)
        for s,hip,knee,shoulder,elbow in gait:
            step=s*math.sin(phase); swing=s*math.cos(phase)
            hip.rotation_euler.x=.39*step+.055
            knee.rotation_euler.x=-.09-.56*max(0,swing)
            shoulder.rotation_euler.x=-.30*step
            shoulder.rotation_euler.y=-s*.055
            elbow.rotation_euler.x=.22+.20*max(-step,0)
            for joint in (hip,knee,shoulder,elbow):
                joint.keyframe_insert("rotation_euler",frame=f)
    return root


def build_traffic(ctx):
    project=ShotProjection(ctx); mats=palette()
    service_truck(project,mats)
    for spec in TROLLEYS: trolley(project,mats,*spec)
    for idx,spec in enumerate(WALKERS+LEFT_CREW): person(project,mats,idx,spec)
    print("[x02] Service truck, two cylinder carriers, 12 walkers and five platform crew built.")
