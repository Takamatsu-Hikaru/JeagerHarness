"""Section models for the rings, drum chain and guide clamps, in solved-camera units."""
import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
import json, math, random
from pathlib import Path
import bpy
from mathutils import Vector, Matrix, Euler, Quaternion
from math import sin,cos,pi
ROOT=Path(__file__).resolve().parents[2]
SHOT=ROOT/'shots/l8_spine'
FOCAL=98.61*1280/36
def V(x,y,z):return Vector((x,y,z))
def orient(a):return Matrix.Rotation(a,3,'Z')
class Fabrication:
    def __init__(self,name):
        self.name=name;self.v=[];self.f=[];self.mi=[];self.rng=random.Random(name)
    def insert(self,vs,fs,material):
        n=len(self.v); self.v.extend(tuple(v) for v in vs)
        self.f.extend(tuple(n+i for i in face) for face in fs);self.mi.extend([material]*len(fs))
    def box(self,p,s,m,angle=0,bevel=0):
        x,y,z=(q*.5 for q in s); t=min(bevel,x*.45,y*.45)
        ring=[(-x+t,-y),(x-t,-y),(x,-y+t),(x,y-t),(x-t,y),(-x+t,y),(-x,y-t),(-x,-y+t)] if t else [(-x,-y),(x,-y),(x,y),(-x,y)]
        R=orient(angle);C=Vector(p);n=len(ring)
        verts=[C+R@V(i,j,k) for k in (-z,z) for i,j in ring]
        self.insert(verts,[tuple(reversed(range(n))),tuple(range(n,n*2))]+[(a,(a+1)%n,(a+1)%n+n,a+n) for a in range(n)],m)
    def tube(self,a,b,r,m,rb=None,n=8):
        a,b=Vector(a),Vector(b); w=(b-a).normalized()
        if w.length<.1:return
        u=w.cross(V(0,0,1) if abs(w.z)<.8 else V(0,1,0)).normalized();v=w.cross(u)
        circle=[u*cos(j*2*pi/n)+v*sin(j*2*pi/n) for j in range(n)]
        self.insert([a+r*d for d in circle]+[b+(r if rb is None else rb)*d for d in circle],
                    [tuple(reversed(range(n))),tuple(range(n,n*2))]+[(j,(j+1)%n,(j+1)%n+n,j+n) for j in range(n)],m)
    def cyl(self,x,y,z,r,h,m,top=None,n=24):self.tube((x,y,z-h/2),(x,y,z+h/2),r,m,top,n)
    def output(self):
        me=bpy.data.meshes.new(self.name);me.from_pydata(self.v,[],self.f)
        for m in MAT:me.materials.append(m)
        me.polygons.foreach_set('material_index',self.mi);me.update()
        obj=bpy.data.objects.new(self.name,me);bpy.context.scene.collection.objects.link(obj);return obj

def palette():
    return [sr.mat.paint('spine gallery well',(.022,.030,.030),.69,.75),sr.mat.hull_grey('spine gallery plating',.29,.75),
            sr.mat.hull_grey('spine gallery pale covers',.50,.8),sr.mat.paint('spine gallery rail',(.13,.15,.15),.48,.52),
            sr.mat.glass_dark('spine gallery glass'),sr.mat.paint('spine gallery rubbed edges',(.56,.58,.55),.46,.5),
            sr.mat.paint('spine gallery ochre',(.25,.19,.085),.58,.8),sr.mat.emit('spine gallery markers',(.58,.76,.78),.24),sr.mat.paint('spine abraded ceramic',(.85,.87,.82),.32,.26)]

def arc_point(r,a,z):return V(r*cos(a),r*sin(a),z)
def sector(b,a0,a1,rin,rout,z0,z1,m,steps=3):
    pts=[]
    for j in range(steps+1):
        a=a0+(a1-a0)*j/steps
        pts.extend([arc_point(rin,a,z0),arc_point(rout,a,z0),arc_point(rout,a,z1),arc_point(rin,a,z1)])
    fs=[(0,1,2,3),tuple(reversed(range(len(pts)-4,len(pts))))]
    for j in range(steps):
        i=4*j
        fs.extend((i+k,i+k+4,i+(k+1)%4+4,i+(k+1)%4) for k in range(4))
    b.insert(pts,fs,m)
def roof_facet(b,r,a,span,width,z,rise,m):
    # Two sloping metal folds along the crown catch sunlight at different ring angles.
    left=a-span*.5;right=a+span*.5
    b.insert([arc_point(r-width/2,left,z),arc_point(r+width/2,left,z+rise),
              arc_point(r+width/2,right,z+rise),arc_point(r-width/2,right,z)],[(0,1,2,3)],m)

