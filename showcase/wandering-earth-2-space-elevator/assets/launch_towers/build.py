import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr

import json
import math
import random
from pathlib import Path
import bpy
from mathutils import Euler, Vector
from collections import defaultdict

HERE=Path(__file__).resolve().parent
SHOT=HERE.parents[1]/'shots/x06_liftoff'
DATA=json.loads((HERE/'construction.json').read_text())
LINES=DATA['lines']
KEYS={k['f']:k for k in json.loads((SHOT/'sfm/keys_0.json').read_text())}
LIMITS=(-85,1230)
RNG=random.Random(80461)
OUT=[]
STORE={}

def cross(f,xy,depth):
    k=KEYS[f]
    c=Vector(k['loc'])
    lens=k['lens']*1280/36
    r=Euler(tuple(math.radians(n) for n in k['rot'])).to_matrix()
    v=r@Vector(((xy[0]-640)/lens,(282-xy[1])/lens,-1))
    return c+v*((depth-c.y)/v.y)

def store(name):
    if name not in STORE: STORE[name]=([],[],[])
    return STORE[name]

def add(name,verts,faces,mat):
    v,fs,ms=store(name)
    k=len(v)
    v.extend(verts)
    fs.extend(tuple(k+i for i in f) for f in faces)
    ms.extend([mat]*len(faces))

def extrusion(name,front,thick,mat,side=None):
    # Front vertices are ordered around the visible plate; two closed sides ensure shadows and occlusion.
    front=[Vector(v) for v in front]
    n=len(front)
    verts=front+[v+Vector((0,thick,0)) for v in front]
    faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]
    faces.extend((k,(k+1)%n,(k+1)%n+n,k+n) for k in range(n))
    add(name,verts,faces,mat)
    if side:
        ms=store(name)[2]
        ms[-n:]=[side]*n

def tube(name,a,b,r,mat,sides=8):
    a,b=Vector(a),Vector(b)
    tangent=(b-a).normalized()
    ref=Vector((0,1,0)) if abs(tangent.y)<0.85 else Vector((1,0,0))
    u=tangent.cross(ref).normalized()*r
    v=tangent.cross(u).normalized()*r
    ring=[u*math.cos(i*math.tau/sides)+v*math.sin(i*math.tau/sides) for i in range(sides)]
    verts=[p+w for p in (a,b) for w in ring]
    faces=[tuple(range(sides-1,-1,-1)),tuple(range(sides,2*sides))]
    faces.extend((i,(i+1)%sides,(i+1)%sides+sides,i+sides) for i in range(sides))
    add(name,verts,faces,mat)

def beam(name,a,b,width,thick,mat):
    a,b=Vector(a),Vector(b)
    ortho=Vector((0,1,0)).cross(b-a).normalized()*width/2
    extrusion(name,[a+ortho,b+ortho,b-ortho,a-ortho],thick,mat)

def xp(name,t):
    (x,y),(x2,y2)=LINES[name]['pts'][:2]
    return x+(x2-x)*(t-y)/(y2-y)

def face(side,s,t,y):
    left,right=('L.out','L.in') if side=='L' else ('R.in','R.out')
    x=xp(left,t)*(1-s)+xp(right,t)*s
    return cross(746,(x,t),y)

def rect(name,side,s0,s1,t0,t1,y,thick,mat,edge=None):
    corners=[face(side,s,t,y) for s,t in ((s0,t0),(s1,t0),(s1,t1),(s0,t1))]
    extrusion(name,corners,thick,mat,edge)

def follow(name,n,y,width,depth,mat,lo,hi):
    a,b=[cross(746,(xp(n,t),t),y) for t in (lo,hi)]
    beam(name,a,b,width,depth,mat)

def traced_plate(n,thick,mat,y=None,edge='steel'):
    d=LINES[n]
    verts=[Vector(w) for w in d['xyz'][:-1]] if y is None else [cross(d['f'],p,y) for p in d['pts'][:-1]]
    extrusion(n,verts,thick,mat,edge)
    return verts

