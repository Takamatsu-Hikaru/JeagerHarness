from pathlib import Path
import sys
sys.path.insert(0,r'D:\Craft\projects\shot-replica')
import sr
import bpy, json, math, random
from mathutils import Vector

HERE=Path(__file__).resolve().parent
D=json.loads((HERE/'survey.json').read_text())
A,B,C=D['plane']
RX,RY,R=D['ring']
DY=math.sqrt(1+B*B)
H=3.55
sr.scene.reset()
rng=random.Random(392)
def paint(name,rgb,rough=.8):
    return sr.mat.paint('x07_'+name,rgb,rough=rough,wear=.34)
CONC=[paint('paving_'+str(i),(v,v*.99,v*.82)) for i,v in enumerate((.215,.235,.25,.255,.274,.29))]
WALL=paint('wet_quay_wall',(.075,.084,.076))
CURB=paint('apron_edge',(.37,.36,.30))
INK=paint('apron_lane',(.56,.54,.44))
WHITE=paint('port_cream',(.54,.54,.44))
DARK=paint('port_shadow',(.09,.105,.10))
SAND=paint('tidal_sand',(.25,.30,.28))
BOXES=[paint('roof_'+str(i),(v*.92,v,v*.93)) for i,v in enumerate((.075,.105,.15,.19,.26,.34,.45,.53))]

APRON=bpy.data.materials.new('traced and stencilled apron asphalt')
APRON.use_nodes=True
nodes=APRON.node_tree.nodes; links=APRON.node_tree.links
albedo=nodes.new('ShaderNodeTexImage'); albedo.image=bpy.data.images.load(str(HERE/'apron_albedo.png'),check_existing=True)
bs=nodes.get('Principled BSDF');links.new(albedo.outputs['Color'],bs.inputs['Base Color']);bs.inputs['Roughness'].default_value=.85

def xyz(x,y,h):
    return Vector((x,y,A*x+B*y+C+h))
def world(name):
    return [Vector(p) for p in D['structures'][name]['world']]
def height(p):
    return p.z-(A*p.x+B*p.y+C)
def prism(name,points,depth,top,wall=WALL):
    v=[Vector(p) for p in points]
    area=sum(p.x*q.y-q.x*p.y for p,q in zip(v,v[1:]+v[:1]))
    if area<0:v.reverse()
    n=len(v);faces=[tuple(range(n)),tuple(reversed(range(n,2*n)))]
    faces.extend((i+n,(i+1)%n+n,(i+1)%n,i) for i in range(n))
    me=bpy.data.meshes.new(name);me.from_pydata(v+[p-Vector((0,0,depth)) for p in v],[],faces);me.update()
    ob=bpy.data.objects.new(name,me);bpy.context.scene.collection.objects.link(ob)
    me.materials.append(top);me.materials.append(wall)
    for p in me.polygons:p.material_index=int(p.index>0)
    if top==APRON:
        uv=me.uv_layers.new(name='Apron ground chart')
        for loop in me.loops:
            pos=me.vertices[loop.vertex_index].co
            uv.data[loop.index].uv=((pos.x-RX)/32+.5,(pos.y-RY)*DY/32+.5)
    return ob
def rect(name,x,y,l,w,h,depth,ang,mat):
    ca,sa=math.cos(ang),math.sin(ang)
    return prism(name,[xyz(x+u*ca-v*sa,y+(u*sa+v*ca)/DY,h) for u,v in ((-l/2,-w/2),(l/2,-w/2),(l/2,w/2),(-l/2,w/2))],depth,mat)
def curve(name,pts,r,mat):
    cu=bpy.data.curves.new(name,'CURVE');cu.dimensions='3D';cu.bevel_depth=r;cu.bevel_resolution=0;cu.resolution_u=1
    sp=cu.splines.new('POLY');sp.points.add(len(pts)-1)
    for x,p in zip(sp.points,pts):x.co=(*p,1)
    ob=bpy.data.objects.new(name,cu);bpy.context.scene.collection.objects.link(ob);cu.materials.append(mat);return ob
def at_angle(rad,angle,h):
    return xyz(RX+rad*math.cos(angle),RY+rad*math.sin(angle)/DY,h)
def annular(name,ra,rb,a,b,h,depth,mat):
    n=max(3,int((b-a)*19))
    steps=[a+(b-a)*k/n for k in range(n+1)]
    return prism(name,[at_angle(rb,t,h) for t in steps]+[at_angle(ra,t,h) for t in reversed(steps)],depth,mat)