def face_equipment(b,center,angle,width,height):
    R=orient(angle);C=Vector(center)
    def spot(x,y,z):return C+R@V(x,y,z)
    for k in range(3):
        y=(k-1)*width*.27
        b.box(spot(0,y,0),(4,width*.21,height*.66),3,angle,2)
        b.box(spot(2.3,y,-1),(1,width*.13,height*.41),0,angle)
        b.box(spot(3,y,height*.22),(3,width*.18,2),5,angle)
    b.tube(spot(4,-width*.45,-height*.36),spot(4,width*.43,-height*.36),1.8,2,n=6)

def gallery_ring(near):
    b=Fabrication('Inner transfer ring' if near else 'Outer segmented gallery')
    # Pixel dimensions on the plane through the ring centre. Multi-view deck traces
    # set the radius, inclination, cabin depths and distinct upper/lower chords.
    R=610; width=48 if near else 60; H=49 if near else 61
    for i in range(28):
        a=2*pi*i/28;h=pi/28
        H=(49+19*max(0,-sin(a))) if near else (61+25*max(0,-sin(a)))
        left=a-h+.0022;right=a+h-.0022
        outer=R;inner=R-width
        # Broad pale sloping panels on the port turn and the aft starboard return.
        if i in (0,1,2,3,11,12,13,14,15,16,17,18,19,20):
            for k in range(2):
                t=a+(k-.5)*h*.92; span=h*(.60 if (k+i)%3 else .81)
                roof_facet(b,R-width*.51,t,span,width*.73,3,11 if i in (12,13,14,15) else 6,8 if (i+k)%4 else 5)
            if i%3==0:roof_facet(b,R-7,a,h*1.65,8,2,-7,8)
        # Several runs expose ducts and frames in the location of the near-face gallery.
        open_side=(16<=i<=22) or (near and i%6 in (1,2))
        sector(b,left,right,inner+4,outer-8,-H+4,-7,0)
        sector(b,left,right,inner,outer,-8,0,2 if i%5!=1 else 1)
        sector(b,left,right,inner+1,outer,-H-3,-H+3,1 if i%4 else 2)
        if not open_side:
            sector(b,left+.005,right-.005,outer-7,outer-1,-H+9,-8,1 if i%4 else 2)
        for k in range(5):
            t=left+(right-left)*(k+.18)/5
            if open_side:
                b.box(arc_point(outer-6,t,-H*.53),(9,4,H*.91),2 if k==0 else 3,t)
                sector(b,t+.004,t+.032,outer-8,outer-7,-H+12,-19,4,1)
                sector(b,t,t+.033,outer-3,outer-1,-30,-26,1,1)
            else:
                b.box(arc_point(outer,t,-H*.62),(2,17 if k%2 else 7,3),3,t)
        # A short sill returns around each underside inspection opening.
        sector(b,left+.008,right-.008,inner,inner+3,-H+10,-13,1)
        for k in range(2):
            t=a+(k-.5)*h*.8
            b.box(arc_point(R-width*.48,t,1.4),(width*.67,30,2.8),2 if (i+k)%3 else 1,t,2)
        if i%3==0:
            b.box(arc_point(R-width*.6,a,6),(20,44,13),1,a,3)
            b.box(arc_point(R-width*.6,a,13),(18,40,2),2,a)
        if i%4==0:
            sector(b,left+.003,left+.014,inner-5,outer+5,-H-5,3,3,1)
        # The separate, projected low lip of the near ring has a clear gap behind it.
        if near:
            sector(b,left,right,outer+5,outer+38,-H-75,-H-53,2 if i in (13,14,15,16,17,18) else 1)
            roof_facet(b,outer+23,a,h*1.94,30,-H-52,7,8 if i in range(12,21) else 2)
            if i%7 in (1,2,3,4):
                sector(b,left+.003,right-.003,outer+3,outer+14,-H-50,-H-16,0,3)
                for j in range(3):
                    t=left+.03+j*.067
                    b.box(arc_point(outer+15,t,-H-34),(5,7,32),1,t)
                sector(b,left,right,outer+10,outer+24,-H-16,-H-9,1)
            if i in (20,21,22):
                sector(b,left+.007,right-.007,outer+8,outer+31,-H-53,-8,1,3)
                face_equipment(b,arc_point(outer+33,a,-H-22),a,64,48)
            if i%2==0:
                b.tube(arc_point(outer-3,a,-H),arc_point(outer+26,a+.026,-H-56),5,2,n=4)
    stations=[(2.85,95,41),(11.12,108,40),(20.9,114,24)] if near else [(8.45,180,75),(1.7,52,44),(12.6,65,41),(23.1,105,49)]
    for ix,(i,span,height) in enumerate(stations):
        a=i*2*pi/28; c=arc_point(R-width*.48,a,0); r=orient(a)
        def unit(x,y,z):return c+r@V(x,y,z)
        b.box(unit(0,0,0),(width+18,span+15,6),2,a,3)
        if not near and ix==0:
            for y in [-span*.32,span*.32]:
                b.cyl(*unit(0,y,38),11,76,2,n=14);b.cyl(*unit(0,y,4),18,8,8)
                b.box(unit(2,y-6,34),(12,7,43),3,a)
                b.cyl(*unit(0,y,-12),20,12,1)
                b.tube(unit(-15,y,0),unit(0,y,61),2.3,3)
            for y in [-span*.48,span*.48]:
                for x in [-width*.45,width*.45]:
                    b.tube(unit(x,y,-47),unit(x,y,0),3,3)
            b.box(unit(0,0,-48),(width+12,span+15,5),2,a)
            b.box(unit(0,0,-29),(width*.62,span*.63,8),1,a)
            b.tube(unit(width*.54,-span*.55,-50),unit(width*.54,span*.55,-50),3,2)
        else:
            b.box(unit(0,0,height/2),(width*.85,span,height),1,a,6)
            for y in [-span*.28,0,span*.28]:
                b.box(unit(-width*.43,y,height*.6),(2,span*.16,height*.5),4,a)
                b.box(unit(width*.43,y,height*.6),(2,span*.16,height*.5),4,a)
            b.box(unit(0,0,height+1),(width*.9,span+3,3),2,a)
    if not near:
        # Front observation bridge projects from the midspan sill, with a broad
        # dark glazing recess, individual panes, and a straight pale return.
        ctr=arc_point(R+11,math.radians(276),-59);r=orient(math.radians(276))
        def obs(x,y,z):return ctr+r@V(x,y,z)
        b.box(obs(0,0,0),(25,110,55),1,math.radians(276),6)
        b.box(obs(14,1,0),(3,99,40),0,math.radians(276),4)
        for y in (-36,-2,33):
            b.box(obs(16,y,0),(2,27,32),4,math.radians(276))
        for y in (-51,-19,16,51):
            b.box(obs(18,y,0),(6,5,42),5,math.radians(276))
        for z in [-20,23]:
            b.box(obs(16,0,z),(9,111,5),2,math.radians(276))
        b.box(obs(0,-75,0),(22,28,50),1,math.radians(276),4)
        # Single chord seen behind the port turn. Its near joint steps down
        # onto the edge of the front gallery.
        a=arc_point(560,math.radians(178),-13);c=arc_point(570,math.radians(220),-18)
        b.tube(a,c,7,5,n=5);b.tube(a-V(0,0,11),c-V(0,0,11),4,3,n=4)
        b.box(c,(29,20,30),1,math.radians(25),3)
        for i in (5,6,7,8,9):
            a=i*2*pi/28
            roof_facet(b,R-45,a,.145,20,4,5,8)
    # Raised rails define the broad glazed fascia facing the camera.
    for i in (18,19,20,21,22,23):
        a=i*2*pi/28;l=a-pi/28+.003;r=a+pi/28-.003
        H=(49+19*max(0,-sin(a))) if near else (61+25*max(0,-sin(a)))
        sector(b,l,r,R+1,R+6,-H+3,-H+10,2)
        sector(b,l,r,R+1,R+6,-14,-8,2)
        for j in (0,1,2):
            t=l+j*.073
            b.box(arc_point(R+2,t,-H*.50),(7,5,H*.72),2,t)
    return b.output()