def tower_bays():
    for side,dep in [('L',31),('R',-6)]:
        dep+=3.7 if side=='L' else 6.1
        n=side+'.welded bays'
        rect(n,side,.015,.985,*LIMITS,dep+4.8,2.0,'back')
        for a,b in ((.007,.075),(.39,.427),(.692,.723),(.945,.99)):
            rect(n,side,a,b,*LIMITS,dep+1.3,3,'frame','back')
        t=-105
        j=0
        while t<1250:
            step=(66+RNG.randrange(-12,13))*(1+(t+100)*.00058)
            end=t+step
            for a,b in ((.06,.40),(.42,.71),(.72,.95)):
                # Stepped backplates and floor ceilings sit behind the external guides.
                if RNG.random()<.83:
                    rect(n,side,a+.014,b-.018,t+5,end-7,dep+4.1,.7,RNG.choice(['back','black','metal','back']))
                p=face(side,a,t+5,dep+2.5)
                q=face(side,b,end-5,dep+2.5)
                beam(n,p,q,.19, .28,'frame')
                for u,v in ((a,t+2),(b,end-3)):
                    h=face(side,u,v,dep+1.9)
                    extrusion(n,[h,h+Vector((.52,0,0)),h+Vector((0,0,.46))],.15,'steel')
            rect(n,side,.025,.98,t,t+4.8,dep+.72,3.3,'steel','back')
            rect(n,side,.025,.98,t+4.8,t+7.4,dep+.5,.8,'frame')
            if j%3!=1:
                pa=face(side,.09,t-2,dep-.2)
                pb=face(side,.92,t-2,dep-.2)
                up=Vector((0,0,.54))
                tube(n,pa+up,pb+up,.045,'pipe')
                for k in range(8):
                    p=pa.lerp(pb,k/7)
                    tube(n,p,p+up,.04,'steel')
            t=end
            j+=1

def slide_rails():
    lo,hi=LIMITS
    for side,dep in [('L',31),('R',-6)]:
        n=side+'.flanged slide guides'
        intervals=[(.01,.075,'frame'),(.75,.806,'pale'),(.905,.953,'rail')] if side=='L' else [(.001,.079,'khaki'),(.65,.718,'pale'),(.925,.979,'frame')]
        for a,b,mat in intervals:
            rect(n,side,a,b,lo,hi,dep-.12,1.7,mat,'frame')
            rect(n,side,a,a+.011,lo,hi,dep-.33,.28,'edge')
            rect(n,side,b-.013,b,lo,hi,dep-.30,.25,'steel')
            for t in range(-80,1200,84):
                rect(n,side,a-.004,b+.003,t,t+1.6,dep-.39,.27,'metal')
        special='L.rail' if side=='L' else 'R.guide'
        follow(n,special,dep-.6,.66,1.4,'pale',lo,hi)
        if side=='L': follow(n,'L.outerRib',dep+.1,.49,1.2,'frame',lo,hi)
        # Offset the dark channels between jambs and their raised rim strips.
        for u in ([.83,.851,.872] if side=='L' else [.092,.123,.59]):
            p=face(side,u,lo,dep-.46);q=face(side,u,hi,dep-.46)
            tube(n,p,q,RNG.choice([.06,.10,.125]),'pipe',10)
    d=LINES['L.ram']
    stop=Vector(DATA['anchors']['L.ramStop'])
    head=cross(660,d['pts'][0],stop.y+.6)
    end=stop+Vector((2.0,0,.4))
    beam('L.inclined actuator',end,head+(head-end)*.38,1.48,1.9,'rail')
    beam('L.inclined actuator',end,head,.7,.15,'pale')
    beam('L.inclined actuator',stop,stop+Vector((4,0,.22)),1.28,1.6,'metal')
    beam('L.inclined actuator',stop+Vector((2.7,0,-.3)),stop+Vector((4.4,0,-5.3)),.64,.87,'pale')