def apron():
    for i in range(16):
        a=2*math.pi*i/16;b=2*math.pi*(i+1)/16
        annular('apron expansion bay '+str(i),R-8.2,R,a+.0012,b-.0012,H,1.75,APRON)
        annular('outboard curb '+str(i),R-.17,R+.06,a,b,H+.10,.24,CURB)
        annular('perimeter drainage channel '+str(i),R-.54,R-.45,a,b,H+.015,.02,DARK)
    for i in range(14):
        t=i*2*math.pi/14; p=at_angle(R-5.4,t,H-1.4)
        rect('well machinery raft',p.x,p.y,1.8,1.1,H-1.2,1.25,t,CONC[i%6])
        rect('well power unit',p.x,p.y,1.0,.34,H-.4,.7,t,WHITE)
    # Lower transfer gallery below the pavement connects the exposed winches.
    for i in range(26):
        t=2*math.pi*(i+.12)/26
        p=at_angle(R-6.2,t,H+.03)
        rect('drainage cover',p.x,p.y,.56,.095,H+.023,.026,t,CONC[0])
        for j in range(4):
            rr=R-6.35+j*.21
            q=at_angle(rr,t-.05,H+.04)
            rect('maintenance parking paint',q.x,q.y,.66,.035,H+.034,.018,t,INK)

def gantries():
    for i,t in enumerate([.12,.52,1.2,2.6,3.21,3.55,4.8,5.7]):
        p=at_angle(R+.1,t,H);s=at_angle(R+1.15,t,H+.55);q=at_angle(R+1.8,t,H+.57)
        rect('dock spur raft',s.x,s.y,2.8,1.2,H+.25,.68,t,CONC[i%6])
        rect('hoist plinth',p.x,p.y,.95,1.65,H+1.05,.78,t,WHITE)
        sr.kit.truss_beam(p,s,.18,seed=i,bays=4,name='dock hoist truss')
        rect('outer loading bumper',q.x,q.y,.25,1.54,H+.56,.40,t,CURB)
        for j in range(3):
            delta=(j-1)*.27
            pp=at_angle(R+.25+j*.31,t+.025*math.sin(i),H+.55)
            rect('service rail drive',pp.x,pp.y,.15,1.48,H+.66+.04*j,.20,t,BOXES[3+j])
        sr.kit.greebles(((s.x-.55,s.y-.55,s.z+.34),(s.x+.55,s.y+.55,s.z+.38)),density=16,seed=i+50,scale=.34,name='berthing winches and duct caps')
        sr.kit.hull_block((.72,.55,.40),seed=16+i,name='service cabinet',loc=at_angle(R+.42,t+.013,H+.80),rot=(-26,0,math.degrees(t)),dirty=True,markings=False)
    p,q=world('apron.mast');q=Vector(D['anchors']['apron.mast_tip'])
    foot=p-Vector((0,0,2.2));sr.kit.truss_beam(foot,p,.21,seed=4,bays=6,name='mast base')
    curve('apron mast boom',[p,q],.052,WHITE)
    curve('mast stay',[p-Vector((.04,0,.6)),q-Vector((.12,0,0))],.013,DARK)
    # Exposed inner service ring carries several layers below the apron.
    for i,t in enumerate([.0,1.0,2.,3.,4.,5.]):
        annular('inner ring walkway',R-6.9,R-6.2,t,t+.7,H-.65,.36,WHITE)
        p=at_angle(R-6.55,t+.38,H-.4)
        sr.kit.tank(.25,1.45,seed=i,loc=p,name='wash vessel')