def port_berth(b):
    # The fork is close to the camera, its rails sit ahead of the inclined web;
    # the bronze damper occupies the pocket behind the outer cheek.
    traces=json.loads((SHOT/'rings_lines.json').read_text())['frames']['2805']['lines']
    loc,rot,scale=pose(2805,649,436,182,.57,0)
    def pt(point,d):
        return (rot.inverted()@(to_world(2805,*point,d)-loc))/scale[0]
    def plate(points,z,thick,face,side):
        if points[0]==points[-1]:points=points[:-1]
        n=len(points);front=[pt(p,z) for p in points];back=[pt(p,z+thick) for p in points]
        winding=sum(a[0]*k[1]-k[0]*a[1] for a,k in zip(points,points[1:]+points[:1]))
        order=list(range(n))
        if winding>0:order.reverse()
        b.insert(front,[order],face)
        b.insert(front+back,[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]+[tuple(n+i for i in order[::-1])],side)
    def rib(path,z,r,mat):
        for a,k in zip(path,path[1:]):b.tube(pt(a,z),pt(k,z),r,mat,n=5)
    plate([(140,518),(153,460),(187,417),(218,413),(231,439),(212,469),(178,529),(158,547)],181.0,2.4,0,3)
    plate(traces['chain.port_berth_chine']['pts'],178.7,2.2,1,3)
    plate([(150,510),(166,462),(179,449),(193,448),(175,496),(158,522)],178.54,.34,3,0)
    plate([(138,514),(144,488),(155,485),(150,504)],178.41,.22,2,3)
    plate([(147,500),(155,475),(162,465),(158,486)],178.3,.15,6,1)
    plate(traces['chain.port_berth_fork']['pts'],179.0,1.2,2,1)
    plate([(161,393),(167,392),(207,411),(214,418),(203,421),(174,406)],179.7,.8,2,3)
    plate([(162,397),(167,395),(181,401),(178,404)],179.50,.2,5,3)
    rib([(132,527),(149,539),(156,540),(159,535)],178.2,2.1,2)
    rib([(136,533),(150,544),(157,546)],178.65,1.6,5)
    rib([(155,517),(163,491),(175,458),(191,434)],178.3,2.0,1)
    a,z=pt((167,515),181),pt((207,461),182)
    b.tube(a,z,8,3,10,n=12);b.tube(a.lerp(z,.27),a.lerp(z,.77),9.3,6,n=12)
    for frac in (.08,.19,.69,.79,.88):
        b.tube(a.lerp(z,frac),a.lerp(z,frac+.025),10,2,n=12)
    plate(traces['chain.port_saddle']['pts'],183,1.7,1,3)
    plate([(334,446),(370,428),(386,420),(389,424),(338,452)],182.85,.2,3,0)
    rib([(322,453),(331,456),(393,424),(397,426)],182.61,2.2,5)
    plate([(342,442),(364,428),(390,410),(403,411),(400,416),(363,434)],182.6,.35,2,1)
    for pos in [(144,520),(154,500),(190,432),(207,418),(332,453),(394,419)]:
        b.tube(pt(pos,178.1 if pos[0]<230 else 182.4),pt(pos,178.18 if pos[0]<230 else 182.5),2.6,3,n=6)
    plate([(316,465),(346,452),(380,443),(432,449),(450,459),(448,468),(402,460),(360,473),(324,484)],185.1,1.5,0,3)
    rib([(329,467),(364,454),(387,451),(427,455),(447,463)],184.8,2,1)

