"""Blender 4.5. Build in body-width units, then place at the accepted CAD pivot."""
import json
import math
import os
import sys
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "notes/nose3/N1C"
CAD = json.loads((ROOT/"cad_bg/features.json").read_text(encoding="utf-8"))
W = 2 * CAD["half_width"]["body_colour"]
FOLD = CAD["interfaces"]["fold"]
PIVOT = next(j for j in CAD["joints"] if j["id"]=="foot_fold")
L = 1.68
PIN_S, PIN_Z = .628, .414
SEAM = .0022
THICK = .015

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
materials = {}
def material(name,colour,rough=.38,metal=0):
    m=bpy.data.materials.new(name); m.diffuse_color=(*colour,1);m.use_nodes=True
    p=m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value=(*colour,1)
    p.inputs["Roughness"].default_value=rough;p.inputs["Metallic"].default_value=metal
    materials[name]=m
for args in [
    ("green",(.075,.396,.060),.26),("grey",(.15,.155,.158),.36),
    ("stripe",(.73,.76,.77),.39),("chassis",(.022,.024,.027),.36),
    ("glass",(.006,.009,.012),.17),("amber",(.70,.238,.033),.23,.22),
    ("window",(.087,.09,.093),.53),("screw",(.10,.105,.11),.31,.62),
    ("clay",(.46,.46,.46),.37)]: material(*args)

def collection(name):
    c=bpy.data.collections.new(name);scene.collection.children.link(c);return c
moving=collection("F • folding nose"); fixed=collection("A • fixed core")
def move_to(obj,c):
    for old in list(obj.users_collection):old.objects.unlink(obj)
    c.objects.link(obj)

def apply(obj,mod):
    bpy.context.view_layer.objects.active=obj
    bpy.ops.object.modifier_apply(modifier=mod.name)

def bevel(obj,r):
    m=obj.modifiers.new("Mould edge radius","BEVEL");m.width=r;m.segments=3
    m.limit_method="ANGLE";m.angle_limit=.40
    m.harden_normals=True
    return obj

class Surface:
    def __init__(self):
        self.verts=[];self.lookup={};self.faces=[];self.styles=[]
    def index(self,p):
        key=tuple(round(v,7) for v in p)
        if key not in self.lookup:
            self.lookup[key]=len(self.verts);self.verts.append(key)
        return self.lookup[key]
    def face(self,ps,mat,region):
        ids=tuple(dict.fromkeys(self.index(p) for p in ps))
        if len(ids)>=3:
            self.faces.append(ids);self.styles.append((mat,region))
    def strip(self,a,b,mat,region):
        for i in range(len(a)-1):
            self.face([a[i],b[i],b[i+1],a[i+1]],mat,region)
    def build(self,name,c=moving,thickness=0):
        mesh=bpy.data.meshes.new(name);mesh.from_pydata(self.verts,[],self.faces);mesh.update()
        ob=bpy.data.objects.new(name,mesh);c.objects.link(ob)
        mats=list(dict.fromkeys(m for m,_ in self.styles))
        for m in mats:mesh.materials.append(materials[m])
        groups={}
        for f,(mat,reg) in zip(mesh.polygons,self.styles):
            f.material_index=mats.index(mat);f.use_smooth=True
            for edge in f.edge_keys: groups.setdefault(edge,set()).add(reg)
        for e in mesh.edges:e.use_edge_sharp=len(groups[e.key])>1
        bm=bmesh.new();bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
        if thickness:
            # On an open sheet choose the normals of the roof (+Z) and side (outward).
            high=max(bm.faces,key=lambda f:abs(f.normal.z)*f.calc_area())
            if high.normal.z<0:bmesh.ops.reverse_faces(bm,faces=bm.faces)
        bm.to_mesh(mesh);bm.free()
        if thickness:
            m=ob.modifiers.new("Inner mould wall","SOLIDIFY");m.thickness=thickness
            m.offset=-1;m.use_even_offset=True;apply(ob,m)
        return ob