def machinery():
    for side,dep in [('L',31),('R',-6)]:
        dep+=2.8
        n=side+'.recess equipment'
        for band in range(18):
            t=-100+band*74+RNG.uniform(-14,11)
            for a,b in ((.09,.31),(.42,.60),(.73,.90)):
                if RNG.random()<.17: continue
                start=t+RNG.uniform(0,13)
                height=RNG.uniform(18,64)
                width=(b-a)*RNG.uniform(.35,1)
                u=a+RNG.uniform(0,b-a-width)
                if RNG.random()<.47:
                    rect(n,side,u,u+width,start,start+height,dep+1.5,RNG.uniform(.5,1.2),RNG.choice(['frame','metal','steel','khaki']))
                    for k in range(RNG.randrange(2,8)):
                        q=start+5+k*3
                        if q<start+height-2:rect(n,side,u+.004,u+width-.004,q,q+1.4,dep+1.46,.15,'black')
                    rect(n,side,u+.003,u+.015,start+2,start+4,dep+1.44,.08,'label')
                else:
                    for k in range(RNG.randrange(2,5)):
                        s=u+k*.018
                        t1=start+height*RNG.uniform(.7,1)
                        p=face(side,s,start,dep+1.8);q=face(side,s,t1,dep+1.8)
                        tube(n,p,q,RNG.uniform(.055,.14),'pipe')
                        for v in (.21,.82):
                            w=p.lerp(q,v)
                            tube(n,w,w+Vector((0,0,.10)),.15,'rail')
        # A few high-contrast service lights behind the machinery.
        for u,t in ((.32,104),(.88,282),(.45,46),(.23,621)):
            rect(n,side,u,u+.014,t,t+1.5,dep+.5,.15,'lamp')
    # Curved plumbing in front of the open apertures has recognisable silhouettes and alternating
    # insulation collars. Tube and transverse pill-shaped accumulators vary from bay to bay.
    for side,plane,spans in [('L',30.8,[(.12,.33),(.37,.58),(.61,.73)]),
                             ('R',-3.6,[(.11,.3),(.419,.575),(.74,.916)])]:
        n=side+'.recess equipment'
        for row in range(12):
            t=-38+row*83+RNG.uniform(-13,12)
            for col,(u,v) in enumerate(spans):
                if (row+2*col)%4==1:continue
                y=plane+RNG.uniform(-.66,.42)
                a=face(side,u,t+6,y);b=face(side,u+.01,t+31,y)
                c=face(side,v-.018,t+38,y-.4);d=face(side,v,t+65,y-.4)
                rad=RNG.uniform(.077,.16)
                for j,shift in enumerate((0,.27,.58)):
                    vct=Vector((shift,0,-shift*.18))
                    for start,end in ((a,b),(b,c),(c,d)):
                        tube(n,start+vct,end+vct,rad*.83,'pipe' if j!=1 else 'brass',9)
                    for mark in (.24,.78):
                        mid=a.lerp(b,mark)+vct
                        tube(n,mid,mid+Vector((0,0,.13)),rad*1.34,'edge')
                if col!=1:
                    width=(v-u)*.80
                    x0=face(side,u,t+42,y+.48)
                    x1=face(side,u+width,t+38,y+.48)
                    tube(n,x0,x1,RNG.uniform(.21,.37),'steel',12)
                    tube(n,x0,x0.lerp(x1,.075),.38,'frame',12)
        for j in range(18):
            u=RNG.uniform(.08,.94);t=RNG.uniform(-43,1030)
            p=face(side,u,t,plane+1);q=face(side,u+.048,t+18,plane+1)
            beam(n,p,q,.22,.6,'steel')
    # Three long machinery covers interrupt the deck rhythm. Their deep projecting returns
    # hide parts of the cross decks and carry narrow pipes, inspection steps and patch plates.
    for side,u,v,top,btm,dep,mat,bias in [
        ('L',.125,.304,-28,234,28.2,'frame',-9),
        ('L',.49,.60,302,582,28.6,'frame',-14),
        ('L',.24,.41,574,758,27.8,'metal',-15),
        ('L',.854,.926,136,415,28.0,'rail',-8),
        ('R',.083,.216,383,590,-7.3,'khaki',-18),
        ('R',.324,.494,420,651,-6.3,'metal',-15),
        ('R',.737,.843,-60,185,-7.7,'frame',-13),
        ('R',.127,.283,-80,52,-6.4,'rail',-11)]:
        n=side+'.recess equipment'
        verts=[face(side,s,t,dep) for s,t in ((u,top),(v,top+bias),(v,btm+bias),(u,btm))]
        extrusion(n,verts,2.2,mat,'frame')
        for fraction in (.16,.72,.825):
            off=Vector((0,-.08,0))
            p=verts[0].lerp(verts[3],fraction)+off
            q=verts[1].lerp(verts[2],fraction)+off
            beam(n,p,q,.13,.21,'steel')
        for k in range(3):
            p=verts[3].lerp(verts[2],.2+.28*k)+Vector((0,.23,0))
            tube(n,p,p+Vector((.18,0,-2.0)),.19,'pipe')
    for side,dep,split in [('L',31,.69),('R',-6,.54)]:
        # Communication/hoseline bundling occupies the long inboard recess.
        for j in range(4):
            u=split+j*.014
            p=face(side,u,32,dep+.2);q=face(side,u,985,dep+.2)
            tube(side+'.recess equipment',p,q,.068+.016*(j%3),'pipe',10)
            for h in range(45,983,43):
                v=face(side,u,h,dep+.15)
                tube(side+'.recess equipment',v,v+Vector((0,0,.18)),.12,'frame',8)
    for n,corner,mat in [('R.slide','R.slideFoot','khaki'),('R.channel','R.channelHeel','pale'),('L.shoe','L.boxFoot','metal')]:
        dep=DATA['anchors'][corner][1]
        v=traced_plate(n,1.6,mat,dep)
        for k in (.16,.65,.88):
            a=v[0].lerp(v[3],k);b=v[1].lerp(v[2],k)
            shift=Vector((0,-.06,0))
            beam(n,a+shift,b+shift,.16,.20,'frame')
        for a,b in ((v[0],v[3]),(v[1],v[2])):
            beam(n,a,b,.14,.26,'edge')
        if n=='R.channel':
            extrusion(n,[v[0].lerp(v[1],.19),v[0].lerp(v[1],.79),v[3].lerp(v[2],.79),v[3].lerp(v[2],.19)],-.09,'frame')
    v=[Vector(q) for q in LINES['R.slide']['xyz'][:-1]]
    for a in (.23,.45,.66,.84):
        p=v[3].lerp(v[2],a)+Vector((0,.45,0))
        tube('R.slide rods',p,p+Vector((.45,0,-3.4)),.23,'pipe')