def opening_chain():
    b=Fabrication('Opening bearing and angled loading quays')
    # Open central crown and depressed octagonal bore.
    for i in range(8):
        a=i*pi/4; p0=arc_point(58,a,0);p1=arc_point(58,a+pi/4,0)
        b.tube(p0,p1,12,1,n=4)
        b.tube((p0.x,p0.y,-118),p0,5,3,n=4)
    b.cyl(0,0,-17,64,27,0,n=12);b.cyl(0,0,-102,59,140,1,n=20)
    for half in [-1,1]:
        b.box((0,half*55,0),(128,22,12),1,bevel=3)
        b.box((half*55,0,0),(20,93,12),1,bevel=3)
    b.box((60,10,27),(12,17,50),3)
    b.box((69,3,43),(5,18,60),2)
    for side in [-1,1]:
        for i in range(8):
            x=side*(81+49*i);y=-.29*(i*i)*9
            z=-48-.16*(abs(x)-80)
            if side<0:
                y+=95*cos(i*.30); z+=32*sin(i*.45)
            b.box((x,y-10,z-10),(49,12,17),3,-side*.07*i,3)
            b.box((x,y,z),(53,27,19),1 if i%3 else 2,-side*.07*i,4)
            b.box((x,y,z+10),(29,17,3),2)
            b.tube((x-18,y-18,z-13),(x+18,y-18,z-13),2,3)
        x=460 if side==1 else -334; y=-93 if side==1 else 65
        b.box((x,y,-19),(132,102,18),1,side*.18,10)
        b.cyl(x,y,46,25,123,1,n=12);b.cyl(x,y,105,21,8,2,n=12)
        b.cyl(x,y,-7,34,10,3)
        for level in [1,13,98]:b.cyl(x,y,level,26,4,2)
        for i in range(8):
            a=i*pi/4
            b.tube((x+24*cos(a),y+24*sin(a),0),(x+24*cos(a),y+24*sin(a),101),1.7,2,n=5)
        for k in [-1,1]:
            b.box((x+k*54,y,0),(8,116,12),2,bevel=2)
            b.tube((x+k*55,y-42,5),(x+k*55,y+39,17),2,2)
        for k in range(5):
            b.box((x+(k-2)*22,y-45,-7),(16,7,4),2)
    port_berth(b)
    return b.output()