def interp(points,t):
    """Shape-preserving cubic section interpolation, with horizontal extrema."""
    if t<=points[0][0]:return points[0][1]
    if t>=points[-1][0]:return points[-1][1]
    def slope(i):
        def sec(j):return (points[j+1][1]-points[j][1])/(points[j+1][0]-points[j][0])
        if i==0:return sec(0)
        if i==len(points)-1:return sec(i-1)
        a,b=sec(i-1),sec(i)
        return 0 if a*b<=0 else 2*a*b/(a+b)
    for i,((x,a),(xx,b)) in enumerate(zip(points,points[1:])):
        if x<=t<=xx:
            v=(t-x)/(xx-x); w=xx-x
            return (1+2*v)*(1-v)**2*a+v*(1-v)**2*w*slope(i)+v*v*(3-2*v)*b+v*v*(v-1)*w*slope(i+1)

def seq(a,b,n):return [a+(b-a)*i/n for i in range(n+1)]
# Each column describes a different physical boundary, in fractions of body width.
PROFILE=[(0,.215),(.022,.265),(.18,.389),(.33,.501),(.43,.579),(.58,.713),
         (.66,.771),(.72,.777),(.77,.755),(.815,.678),(.85,.531),(.865,.417),
         (.875,.397),(.95,.351),(.99,.305)]
WIDTH=[(0,.258),(.023,.31),(.09,.367),(.18,.40),(.37,.447),(.63,.49),(.84,.496),(.99,.49)]
CHINE=[(0,.193),(.04,.219),(.18,.264),(.33,.311),(.425,.347),(.61,.399),
       (.643,.404),(.657,.388),(.67,.286),(.68,.251),(.99,.251)]
BOW=[(0,.038),(.065,.006),(.18,-.029),(.33,.066),(.393,.077),(.425,.085),(.60,.017),(.647,0),(.99,0)]
SILL=[(0,.195),(.08,.225),(.24,.269),(.43,.291),(.68,.278),(.99,.268)]
# Relation (m17 vs n03): seen from the top the doors are hidden, so the side wall stays upright to just above
# the door tops and only then rolls over into the top; ahead of the doors the old line is kept.
SHOULDER=[(0,.201),(.12,.242),(.21,.271),(.33,.350),(.48,.474),(.56,.585),(.60,.692),(.77,.692),(.84,.55),(.874,.40),(.99,.291)]
def sill(s):return interp(SILL,s)
def wide(s):return interp(WIDTH,s)
def ridge(s):return interp(CHINE,s)
def roof(s):return interp(PROFILE,s)
def bow(s):return interp(BOW,s)
def deck(s,q,side,lift=0):
    x=L*(s+bow(s)*q*q)
    y=side*(SEAM+(ridge(s)-SEAM)*q)
    # The U's wings turn aft into the rising roof.
    h=roof(s+bow(s)*q*q)-.022*q*q
    # The foremost mould edge turns down across the full width into a single lip.
    nose_blend=max(0,1-s/.052)**2
    h=h*(1-nose_blend)+(.217+.011*q*q)*nose_blend
    return (x,y,h+lift)
# Named features the relations refer to (fractions of body width, s from the tip).
DOOR_S=(.634,.727); DOOR_HALF=.034; WINDOW_Z=(.497,.628)
FWD_HOLE=(.219,.277,.071)
def boundary_z(s):
    level=(WINDOW_Z[0]+WINDOW_Z[1])/2
    turn=DOOR_S[0]-DOOR_HALF
    hole_top=FWD_HOLE[1]+FWD_HOLE[2]+.008
    return interp([(0,.25),(FWD_HOLE[0],hole_top),(turn-.07,level-.035),(turn,level),(.99,level)],s)