def launch_jaws():
    for n in ('L.jaw','R.jaw','R.flankJaw'):
        v=traced_plate(n,.9,'jaw' if n=='L.jaw' else 'jawShade',edge='metal')
        a,b,c,d=v
        for i in range(1,15):
            fac=i/15
            p=a.lerp(b,fac);q=d.lerp(c,fac)
            if n!='L.jaw':p=b.lerp(a,fac);q=c.lerp(d,fac)
            p.y-=.08;q.y-=.08
            tube(n,p,q,.046,'steel',6)
        for p,q,w,mat in ((a,b,.46,'steel'),(b,c,.42,'frame'),(c,d,.49,'steel'),(d,a,.32,'frame')):
            off=Vector((0,-.12,0))
            beam(n,p+off,q+off,w,.65,mat)
    d=LINES['L.cradle']
    cr=[cross(660,p,DATA['anchors']['L.cradleHeel'][1]) for p in d['pts'][:3]]
    for p,q in zip(cr,cr[1:]+[cr[0]]):beam('L.cradle',p,q,.57,.75,'steel')
    far=[x+Vector((-.5,2.6,.4)) for x in cr]
    for p,q in zip(far,far[1:]+[far[0]]):beam('L.cradle',p,q,.39,.61,'frame')
    for p,q in zip(cr,far):tube('L.cradle',p,q,.14,'pipe')
    beam('L.cradle',cr[1],cr[1]+Vector((.22,0,7.9)),.53,.61,'steel')
    # Underside of the outboard door and its box-truss frame show through the right bank of smoke.
    shape=[cross(660,p,-16.7) for p in ((1182,197),(1272,154),(1320,143),(1320,315),(1254,327),(1199,287))]
    extrusion('R.flankJaw',shape,3.6,'black','frame')
    for y in (203,240,279):
        a=cross(660,(1197,y),-16.9);b=cross(660,(1292,y-39),-16.9)
        beam('R.flankJaw',a,b,.34,1.2,'steel')
    # Chamfered, warm crown on the lit side of the east rails.
    for side,f,s,t0,t1,dep in [('R',.032,.087,-84,1180,-7.5),('R',.632,.691,-83,1160,-10.6),
                                ('L',.73,.776,-78,1190,30.4)]:
        n=side+'.flanged slide guides'
        for t,e in [(t0,220),(220,544),(544,t1)]:
            points=[face(side,f,t,dep),face(side,s,t,dep+.70),face(side,s,e,dep+.70),face(side,f,e,dep)]
            extrusion(n,points,.7,'warmEdge','khaki')
            for a,b in ((points[0],points[3]),(points[1],points[2])):
                beam(n,a,b,.18,.27,'pale')