def cable_carriage(name,wide):
    b=Fabrication('Cable guide '+name); W=240 if wide else 100;D=W*.48;H=W*.18
    for i in [-1,1]:
        b.box((0,i*D*.39,0),(W,D*.20,H),1,bevel=5)
        b.box((i*W*.44,0,2),(W*.14,D,H+6),2,bevel=5)
        b.box((i*W*.44,0,7),(W*.07,D*.5,H+2),0,bevel=4)
        for j in [-1,1]:
            x=i*W*.44;y=j*D*.36
            b.cyl(x,y,1,W*.066,H*1.4,3);b.cyl(x,y,H*.74,W*.05,2.5,2)
            b.cyl(x,y,H*.75+1,W*.029,2.2,0)
            b.box((x-W*.055,y,H*.6),(W*.026,W*.10,7),2)
    for k in range(8):
        x=W*(k-3.5)/11
        b.box((x,-D*.51,0),(W*.04,1,H*.45),0 if k%3 else 3)
        if k%3==0:b.box((x,D*.4,H*.55),(W*.075,D*.18,5),2)
    b.box((0,D*.08,0),(W*.18,D*.68,H*.6),0)
    for k in (-1,1):
        b.box((k*W*.23,D*.42,H*.59),(W*.19,D*.35,H*.28),2,bevel=3)
        b.box((k*W*.32,-D*.41,H*.67),(W*.16,D*.18,H*.35),1,bevel=3)
        b.tube((k*W*.25,0,H*.28),(k*W*.34,-D*.32,H*.8),.024*W,5)
        b.tube((k*W*.48,-D*.46,H*.54),(k*W*.4,D*.40,H*.75),.018*W,8,n=5)
    b.box((-.06*W,0,H*.01),(W*.4,D*.65,H*.18),3,bevel=2)
    return b.output()
def pod_shell(b,cross_sections,mat):
    # Straight-sided loft along X. Each section has chamfered shoulders and four
    # main plates; the section profile controls the silhouette in elevation.
    vs=[]
    for x,y,z,w,h,ch in cross_sections:
        vs.extend(V(x,y+u,z+v) for u,v in [
            (-w,-h+ch),(-w+ch,-h),(w-ch,-h),(w,-h+ch),
            (w,h-ch),(w-ch,h),(-w+ch,h),(-w,h-ch)])
    n=len(vs); faces=[tuple(range(7,-1,-1)),tuple(range(n-8,n))]
    for i in range(0,n-8,8):
        faces.extend((i+j,i+(j+1)%8,i+8+(j+1)%8,i+8+j) for j in range(8))
    b.insert(vs,faces,mat)

def tiered_fairings(b,z):
    # Raked top and bottom profiles carry through the drum head on both sides.
    for side in (-1,1):
        for idx,(lo,hi,taper,reach) in enumerate([(-57,-25,6,193),(-23,10,9,202),(13,51,13,197)]):
            v=(lo+hi)/2;h=(hi-lo)/2
            shapes=[(76,0,z+v,65,h+6,6),(115,2,z+v,58,h+4,4),
                    (reach-22,4,z+v+(2 if idx==0 else -5),48,h-1,4),
                    (reach,6,z+v+(3 if idx==0 else -taper),36,h-4,3)]
            shape=[(side*x,y,k,w,d,ch) for x,y,k,w,d,ch in shapes]
            pod_shell(b,shape if side==1 else shape[::-1],1 if idx==1 else 3)
            for k in range(3):
                x=side*(102+27*k)
                b.box((x,-51+k*2,z+v-2),(20,6,12 if idx==2 else 8),0,bevel=2.5)
                b.box((x,-54+k*2,z+v+5),(23,4,3),1)
            b.tube((side*83,-61,z+hi+4),(side*(reach-18),-42,z+hi-5),2,2,n=5)
            b.tube((side*(reach-18),-42,z+hi-5),(side*reach,-28,z+hi-taper),2,2,n=5)
        b.box((side*90,-18,z+6),(26,86,119),1,bevel=8)
        for x in (105,147,183):
            b.box((side*x,-28,z+47-(x-100)*.15),(18,29,4),1,bevel=3)

def axial_can(b,z,r,h,wing=False):
    b.cyl(0,0,z,r*.91,h,0,n=18)
    for k in range(16):
        a=(k+.1)*2*pi/16
        sector(b,a-.178,a+.178,r*.83,r,z-h*.34,z+h*.34,1 if k%5 else 3,2)
        if wing:
            sector(b,a-.164,a+.164,r,r+3,z-9,z+8,3,2)
        elif z==-287:
            if k%3==0:
                sector(b,a-.098,a+.101,r,r+1,z-h*.233,z+h*.238,3,2)
                b.box(arc_point(r+2,a,z),(3,4,h*.4),0,a)
            else:
                sector(b,a-.168,a+.164,r,r+1,z-h*.277,z+h*.269,1,2)
                for az in (-.116,.117):
                    b.tube(arc_point(r+2,a+az,z-h*.28),arc_point(r+2,a+az,z+h*.28),1.8,3,n=5)
        else:
            sector(b,a-.086,a+.081,r,r+1,z-h*.25,z+h*.24,0,1)
            b.box(arc_point(r+1,a,z),(3,5,h*.43),3,a)
        if k%2==0:
            face_equipment(b,arc_point(r+1,a,z+h*.07),a,r*.30,h*.42)
        else:
            b.tube(arc_point(r+1,a-.07,z-h*.29),arc_point(r+1,a+.06,z+h*.29),2.5,2,n=6)
        roof_facet(b,r*.88,a,.27,r*.14,z+h*.48,4,5 if k%4==0 else 2)
    for side in [-1,1]:
        b.cyl(0,0,z+side*h*.35,r*1.02,8,3,n=32)
        b.cyl(0,0,z+side*h*.425,r*.94,h*.14,1,n=24)
        for j in range(48):
            a=(j+.5)*2*pi/48
            b.box(arc_point(r*.941,a,z+side*h*.425),(3,2.4,h*.095),3,a)
        if side>0:b.cyl(0,0,z+h*.48,r*.91,h*.14,1,r*.65)
        else:b.cyl(0,0,z-h*.48,r*.65,h*.14,1,r*.91)
    if wing:tiered_fairings(b,z)