def rail_ring(s,side,lift=0):
    a=deck(s,1,side,lift)
    sh=interp(SHOULDER,s)
    # Beyond the visor the cheek has a broad, gently crowned shoulder.
    spread=max(0,min(1,(s-.64)/.045))
    x=L*(s+bow(s)); y=wide(s); z=sill(s)
    # Rear sidewall follows the pivot arc; the raised cheek ends inboard, ahead of the low heel.
    rear_mix=max(0,min(1,(s-.735)/.125))
    ax=a[0]-L*.082*rear_mix
    az=a[2]+.085*rear_mix*max(0,min(1,(.925-s)/.12))
    a=(ax,a[1],az)
    # Relation (n03, m02, n02): over the doors the upper body is a round back - it leaves the top almost level,
    # rolls over, and is near vertical where it meets the shoulder - so the band above the door tops still faces
    # sideways and carries the lintel. Forward of the doors it blends back to the plain chamfer.
    wround=max(0,min(1,(s-.47)/.13))
    def fy(f):return (1-wround)*f+wround*math.sin(math.pi/2*f)
    def fz(f):return (1-wround)*f+wround*(1-math.cos(math.pi/2*f))
    def cant(f):
        return (ax+(x-ax)*f,side*(ridge(s)+(y-ridge(s))*fy(f)),
                az+(sh-az)*fz(f)+.038*spread*math.sin(math.pi*f))
    def f_at(t):
        lo,hi=0.,1.
        for _ in range(30):
            mid_=(lo+hi)/2
            if fz(mid_)<t:lo=mid_
            else:hi=mid_
        return (lo+hi)/2
    # Painted green shoulder narrows to the chine as it approaches the front hole.
    # Relation (n03, n02, m02): the green/grey edge runs level with the middle of the door windows from the
    # rear edge to the front jamb of the forward door, then turns down and reaches the top of the forward hole,
    # and goes on down to the tip.
    paint_z=boundary_z(x/L)
    division=f_at(max(0,min(1,(az-paint_z)/max(.006,az-sh))))
    if s<=.20:division=0
    middle=.49+.11*spread
    stripe=max(0,min(1,(s-.365)/.39))
    low=min(sh-.002,z+.006+.075*(1-stripe)**2)
    high=min(sh-.001,low+.076*stripe)
    if s<.365:low=high=z+.002
    # Where the paint line runs on the upright wall it gets its own vertex; elsewhere that vertex coincides with
    # a neighbour, so the duplicate faces are merged away instead of leaving slivers.
    if paint_z>=sh-.01 or s<=.20: wall=cant(1)
    elif paint_z<=high+.01: wall=(x,side*(y+.002),high)
    else: wall=(x,side*y,paint_z)
    return [a,cant(min(middle,division)),cant(middle),cant(max(middle,division)),cant(1),wall,
            (x,side*(y+.002),high),(x,side*(y+.002),low),(x,side*y,z)]

def make_tip(side):
    """Closed half of the tip, with a return across the lip and a solid back at the joint."""
    surf=Surface();last=None;last_floor=None
    for s in seq(0,.177,22):
        row=[deck(s,q,side) for q in seq(0,1,20)]
        ridge_pt=row[-1];edge_y=wide(s)
        for t in seq(0,1,8)[1:]:
            end_roll=.018*max(0,1-s/.10)**2*t*t
            z=ridge_pt[2]*(1-t)+interp(SHOULDER,s)*t
            row.append((ridge_pt[0]+L*end_roll,side*(ridge(s)+(edge_y-ridge(s))*t),z))
        floor=[(x+.001,y,sill(s)-.001) for x,y,z in row]
        if last:
            for j in range(len(row)-1):
                mat="green" if j<20 else "grey"
                surf.face([last[j],row[j],row[j+1],last[j+1]],mat,mat)
                surf.face([last_floor[j],last_floor[j+1],floor[j+1],floor[j]],"grey","underside")
            for k,mat in [(0,"green"),(-1,"grey")]:
                surf.face([last[k],last_floor[k],floor[k],row[k]],mat,"edge")
        else:
            for j in range(len(row)-1):
                surf.face([row[j],row[j+1],floor[j+1],floor[j]],"green" if j<20 else "grey","lip")
        last=row;last_floor=floor
    for j in range(len(last)-1):
        surf.face([last[j],last[j+1],floor[j+1],floor[j]],"green" if j<20 else "grey","joint")
    return surf.build("Tip."+("R" if side>0 else "L"))