def upper_bridge():
    d=LINES['L.head'];p=[Vector(v) for v in d['xyz']]
    for a,b in zip(p,p[1:]):
        beam('west foreground tower',a,b,2,2.6,'khaki')
        for i in range(1,4):
            sh=Vector((-1.1*i,0,.15*i))
            beam('west foreground tower',a+sh,b+sh,.47,.9,'frame')
        run=b-a
        for j in range(9):
            low=a+run*(j/9)+Vector((-4.4,.18,.28))
            high=a+run*((j+1)/9)+Vector((-.95,.18,.08))
            beam('west foreground tower',low,high,.23,.36,'steel')
            cross_tip=low+Vector((2.9,.15,0))
            beam('west foreground tower',low,cross_tip,.30,.48,'frame')

    bottom=p[-1]
    beam('west foreground tower',bottom,bottom+(p[-1]-p[-2])*.8,2.2,2,'frame')
    v=[Vector(v) for v in LINES['L.bridge']['xyz']]
    # Shallow chord and open underside only enter the final few frames.
    top=[p+Vector((0,.4,2.1)) for p in v]
    for i in range(3):
        beam('west head bridge',v[i],v[i+1],.35,.75,'steel')
        beam('west head bridge',top[i],top[i+1],.47,1.4,'khaki')
        for j in range(4):
            a=v[i].lerp(v[i+1],j/4);b=top[i].lerp(top[i+1],(j+1)/4)
            beam('west head bridge',a,b,.14,.3,'frame')
            beam('west head bridge',a,a+Vector((0,0,2)),.17,.3,'pale')

def cables():
    for name,d in LINES.items():
        if 'guy' not in name.lower() and 'center' not in name: continue
        top,bot=d['pts']
        lo,hi=-75,1190
        x_at=lambda y: top[0]+(bot[0]-top[0])*(y-top[1])/(bot[1]-top[1])
        p=cross(746,(x_at(lo),lo),d['plane'])
        q=cross(746,(x_at(hi),hi),d['plane'])
        pale=name in ('L.guy2','L.centerGuide','R.centerGuide','R.guy1')
        tube('guy wires',p,q,RNG.uniform(.078,.106) if pale else RNG.uniform(.065,.086),'wireLit' if pale else 'wire',8)

def emit_meshes():
    for name,(verts,faces,mats) in STORE.items():
        me=bpy.data.meshes.new(name)
        me.from_pydata(verts,[],faces)
        me.update()
        matlist=list(dict.fromkeys(mats))
        for mat in matlist: me.materials.append(PALETTE[mat])
        indices={m:i for i,m in enumerate(matlist)}
        me.polygons.foreach_set('material_index',[indices[m] for m in mats])
        ob=bpy.data.objects.new(name,me)
        bpy.context.scene.collection.objects.link(ob)
        OUT.append(ob)

def make_materials():
    # These are worn paint colours. Scene light, sun occlusion and the shot grade set their on-screen values.
    colors={'black':(.028,.034,.031),'back':(.049,.062,.060),'frame':(.095,.112,.103),
            'metal':(.121,.147,.137),'steel':(.178,.193,.171),'pipe':(.21,.224,.193),
            'pale':(.70,.57,.35),'rail':(.39,.33,.229),'edge':(.51,.44,.30),
            'khaki':(.60,.403,.255),'jaw':(.33,.336,.265),'label':(.48,.45,.33),
            'brass':(.29,.205,.126),'warmEdge':(.85,.64,.38),'jawShade':(.135,.117,.10),'wire':(.075,.092,.09),'wireLit':(.52,.52,.44)}
    m={k:sr.mat.paint('LT.'+k,v,rough=.55 if k in ('pale','pipe') else .69,wear=.32) for k,v in colors.items()}
    m['lamp']=sr.mat.emit('LT.worklight',(1,.80,.53),4)
    return m

sr.scene.reset('launch_towers',1,1)
PALETTE=make_materials()
tower_bays()
slide_rails()
machinery()
launch_jaws()
upper_bridge()
cables()
emit_meshes()
for name,position in DATA['anchors'].items():
    OUT.append(sr.proj.anchor('tower.'+name,position))
sys.path.insert(0, str(HERE))
from backwall import add_backwall
OUT.extend(add_backwall())
asset=sr.geo.collection('launch_towers',OUT)
sr.asset.save(asset,'launch_towers')