def carrier(b,z,s):
    # A thin open truss above and below the row of wedge-sided logistics cells.
    for j in range(8):
        x=s*(340+j*53)
        sections=[(x-23,35,z,25,17,6),(x-17,31,z+2,33,27,7),
                  (x+13,30,z+2,32,26,8),(x+24,34,z+1,24,17,5)]
        pod_shell(b,sections,1 if j%3 else 3)
        for at in (-15,14):
            pod_shell(b,[(x+at-2,30,z,34,26,7),(x+at+2,30,z,34,26,7)],3)
        b.box((x,0,z+12),(40,5,7),3)
        b.box((x,-3,z-4),(22,7,22),1 if j%3 else 3,bevel=5)
        b.box((x-13,-4,z-9),(4,8,16),2)
        b.tube((x-19,-2,z+17),(x+13,-6,z+17),2,1,n=5)
        b.box((x-4,-7,z+4),(19,3,5),3)
        b.tube((x-18,-5,z-23),(x-25,0,z+19),2.4,2,n=5)
        b.box((x,20,z+26),(39,48,4),2,bevel=5)
        b.tube((x-27,0,z-29),(x+27,0,z-29),4,3,n=5)
        b.tube((x-26,0,z-29),(x+23,0,z-49),2.5,1,n=4)
        b.tube((x-27,0,z-49),(x+27,0,z-49),3,2,n=4)
    b.box((s*260,36,z+62),(240,40,17),3,bevel=5)
    b.box((s*342,30,z+23),(16,46,73),1)
    b.tube((s*290,-4,z-28),(s*330,-6,z-47),3,2,n=5)
    b.tube((s*290,-4,z-28),(s*290,38,z+10),3,1)
    b.cyl(s*313,30,z+61,25,19,3,n=12)
    for ix in range(6):
        x=s*(345+40*ix)
        b.tube((x,8,z+50),(x+s*36,8,z+64),2,2,n=4)
        b.tube((x,9,z+64),(x+s*36,9,z+50),2,1,n=4)
        b.tube((x,8,z+64),(x+s*40,8,z+64),2,3,n=4)
def axis_stack():
    b=Fabrication('Stack of coupling drums, yoke and carrier bridge')
    for level in [0,303,606]:
        axial_can(b,level,89,186,True)
        b.cyl(0,0,level+148,22,101,1,n=14)
        for j in range(5):
            a=2*pi*j/5+.3
            b.tube(arc_point(58,a,level+104),arc_point(23,a+.35,level+163),3,3)
    axial_can(b,-287,88,187)
    b.cyl(0,0,-149,22,101,3,n=14)
    for j in range(5):
        a=j*2*pi/5+.4
        b.tube(arc_point(55,a,-101),arc_point(23,a+.5,-128),3,3)
        b.tube(arc_point(23,a+.5,-151),arc_point(56,a-.4,-188),2,2)
    b.cyl(0,0,-194,62,9,3,n=18)
    b.cyl(0,0,-411,22,62,3,n=16)
    # Lower stage skeleton, with through gaps between diagonal braces.
    for i in range(8):
        a=i*pi/4
        b.tube(arc_point(32,a,-440),arc_point(112,a,-600),8,3,n=5)
        b.tube(arc_point(106,a,-602),arc_point(106,a,-765),9,1,n=5)
        b.box(arc_point(107,a,-605),(26,37,28),1,a,4)
    b.cyl(0,0,-665,78,165,0,n=12)
    for i in range(8):
        a=i*pi/4
        b.box(arc_point(81,a,-675),(8,44,110),1,a,5)
        b.box(arc_point(86,a,-666),(3,28,65),0,a)
    b.cyl(0,0,-774,89,23,3,n=12)
    axial_can(b,-879,103,204)
    for i in range(16):
        a=i*pi/8
        b.tube(arc_point(104,a,-884),arc_point(86,a+.04,-975),4,3,n=5)
    for s in [-1,1]:
        carrier(b,-645,s);carrier(b,-207,s)
        b.box((s*188,38,-637),(190,60,27),3,s*.02,6)
    # Mast is behind the starboard arm. It breaks up the void beside the canister.
    for x in [157,211]:
        for y in [70,127]:b.tube((x,y,-740),(x,y,-160),5,2,n=4)
    for z in range(-730,-165,60):
        b.tube((157,72,z),(210,72,z+58),2.5,3,n=4)
        b.tube((210,73,z),(157,73,z+58),2,3,n=4)
        b.box((184,95,z),(62,66,6),3)
    return b.output()