def make_shell(side):
    sheet=Surface(); suffix="R" if side>0 else "L"
    previous=None; prevdeck=None
    blocks=[
        (.181,.326,0,True),(.326,.335,.014,True),(.335,.385,.014,True),
        (.385,.392,.014,True),(.392,.425,.026,True),
        (.425,.645,.026,False),(.645,.683,.014,False),(.683,.99,0,False)]
    for a,b,lift,covered in blocks:
        for s in seq(a,b,max(3,round((b-a)*92))):
            # The ledges die away across the flank and round into the cheeks.
            factor=1 if s<=.425 else max(0,1-(s-.425)/.10)
            row=rail_ring(s,side,lift*factor)
            # Carry the lens boundaries through the lamp station. The window between them forms the seat.
            u=max(0,min(1,(s-.335)/.050));left=.43+.025*u;right=.92+.025*u
            qs=seq(0,left,9)[:-1]+seq(left,right,10)[:-1]+seq(right,1,3)
            mid=[deck(s,q,side,lift*factor) for q in qs] if covered else None
            if previous:
                if not covered and prevdeck:
                    seat=[(x+.003,y,z-.064) for x,y,z in prevdeck]
                    sheet.strip(prevdeck,seat,"green","visor well")
                if not covered and prevdeck is None:
                    def inner(p):
                        at=p[0]/L
                        depth=.036+.087*max(0,min(1,(at-.55)/.10))
                        return (p[0],p[1],max(sill(at),p[2]-depth))
                    sheet.face([previous[0],row[0],inner(row[0]),inner(previous[0])],"green","cheek wall")
                upper_wall="green" if boundary_z(row[4][0]/L)<interp(SHOULDER,row[4][0]/L)-.002 and row[4][0]/L>.20 else "grey"
                for j,mat in enumerate(["green","grey","green","grey",upper_wall,"grey","stripe","grey"]):
                    # The division vertex is shared by both colours along the whole flank.
                    sheet.face([previous[j],row[j],row[j+1],previous[j+1]],mat,"flank" if j<4 else "wall")
                if mid is not None and prevdeck is not None:
                    for j in range(len(mid)-1):
                        if a==.335 and 9<=j<19:continue
                        sheet.face([prevdeck[j],mid[j],mid[j+1],prevdeck[j+1]],"green","deck")
            previous=row;prevdeck=mid
    return sheet.build("Shell."+suffix,thickness=THICK)

def cyl(name,loc,r,depth,mat,c=moving):
    bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=r,depth=depth,location=loc,rotation=(math.pi/2,0,0))
    ob=bpy.context.object;ob.name=name;move_to(ob,c);ob.data.materials.append(materials[mat])
    for p in ob.data.polygons:p.use_smooth=len(p.vertices)==4
    return ob

def cut(ob,tool):
    m=ob.modifiers.new("Machine socket","BOOLEAN");m.operation="DIFFERENCE";m.solver="EXACT";m.object=tool
    apply(ob,m)
def bore(ob,x,z,r,inner):
    c=cyl("tool",(x,(inner+.75)/2,z),r,.75-inner,"grey")
    cut(ob,c);bpy.data.objects.remove(c,do_unlink=True)