def apron_plant():
    # Tangential service galleries lie on the camera-facing east and west flanks.
    # Their compound footprints are located from f853's outward arm and the lower industrial
    # banks at 881/930. The largely open north-eastern tarmac remains visible at cut-in.
    pit=paint('plant trench',(.052,.060,.055))
    shell=paint('weathered crane enamel',(.42,.43,.36))
    vents=paint('equipment louvre slats',(.19,.22,.21))
    for side in (0,math.pi):
        for idx,deg in enumerate((-47,-35,-23,-12,-3,8,18)):
            t=math.radians(deg)+side
            rr=R-2.0+(.32 if idx%2 else -.3)
            center=at_angle(rr,t,H+.13)
            tangent=t+math.pi/2
            length=2.2+idx%3*.42
            rect('recessed power gallery',center.x,center.y,length,1.65,H+.08,.10,tangent,pit)
            rect('service gallery inset floor',center.x,center.y,length-.24,1.13,H+.11,.07,tangent,CONC[0])
            # Tall curb parapet frames the dark trough and throws a narrow shadow across its floor.
            for dr in (-.86,.87):
                q=at_angle(rr+dr,t,H)
                rect('raised gallery surround',q.x,q.y,length+.10,.15,H+.26,.30,tangent,CURB)
            for j in range(3):
                phase=t+(j-1)*.075
                q=at_angle(rr+.12*math.sin(j+idx),phase,H+.38)
                base=at_angle(rr+.12*math.sin(j+idx),phase,H+.23)
                rect('machine saddle',base.x,base.y,.52,.88,H+.25,.20,tangent,DARK)
                if (idx+j)%3==1:
                    sr.kit.tank(.27,.90,seed=idx*3+j,loc=q+Vector((0,0,.08)),
                                rot=(-28,0,math.degrees(t)),name='gallery pressure vessel')
                else:
                    rect('service enclosure',q.x,q.y,.69,1.00,H+.57+.14*(j%2),.46,tangent,shell if j%2 else WHITE)
                    for k in range(4):
                        r=at_angle(rr-.22+k*.13,phase,H)
                        rect('raised roof ventilation grille',r.x,r.y,.5,.046,H+.59+.14*(j%2),.035,tangent,vents)
            for dr in (-1.12,-1.25):
                curve('pale concentric utility mains',[at_angle(rr+dr,t-.09+j*.018,H+.30) for j in range(11)],.046,CURB)
            p0=at_angle(rr+.83,t-.09,H+.25); p1=at_angle(rr+.83,t+.09,H+.25)
            sr.kit.railing([p0,p1],height=.20,radius=.012,spacing=.34,name='gallery guardrail')
            if idx in (2,4,6):
                a=at_angle(rr-.8,t-.06,H+.42);b=at_angle(rr+1.2,t-.06,H+.95);c=at_angle(rr+2.0,t+.035,H+.85)
                sr.kit.truss_beam(a,b,.19,seed=30+idx,bays=5,name='maintenance crane mast')
                sr.kit.truss_beam(b,c,.16,seed=50+idx,bays=4,name='maintenance crane trolley')
    for side in (0,math.pi):
        for idx,t0 in enumerate((-.75,-.30,.16)):
            t=t0+side
            annular('recessed well foundation',R-9.65,R-7.7,t,t+.44,H-1.25,1.17,DARK)
            annular('well scaffold catwalk',R-9.2,R-8.7,t,t+.44,H-.60,.24,WHITE)
            for j in range(5):
                a=at_angle(R-9.45,t+.085*j,H-1.14);b=at_angle(R-7.8,t+.085*j,H-.02)
                sr.kit.truss_beam(a,b,.17,seed=70+idx+j,bays=4,name='inboard well support')
    # Large paired hoist heads at the right edge of f853.
    for j,t in enumerate((.20,.28)):
        q=at_angle(R+.78,t,H+.30)
        rect('seaward hoist machinery pad',q.x,q.y,2.3,1.62,H+.48,.39,t,CONC[4])
        base=at_angle(R+1.11,t,H+.62)
        sr.kit.hull_block((1.49,.74,.62),seed=78+j,loc=base,rot=(-27,0,math.degrees(t)),name='seaward winch motor',dirty=True,markings=False)
        for dr in (-.39,.36):
            pos=at_angle(R+.96+dr,t+.041,H+.59)
            rect('hoist electrical housing',pos.x,pos.y,.55,.35,H+.92,.42,t,WHITE)
def freight_berths():
    h=D['structures']['berth.seawall']['height']
    p,q,r=world('berth.seawall');q=Vector(D['anchors']['berth.se_corner'])
    tangent=(q-p);unit=tangent.normalized();dx=.40;dy=.91
    u=Vector((dx,dy,A*dx+B*dy))
    # An open U-shaped breakwater with finger piers; the stepped crosshead is the part at right.
    prism('berth seaward arm',[p-3*unit,q,q+u*1.5,p-3*unit+u*1.5],.68,CONC[3])
    prism('berth crosshead',[q,q+u*8,q+u*8-unit*1.5,q-unit*1.5],.85,WHITE)
    pts=world('berth.inner_west')
    prism('pier through middle slip',pts,.62,CONC[2])
    a=q+u*6.6;b=a-unit*11.8;prism('main quay',[a,b,b+u*3,a+u*3],.96,CONC[3])
    for i in range(6):
        c=b+(a-b)*(i+.6)/7+u*1.9
        rect('dock shed',c.x,c.y,1.15,.73,h+.58,.54,-.38,BOXES[(i+3)%8])
    for j in range(9):
        k=b+(a-b)*((j+.45)/9)+u*.8
        sr.kit.greebles(((k.x-.47,k.y-.25,k.z+.10),(k.x+.47,k.y+.25,k.z+.18)),density=22,seed=240+j,scale=.5,name='dock pumps and shore power')
    for j in (1.2,2.7,4.7,6.65):
        k=q+u*j-unit*.7
        sr.kit.hull_block((.70,.54,.36),seed=int(j*7),loc=k+Vector((0,0,.32)),rot=(-26,0,-20),markings=False,dirty=True,name='quayside equipment shelter')
    sr.kit.railing([p,q],height=.13,radius=.011,spacing=.45,name='quay safety rail')
    for i in range(4):
        c=a+(b-a)*((i+.65)/5)
        curve('service dock jib',[c,c+u*(-.55)+Vector((0,0,.6)),c+u*(-1.65)+Vector((0,0,.3))],.043,WHITE)