def interp(frame,values):
    if frame<=values[0][0]:return list(values[0][1:])
    for a,b in zip(values,values[1:]):
        if frame<=b[0]:
            w=(frame-a[0])/(b[0]-a[0]);return [x+(y-x)*w for x,y in zip(a[1:],b[1:])]
    return list(values[-1][1:])
# Each observation is (frame, top of rear rim, top of front rim).
FAR=[(2827,-300,-153),(2829,-258,-96),(2831,-190,-68),(2833,-137,17),(2835,-69,122),(2837,2,175),(2839,59,277),(2841,104,346),(2843,150,419),(2845,224,516),(2847,257,565),(2849,319,661),(2851,366,737),(2853,414,818),(2855,480,904),(2857,518,970),(2860,614,1100)]
NEAR=[(2847,-287,-220),(2849,-187,-121),(2851,-85,-31),(2853,-12,57),(2855,63,139),(2857,98,205),(2859,165,298),(2861,215,369),(2863,267,449),(2865,331,520),(2867,378,594),(2869,430,684),(2871,493,784),(2873,557,870),(2876,627,990)]
STACK=[(2849,645,-1310),(2853,648,-1100),(2857,650,-909),(2861,647,-735),(2865,650,-603),(2869,649,-462),(2873,641,-331),(2875,641,-257),(2877,641,-209),(2881,640,-122),(2885,641,9),(2889,640,145),(2893,637,254),(2897,635,376),(2901,631,499),(2905,628,630),(2909,622,735),(2913,618,900),(2917,609,1000),(2922,598,1212),(2927,580,1460)]
# Solved-camera convention: local X = image right, Y = forward, Z = image up.
BASIS=Matrix(((1,0,0),(0,0,1),(0,-1,0)))
def camera_pose(f):
    k=KEYS[f]
    return Vector(k['loc']),Euler(tuple(math.radians(v) for v in k['rot']),'XYZ').to_matrix()
def to_world(f,x,y,d):
    pos,R=camera_pose(f);return pos+R@V((x-640)*d/FOCAL,(282-y)*d/FOCAL,-d)
def pose(f,x,y,d,inc,yaw,pitch_scale=1):
    _,R=camera_pose(f)
    M=R@BASIS@Matrix.Rotation(inc,3,'X')@orient(yaw)
    return to_world(f,x,y,d),M.to_quaternion(),(d/FOCAL*pitch_scale,)*3
def ring_pose(f,near):
    far,front=interp(f,NEAR if near else FAR)
    midx=643 if near else 642
    # Perspective makes the near rim larger than the rear rim. Solve the tilt and
    # centre offset from their two projected heights at this frame.
    rho=610/FOCAL; c=1.
    for _ in range(3):
        rel=(front-far-rho*c*(front+far-564))/(2*610)
        inc=math.asin(max(-.9,min(.9,rel)));c=cos(inc)
    midy=(front+far-rho*c*(front-far))*.5
    d=SURVEY['near_rear']['depth'] if near else .5*(SURVEY['front_deck']['depth']+SURVEY['rear_deck']['depth'])
    spin=math.radians((f-(2861 if near else 2841))*(-1.25 if near else -1.35))
    return pose(f,midx,midy,d,inc,spin)