def visor(side):
    surf=Surface();old=None
    for start,end,rise in [(0,.23,0),(.23,.49,.014),(.49,1,.026)]:
        for u in seq(start,end,8):
            row=[]
            for q in seq(0,1,30):
                # Each band rises to its aft lip then the next band starts higher.
                station=.425+(.644-.425)*u
                xx=station+bow(station)*q*q+.003*(1-u)
                xx+=.022*max(0,1-q/.078)*(1-u)**4-.006*(1-q)*u
                width=ridge(station)-.004
                # Rear lip has a small central peak and a shallow transverse crown.
                z=roof(xx)-.040-.015*q*q+.022*q*q*u+rise
                row.append((L*xx,side*(SEAM+(width-SEAM)*q),z))
            if old:surf.strip(old,row,"glass",f"terrace {start}")
            old=row
    # Seen from behind in m17, the visor has a shallow pitched back with a central peak.
    back=[(x+.018*(1-abs(y)/.40),y,z-.046-.025*abs(y)/.40) for x,y,z in old]
    surf.strip(old,back,"glass","rear bevel")
    return bevel(surf.build("Visor."+("R" if side>0 else "L"),thickness=.014),.0024)

def lens(side):
    surf=Surface();old=None
    for u in seq(0,1,7):
        row=[]
        for v in seq(0,1,12):
            q=.43+.49*v+.025*u
            s=.335+.050*u
            x,y,z=deck(s,q,side,.014)
            row.append((x-.001,y,z+.006))
        if old:surf.strip(old,row,"amber","lens")
        old=row
    return bevel(surf.build("Lens."+("R" if side>0 else "L"),thickness=.012),.002)

def prism_xz(name,outline,y0,y1,mat,c=moving,r=0):
    surf=Surface();a=[(x,y0,z) for x,z in outline];b=[(x,y1,z) for x,z in outline]
    surf.face(a,mat,"end");surf.face(b,mat,"end")
    for i in range(len(a)):
        j=(i+1)%len(a);surf.face([a[i],a[j],b[j],b[i]],mat,i)
    return bevel(surf.build(name,c),r) if r else surf.build(name,c)

def box(name,centre,size,mat,c=moving,r=.005):
    bpy.ops.mesh.primitive_cube_add(size=1,location=centre)
    ob=bpy.context.object;ob.name=name;move_to(ob,c)
    for v in ob.data.vertices:
        for i in range(3):v.co[i]*=size[i]
    ob.data.materials.append(materials[mat]);return bevel(ob,r)

def underframe():
    surf=Surface()
    # The front crossmember spans the whole width. A single boundary branches into the two rails.
    ss=[0,.014,.036,.075,.13,.18,.24,.295,.34,.37,.43,.53,.63,.74,.86,.99]
    for i,(a,b) in enumerate(zip(ss,ss[1:])):
        span=a<.34
        for side in (-1,1):
            def section(s):
                h=sill(s)-.004
                w=wide(s)-.003
                inner=min(w*.81,FOLD["fork_gap"]/(2*W)+.054)
                lower=h-interp([(0,.026),(.08,.077),(.3,.109),(.76,.14),(.99,.143)],s)
                def point(y,z):
                    q=min(1,y/ridge(s))
                    rounding=max(0,1-s/.12)*.009*(1-q*q) if z==lower else 0
                    return (L*(s+bow(s)*q*q+rounding),side*y,z)
                return [point(y,z) for y,z in [(0,h),(inner,h),(w,h),(w,lower),(inner,lower),(0,lower)]]
            p=section(a);q=section(b)
            for j in ([0,1,2,3,4] if span else [1,2,3]):
                surf.face([p[j],p[j+1],q[j+1],q[j]],"chassis",j)
            if not span:surf.face([p[1],p[4],q[4],q[1]],"chassis","fork inner")
            if a==0:surf.face(p,"chassis","nose end")
            if b==.34:surf.face([q[0],q[1],q[4],q[5]],"chassis","fork sill")
            if i==len(ss)-2:surf.face(q[1:5],"chassis","rear end")
    ob=surf.build("Chassis • fork and chin")
    bore(ob,L*.219,.277,.071,.29)
    bevel(ob,.009)
    for side in (-1,1):
        surf=Surface();inner=[];outer=[]
        for s,z in [(.067,.168),(.088,.095),(.085,.026),(.10,-.010),(.31,-.014),(.35,.002),(.402,.137),(.40,.185)]:
            w=wide(s)-.008
            inner.append((L*s,side*(w-.093),z));outer.append((L*s,side*w,z))
        surf.face(inner,"chassis","side");surf.face(outer,"chassis","side")
        for i in range(len(outer)):
            j=(i+1)%len(outer);surf.face([inner[i],inner[j],outer[j],outer[i]],"chassis",i)
        bevel(surf.build("Front skid"),.012)
        a,b=sorted((side*.325,side*.482))
        prism_xz("Rear runner",[(L*.45,.17),(L*.47,.082),(L*.61,.009),(L*.935,.004),(L*.984,.040),(L*.984,.166)],
                 a,b,"chassis",r=.013)
    return ob