def terminal():
    h=D['structures']['terminal.roof']['height'];roof=world('terminal.roof');roof[3]=Vector(D['anchors']['terminal.ne_corner'])
    p=world('terminal.quay')
    prism('notched receiving quay',p+list(reversed([q+Vector((0,9,9*B)) for q in p])),.88,CONC[4])
    prism('outer terminal pier',roof,.9,CONC[3])
    t=-.36;u=Vector((math.cos(t),math.sin(t)/DY,0));v=Vector((-math.sin(t),math.cos(t)/DY,0))
    for i in range(8):
        c=Vector((.6,21.6,0))+u*(2.25*i)
        rect('quayside warehousing',c.x,c.y,1.78,1.05,h+.28,.27,t,BOXES[i%8])
        c+=v*2.25;rect('cream terminal service roof',c.x,c.y,2.02,1.22,h+.50,.47,t,WHITE)
        for j in (-.55,.5):
            q=c+u*j;rect('roof duct',q.x,q.y,.23,.38,h+.6,.11,t,CONC[2])
    sr.kit.railing([roof[2],roof[3],roof[4]],height=.11,radius=.012,spacing=.6,name='terminal guardrail')

def breakwater():
    pts=world('breakwater.wall');pts[0]=Vector(D['anchors']['breakwater.outer_tip'])
    prism('outer breakwater crown',pts,2.65,CONC[3])
    for k in range(14):
        c=Vector((21.98,-15.6-.8*k,0));rect('berthing strip',c.x,c.y,.38,.68,1.60,.17,0,CURB)
    rect('harbour quay annex',26.7,-20.3,4.2,10.0,.8,2.4,-.14,CONC[1])

def coastline():
    edge=world('coast.waterline');edge=[xyz(-37,48,.12),xyz(-39,28,.12),xyz(-40,18,.12)]+edge+[xyz(-53,-42,.12)]
    prism('shelving beach',edge+list(reversed([p+Vector((-36,0,-36*A)) for p in edge])),2.25,SAND)
    # A shallow sloping foreshore takes the vertical edge down to the tidal plane.
    wet=paint('wet shore',(.045,.083,.102))
    for i,(pa,pb) in enumerate(zip(edge,edge[1:])):
        lo=Vector((.55,0,.55*A-1.85))
        prism('tidal beach ramp',[pa,pb,pb+lo,pa+lo],.15,wet)
    strip=[p+Vector((-1.45,0,-1.45*A+.02)) for p in edge]
    prism('inland green-grey industrial ground',strip+list(reversed([p+Vector((-34,0,-34*A)) for p in strip])),.12,BOXES[1])
    centre=[p+Vector((-2.1,0,-2.1*A+.07)) for p in edge]
    curve('coast road',centre,.27,CONC[3]);curve('coast road dividing line',[p+Vector((0,0,.22)) for p in centre],.023,INK)
    for a,b in zip(centre,centre[1:]):
        length=(b-a).length
        n=round(length/.8)
        for i in range(n):
            p=a.lerp(b,(i+.5)/n)
            for j in range(26):
                h=rng.uniform(.13,.95)
                q=p+Vector((-.4-j*.80+rng.uniform(-.32,.32),rng.uniform(-.29,.29),0))
                rect('port warehouse',q.x,q.y,rng.uniform(.33,.96),rng.uniform(.30,.89),h,h, .24+.15*math.sin(i*.33+j*.4),BOXES[rng.randrange(len(BOXES))])
apron();gantries();apron_plant();freight_berths();terminal();breakwater();coastline()
# Join repeated surfaces so appending and motion-blur dependency evaluation stay inexpensive.
meshes=[o for o in bpy.context.scene.objects if o.type=='MESH']
sr.geo.join(meshes,'island concrete, plant and quays')
coll=sr.geo.collection('x07_launch_island',list(bpy.context.scene.objects))
sr.asset.save(coll,'x07_launch_island')