def animate(obj,start,stop,calc):
    prior=None
    for f in range(start,stop+1):
        loc,q,scale=calc(f)
        if prior and q.dot(prior)<0:q.negate()
        prior=q.copy();obj.rotation_mode='QUATERNION';obj.location=loc;obj.rotation_quaternion=q;obj.scale=scale
        for prop in ['location','rotation_quaternion','scale']:obj.keyframe_insert(data_path=prop,frame=f)
    # The neutral asset turntable evaluates frame one. Show the measured rest pose
    # of each assembly there, outside the timed shot visibility intervals.
    rest=min(max({'Outer segmented gallery':2841,'Inner transfer ring':2861,
                  'Stack of coupling drums, yoke and carrier bridge':2889,
                  'Opening bearing and angled loading quays':2805}.get(obj.name,(start+stop)//2),start),stop)
    obj.location,obj.rotation_quaternion,obj.scale=calc(rest)
    for prop in ['location','rotation_quaternion','scale']:obj.keyframe_insert(data_path=prop,frame=1)
    for f,val in [(1,False),(2804,True),(start,False),(stop+1,True)]:
        obj.hide_render=val;obj.keyframe_insert(data_path='hide_render',frame=f)
    act=obj.animation_data.action
    for fc in act.fcurves:
        if fc.data_path!='hide_render':
            for k in fc.keyframe_points:k.interpolation='LINEAR'
    obj['survey_interval']=f'{start}-{stop}'
def mesh_anchor(name,f,p,mesh,calc,depth):
    # Select a physical mesh vertex on the named feature. The centre of a bore
    # and the centre of a guide shoe are explicit datums on their respective parts.
    loc,q,scale=calc(f); pos,camera_rotation=camera_pose(f)
    if name in ('chain.bore','clamp.small'):
        local=V(0,0,0)
    else:
        feature={
            'chain.tank_cap':lambda v:v.x>380 and v.z>98,
            'far.pylon_top':lambda v:v.y>450 and v.z>71,
            'far.sill':lambda v:v.y<-560 and v.z<-72,
            'far.port_turn':lambda v:v.x<-560 and -8<=v.z<=3,
            'near.port_control':lambda v:v.x<-250 and v.y>160 and v.z>30,
            'near.outer_lip':lambda v:v.y<-470 and v.z<-100,
            'stack.lower_shoulder':lambda v:-808<v.z<-757 and v.x<-28,
            'stack.upper_crown':lambda v:89<=v.z<=110,
            'stack.upper_port':lambda v:v.x<-160 and 12<=v.z<=63,
            'stack.can_band':lambda v:-245<=v.z<=-205 and v.x<-50,
            'stack.port_carrier':lambda v:v.x<-301 and -203<v.z<-163,
        }[name]
        def error(v):
            cp=camera_rotation.transposed()@(loc+q@(v*scale[0])-pos)
            return (640-FOCAL*cp.x/cp.z-p[0])**2+(282+FOCAL*cp.y/cp.z-p[1])**2
        local=min((v.co.copy() for v in mesh.data.vertices if feature(v.co)),key=error)
    ob=bpy.data.objects.new('anchor:'+name,None);bpy.context.scene.collection.objects.link(ob)
    ob.parent=mesh;ob.location=local;ob.empty_display_size=2;ob['trace_surface']=mesh.name

def build():
    global MAT,KEYS,SURVEY
    SURVEY=json.loads((Path(__file__).parent/'ring_triangulation.json').read_text())
    MAT=palette();KEYS={k['f']:k for k in json.loads((SHOT/'cam_dense.json').read_text())}
    traces=json.loads((SHOT/'rings_lines.json').read_text())['frames']
    tracks=json.loads((SHOT/'clamp_tracks.json').read_text())
    chain_path=[(2805,649,436),(2807,648,464),(2809,645,509),(2811,648,551),(2813,647,604),(2818,646,727),(2823,648,888)]
    maps={}
    def section(key,mesh,start,stop,calc):
        maps[key]=(mesh,calc);animate(mesh,start,stop,calc)
    section('chain',opening_chain(),2805,2823,lambda f:pose(f,*interp(f,chain_path),182,.57,math.radians((f-2805)*.95)))
    for near,key in [(False,'far'),(True,'near')]:
        a=NEAR if near else FAR
        section(key,gallery_ring(near),a[0][0],a[-1][0],lambda f,n=near:ring_pose(f,n))
    section('stack',axis_stack(),2849,2927,lambda f:pose(f,*interp(f,STACK),SURVEY['crown']['depth'],.065,math.radians((f-2889)*.18)))
    for name,path in tracks.items():
        depth={'Small':SURVEY['small_clamp']['depth'],'Cross':55,'High':210,'Top':88}[name]
        calc=lambda f,track=path,n=name,d=depth:pose(f,*track[str(f)],d,.32+max(0,2860-f)*.004,math.radians((f-2850)*.24+(-7 if n=='Cross' else 6)))
        section(name,cable_carriage(name,name=='Cross'),min(map(int,path)),max(map(int,path)),calc)
    depths={'chain.bore':182,'chain.tank_cap':180,'clamp.small':318,'far.pylon_top':404,'far.sill':303,
            'far.port_turn':362,'near.port_control':80.2,'near.outer_lip':66,'stack.lower_shoulder':90.4,
            'stack.upper_crown':92.9,'stack.upper_port':93.5,'stack.can_band':92,'stack.port_carrier':94.2}
    for f,row in traces.items():
        for name,p in row['anchors'].items():
            group=name.split('.')[0]
            mesh,calc=maps['Small' if group=='clamp' else group]
            mesh_anchor(name,int(f),p,mesh,calc,depths[name])
    bpy.context.scene.frame_set(2841)
    return [obj for obj,_ in maps.values()]