def fixed_core():
    hw=FOLD["core_width"]/(2*W)
    profile=[(.35,.21),(.41,.14),(.61,.121),(.73,.16),(.77,.22),(.94,.22),
             (.94,.37),(.82,.49),(.78,.63),(.69,.62),(.65,.50),(.54,.33)]
    prism_xz("A • neck and lower block",[(L*s,z) for s,z in profile],-hw,hw,"green",fixed,.024)
    for i in range(4):
        s=.39+i*.041
        box("A • underside rib",(L*s,0,.159-i*.007),(.019,2*hw-.018,.043),"green",fixed,.006)
    for side in (-1,1):
        cyl("A • roller wheel",(L*.81,side*.092,.153),.073,.076,"chassis",fixed)
    # Transverse barrel with rounded ends on the longitudinal section and short edge collars.
    # Relation (n03, m02): from the side the barrel is hidden by the cheeks, so over its whole length its
    # top stays below the shell's top line, with a margin.
    cx,rx,rz=L*.736,.164,.135
    cz=min(roof(x/L)-.035-rz*math.sqrt(max(0,1-((x-cx)/rx)**2)) for x in seq(cx-rx,cx+rx,40))
    barrel=Surface();last=None
    for q,relief in [(-1,-.013),(-.966,0),(-.84,0),(-.827,-.006),(-.81,0),(-.004,0),
                     (0,-.003),(.004,0),(.81,0),(.827,-.006),(.84,0),(.966,0),(1,-.013)]:
        ring=[(cx+(rx+relief)*math.cos(t),q*hw,cz+(rz+relief)*math.sin(t))
              for t in seq(0,2*math.pi,64)[:-1]]
        if last is None:barrel.face(ring,"green","end")
        else:barrel.strip(last+[last[0]],ring+[ring[0]],"green","barrel")
        last=ring
    barrel.face(last,"green","end");barrel.build("A • transverse barrel",fixed)
    print("N1C barrel centre z",round(cz,3),"(was .629)")
    cyl("A • cross pin",(L*PIN_S,0,PIN_Z),FOLD["pin_r"]/W,FOLD["fork_gap"]/W,"screw",fixed)

def door(side,s):
    # Follow the changing wall width. The two narrow rails share the window's reveal.
    surf=Surface()
    lo,hi=s-.034,s+.034
    rect=[(lo,.275),(hi,.275),(hi,.681),(lo,.681)]
    def pt(s,z,offset):
        # The mould above the shoulder inclines inwards.
        profile=rail_ring(s,side)
        points=sorted([(p[2],abs(p[1])) for p in profile],reverse=True)
        w=wide(s)
        for (z1,y1),(z0,y0) in zip(points,points[1:]):
            if z0<=z<=z1 and z1>z0:w=y0+(y1-y0)*(z-z0)/(z1-z0);break
        return (L*(s+bow(s)),side*(w+offset),z)
    # Four ruled frame strips around the recessed door leaf.
    inner=[(lo+.004,.282),(hi-.004,.282),(hi-.004,.670),(lo+.004,.670)]
    for i in range(4):
        j=(i+1)%4
        for t0,t1 in zip(seq(0,1,12),seq(0,1,12)[1:]):
            def v(a,b,t,off):return pt(a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t,off)
            strip=[v(rect[i],rect[j],t0,.007),v(rect[i],rect[j],t1,.007),
                   v(inner[i],inner[j],t1,.007),v(inner[i],inner[j],t0,.007)]
            surf.face(strip,"green" if strip[0][2]>.565 else "grey","frame")
    surf.build("Door frame",thickness=.005)
    win=Surface()
    for z0,z1 in zip(seq(.497,.628,10),seq(.497,.628,10)[1:]):
        win.face([pt(lo+.014,z0,.002),pt(hi-.014,z0,.002),pt(hi-.014,z1,.002),pt(lo+.014,z1,.002)],"window","pane")
    w=win.build("Door window",thickness=.002)
    # A four-sided raised reveal gives the pane an actual setback.
    frame=Surface()
    outer=[(lo+.010,.493),(hi-.010,.493),(hi-.010,.633),(lo+.010,.633)]
    inner=[(lo+.014,.497),(hi-.014,.497),(hi-.014,.628),(lo+.014,.628)]
    for i in range(4):
        j=(i+1)%4
        for t0,t1 in zip(seq(0,1,10),seq(0,1,10)[1:]):
            def point(r,t,off):return pt(r[i][0]*(1-t)+r[j][0]*t,r[i][1]*(1-t)+r[j][1]*t,off)
            frame.face([point(outer,t0,.006),point(outer,t1,.006),point(inner,t1,.003),point(inner,t0,.003)],"grey","reveal")
    frame.build("Window reveal",thickness=.003)

def wall_point(s,z,side,offset):
    """A point on the flank at station s and height z, pushed out by offset (as door() does)."""
    profile=rail_ring(s,side)
    points=sorted([(p[2],abs(p[1])) for p in profile],reverse=True)
    w=wide(s)
    for (z1,y1),(z0,y0) in zip(points,points[1:]):
        if z0<=z<=z1 and z1>z0:w=y0+(y1-y0)*(z-z0)/(z1-z0);break
    return (L*(s+bow(s)),side*(w+offset),z)

def lintel(side):
    # Relation (n03, m02): a long raised plate sits above both doors on the round back, from just inside the
    # rear door's rear jamb to the forward door's front jamb, level, under the top line.
    s0=DOOR_S[0]-DOOR_HALF+.012; s1=DOOR_S[1]+DOOR_HALF-.004
    z0,z1=.700,.728
    sheet=Surface()
    ss=seq(s0,s1,14); zz=seq(z0,z1,3)
    for a,b in zip(ss,ss[1:]):
        for c,d in zip(zz,zz[1:]):
            sheet.face([wall_point(a,c,side,.012),wall_point(b,c,side,.012),wall_point(b,d,side,.012),wall_point(a,d,side,.012)],"green","lintel")
    bevel(sheet.build("Lintel",thickness=.012),.002)

def door_feet(side):
    # Relation (n03, m02): the door jambs run on down through the white stripe into the black base; the rear
    # door's lines go deeper than the forward door's, each closed by a short bar.
    for s,depth in [(DOOR_S[1],.62),(DOOR_S[0],.36)]:
        top=sill(s)-.004
        base=top-interp([(0,.026),(.08,.077),(.3,.109),(.76,.14),(.99,.143)],s)
        bottom=top-(top-base)*depth
        for e in (s-DOOR_HALF,s+DOOR_HALF):
            x=L*(e+bow(e)); y=side*(wide(e)-.003+.004)
            box("Door foot line",(x,y,(top+bottom)/2),(.007,.008,top-bottom),"chassis",r=.0015)
        x0=L*(s-DOOR_HALF+bow(s)); x1=L*(s+DOOR_HALF+bow(s)); y=side*(wide(s)-.003+.004)
        box("Door foot bar",((x0+x1)/2,y,bottom+.0035),(x1-x0+.007,.008,.007),"chassis",r=.0015)

def wedge_relief(side):
    # Relation (n03, m02 close-ups): the white wedge ahead of the pivot hole is a slightly raised plate - its upper
    # edge carries a bright lip that runs out to the point, and its lower edge is a dark hairline.
    lip=Surface(); line=Surface(); prev=None
    for s in seq(.37,.60,24):
        r=rail_ring(s,side); x,yh,zh=r[6]; _,yl,zl=r[7]
        out=side*.007
        cur=((x,yh+out,zh-.010),(x,yh+out,zh+.001),(x,yl+side*.003,zl+.003),(x,yl+side*.003,zl-.002))
        if prev:
            lip.face([prev[0],cur[0],cur[1],prev[1]],"stripe","lip")
            line.face([prev[2],cur[2],cur[3],prev[3]],"chassis","hairline")
        prev=cur
    bevel(lip.build("Wedge lip",thickness=.007),.0015)
    line.build("Wedge hairline",thickness=.003)

def socket(x,z,r,depth,label):
    # Open jacket running into the shell. The mouth follows the sloping exterior.
    surf=Surface();old=None
    for angle in seq(0,2*math.pi,80):
        xx=x+r*math.cos(angle);zz=z+r*math.sin(angle)
        s=xx/L
        for _ in range(3):s=xx/L-bow(s)
        profile=rail_ring(s,1)
        yy=wide(s)
        for p,q in zip(profile,profile[1:]):
            if min(p[2],q[2])<=zz<=max(p[2],q[2]) and abs(p[2]-q[2])>1e-7:
                yy=p[1]+(q[1]-p[1])*(zz-p[2])/(q[2]-p[2]);break
        # Two short rings give the moulded mouth a highlight ahead of the deep wall.
        nx,nz=math.cos(angle),math.sin(angle)
        row=[(xx+.006*nx,yy-.002,zz+.006*nz),(xx+.002*nx,yy+.002,zz+.002*nz),
             (xx,yy,zz),(xx,depth,zz)]
        if old:
            for j,mat in enumerate(["grey","grey","chassis"]):
                surf.face([old[j],row[j],row[j+1],old[j+1]],mat,"rim" if j<2 else "bore")
        old=row
    surf.build(label+" • open well")
    cyl(label+" • blind floor",(x,depth-.004,z),r+.001,.008,"chassis")
    if label=="Pivot":cyl("Pivot screw",(x,depth+.008,z),FOLD["pin_r"]/W,.025,"screw")

def build():
    for side in (-1,1):
        tip=make_tip(side);shell=make_shell(side)
        if side==1:
            bore(shell,L*.219,.277,.071,.26)
            bore(shell,L*PIN_S,PIN_Z,.082,.27)
        bevel(tip,.002);bevel(shell,.002)
        visor(side);lens(side)
        for s in [.634,.727]:door(side,s)
        lintel(side);door_feet(side);wedge_relief(side)
    # On the drilled side the rear hole also interrupts the forward door jamb.
    for ob in list(moving.objects):
        if ob.name.startswith(("Door","Window")) and sum(v.co.y for v in ob.data.vertices)>0:
            bore(ob,L*PIN_S,PIN_Z,.082,.27)
    underframe()
    if not os.environ.get('N1C_NOCORE'):fixed_core()
    socket(L*PIN_S,PIN_Z,.0818,.335,"Pivot")
    socket(L*.219,.277,.0708,.262,"Front")
    # Parent the appearance assembly to an explicit body-width transformation.
    datum=bpy.data.objects.new("CAD • body-width datum",None);scene.collection.objects.link(datum)
    datum.scale=(W,)*3
    origin=PIVOT["origin"];datum.location=(origin[0]-L*PIN_S*W,origin[1],origin[2]-PIN_Z*W)
    for c in [moving,fixed]:
        for ob in c.objects:ob.parent=datum
    scene.unit_settings.system="METRIC";scene.unit_settings.scale_length=.001
    bpy.context.view_layer.update()
    return datum

if __name__=="__main__":
    datum=build()
    sys.path.insert(0,str(Path(__file__).parent))
    from studio import render
    render(scene,datum,materials,OUT)
