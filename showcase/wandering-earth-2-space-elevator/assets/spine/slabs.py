import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
import bpy
from mathutils import Matrix, Euler, Vector
from pathlib import Path
import json, math, random
from collections import defaultdict

SHOT = Path(__file__).resolve().parents[2] / "shots/l8_spine"
LINES = json.loads((SHOT / "slabs_lines.json").read_text())["frames"]
KEYS = {k["f"]: k for k in json.loads((SHOT / "cam_dense.json").read_text())}
FOCAL = KEYS[2919]["lens"] * 1280 / 36
MODEL_UP = Vector((.112,-.374,.921))
RNG = random.Random(1940)

def pose(f):
    k = KEYS[f]
    return Vector(k["loc"]), Euler(tuple(map(math.radians,k["rot"]))).to_matrix()

def unproject(f,p,d):
    c,r=pose(f)
    return c+r @ Vector(((p[0]-640)*d/FOCAL,(282-p[1])*d/FOCAL,-d))

def trace(f,name):
    return LINES[str(f)]["lines"][name]["pts"]

def palette():
    def paint(n,v,rough=.42):
        return sr.mat.paint("spine/"+n,v,rough=rough,wear=.47)
    return {
        "shaft":sr.mat.hull_grey("spine/armoured steel",.065,.5),
        "iron":paint("iron channels",(.026,.037,.038)),
        "black":paint("graphite recess",(.009,.014,.016),.52),
        "panel":paint("grey-green cassettes",(.093,.113,.112)),
        "panel2":paint("patched marine grey",(.051,.069,.066)),
        "bright":paint("bare edges",(.245,.28,.272),.29),
        "ivory":sr.mat.hull_white("spine/reflector enamel",.24,.85),
        "badge":paint("dulled bronze",(.21,.13,.053)),
        "lamp":sr.mat.emit("spine/frosted short lamp",(.65,.83,.88),1.3),
        "glint":sr.mat.emit("spine/narrow bright metal",(.72,.8,.73),.83),
        "slot":sr.mat.emit("spine/lit maintenance slit",(.68,.73,.67),.8),
        "red":paint("service red",(.45,.055,.04))
    }

class Section:
    """Local engineering drawing projected onto a surveyed face plane in the station world."""
    def __init__(self,name,f,center,depth,vertical=False):
        self.name,self.f,self.center,self.depth=name,f,center,depth
        self.origin=unproject(f,center,depth)
        _,self.camera=pose(f)
        self.normal=self.camera.col[2].copy()
        if vertical:
            self.normal=self.camera.col[0].cross(MODEL_UP).normalized()
        self.vertices=[];self.faces=[];self.materials=[]
        self.anchors={}
    def coord(self,p,z):
        c,_=pose(self.f)
        ray=unproject(self.f,p,1)-c
        d=(self.origin-c).dot(self.normal)/ray.dot(self.normal)
        # Outward relief offsets follow view rays; each authored edge lands on its trace.
        return c+ray*(d-z*self.depth/FOCAL)-self.origin
    def plate(self,points,front=0,back=-6,mat="shaft",side="iron"):
        if len(points)<3:return
        i=len(self.vertices); n=len(points)
        self.vertices.extend(self.coord(p,z) for z in (front,back) for p in points)
        faces=[tuple(i+j for j in reversed(range(n))),tuple(i+n+j for j in range(n))]
        faces.extend((i+j,i+(j+1)%n,i+n+(j+1)%n,i+n+j) for j in range(n))
        self.faces.extend(faces);self.materials.extend([mat,side]+[side]*n)
    def box(self,x,y,w,h,front=0,back=-5,mat="shaft",side="iron",ch=0):
        if ch:
            ch=min(ch,w*.22,h*.22)
            points=[(x+ch,y),(x+w-ch,y),(x+w,y+ch),(x+w,y+h-ch),(x+w-ch,y+h),(x+ch,y+h),(x,y+h-ch),(x,y+ch)]
        else:points=[(x,y),(x+w,y),(x+w,y+h),(x,y+h)]
        self.plate(points,front,back,mat,side)
    def bar(self,p,q,width=3,front=2,back=-3,mat="bright",side="iron"):
        x,y=p;u,v=q
        length=math.hypot(v-y,u-x)
        if length<.01:return
        a=-(v-y)/length*width*.5;b=(u-x)/length*width*.5
        self.plate([(x+a,y+b),(u+a,v+b),(u-a,v-b),(x-a,y-b)],front,back,mat,side)
    def seam(self,pts,w,front,mat):
        for a,b in zip(pts,pts[1:]):self.bar(a,b,w,front,front-1.5,mat)
    def anchor(self,name,front=0):
        self.anchors[name]=self.coord(LINES[str(self.f)]["anchors"][name],front)
    def finish(self,mats,track=None):
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.vertices,[],self.faces)
        keys=list(dict.fromkeys(self.materials))
        for k in keys:mesh.materials.append(mats[k])
        mesh.polygons.foreach_set("material_index",[keys.index(i) for i in self.materials])
        mesh.update()
        obj=bpy.data.objects.new(self.name,mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location=self.origin
        for name,local in self.anchors.items():
            a=bpy.data.objects.new("anchor:"+name,None)
            bpy.context.scene.collection.objects.link(a)
            a.empty_display_size=.08;a.parent=obj;a.location=local
        if track:
            self.animate(obj,track)
        return obj
    def animate(self,obj,track):
        # Each sample is a surveyed centre and projected width ratio. The rigid relief
        # rides the associated carriage. Translation uses the static SfM depth as a prior.
        obj.rotation_mode='QUATERNION'
        for f,x,y,ratio in track:
            c,r=pose(f)
            depth=max(4.,-(r.transposed() @ (self.origin-c)).z)
            obj.location=unproject(f,(x,y),depth)
            obj.scale=(ratio*depth/self.depth,)*3
            obj.rotation_quaternion=(r @ self.camera.transposed()).to_quaternion()
            obj.keyframe_insert("location",frame=f)
            obj.keyframe_insert("rotation_quaternion",frame=f)
            obj.keyframe_insert("scale",frame=f)
        for curve in obj.animation_data.action.fcurves:
            for key in curve.keyframe_points:key.interpolation='LINEAR'

def sleeve_body(s,x0,x1,top,bottom,leaf):
    w=x1-x0
    # The long outer cage has an open centre and two rails that continue past the apron.
    for x in (x0+4,x0+w*.17,x1-13,x1-4):
        s.box(x-3,top-700,7,1560,-9,-20,"iron")
    # A machinery spine sits back inside the diagonals. Narrow cutouts reveal a second plane.
    for j,yy in enumerate(range(-706,1110,129)):
        if top-45<yy<bottom:continue
        x=x0+(.12 if j%3 else .27)*w
        s.box(x,yy,w*(.65 if j%2 else .55),115,-30,-66,"shaft",ch=8)
        s.box(x+3,yy+8,w*.23,42,-28,-34,"panel2",ch=3)
        for k in range(4):s.box(x+5,yy+57+k*7,w*.26,3,-28,-32,"iron")
        s.box(x+w*.37,yy+12,w*.11,74,-23,-29,"panel2",ch=2)
        s.bar((x+w*.5,yy+35),(x+w*.65,yy+11),2.6,-24,-30,"bright")
    for y in range(-700,1000,91):
        if top-5<y<bottom:continue
        s.bar((x0+10,y+73),(x1-13,y),8,-8,-15,"panel2")
        s.bar((x0+9,y),(x1-13,y+73),4,-11,-19,"shaft")
        s.box(x0+2,y+75,w-4,9,-5,-25,"iron")
        s.box(x0+3,y+69,w*.29,10,-3,-13,"panel2")
        if y%3:
            s.box(x1-8,y+12,3,40,-1,-5,"bright")
    for y in (top-217,top-80,bottom+165,bottom+345):
        s.box(x0-4,y,w+8,32,-1,-28,"iron",ch=9)
        s.box(x0+3,y+18,w-10,4,1,-2,"panel2")
    s.plate(leaf,4,-20,"panel2")
    s.box(x0+6,top+3,8,bottom-top-12,5,3,"shaft",ch=2)
    s.box(x1-7,top+8,4,bottom-top-15,6,3,"panel")
    for x in (x0+4,x1-5):
        s.box(x,top-416,3,412,-6,-8,"panel")
        s.box(x,bottom+6,3,157,-6,-8,"panel")
    for j in range(3):
        y=top-260+j*66
        s.box(x0+w*.25,y,w*.45,39,-23,-38,"shaft",ch=7)
        s.box(x0+w*.28,y+5,w*.22,8,-19,-24,"iron")
    s.bar((x0,top-5),(x1,top-5),6,0,-12,"black")
    s.bar((x0+4,bottom+4),(x1-3,bottom+3),5,0,-11,"black")

SLEEVE_TRACK=[(2883,1540,-1720,.73),(2891,1500,-860,.86),(2897,1110,-545,.88),
 (2903,970,-445,.94),(2909,896,-280,.94),(2913,806,-28,.97),
 (2917,702,143,.99),(2919,677,205,1),(2921,631,270,1.01),(2925,547,399,1.04),
 (2929,409,584,1.09),(2933,307,750,1.13),(2939,100,1016,1.18),(2945,-260,1230,1.26)]
def sleeves(m):
    s=Section("Twin lower sleeve towers",2919,(677,205),80)
    for x0,x1,key in ((498,632,'near'),(718,856,'far')):
        sleeve_body(s,x0,x1,105,305,trace(2919,"sleeve."+key+"_leaf"))
    for name in ("sleeve.near_lower_left","sleeve.far_lower_right"):s.anchor(name,4)
    s.finish(m,SLEEVE_TRACK)

def reflector(m):
    s=Section("Notched illuminated backplate",2919,(677,205),82)
    pts=list(map(tuple,trace(2919,"slot.reflector")))
    pts[0]=(631,-310);pts[1]=(665,-310)
    s.plate(pts,0,-8,"slot","bright")
    for y in (-210,-61,50,151,361):s.bar((632,y),(665,y+8),2.8,2,0,"shaft")
    s.seam(trace(2919,"slot.shadow_break"),2.6,3,"shaft")
    s.box(662,-265,3,665,2,0,"panel2")
    s.anchor("slot.lower_end")
    obj=s.finish(m,SLEEVE_TRACK)
    # Rotation brings this reflector briefly out from beneath its leaf.
    shader=m["slot"].node_tree.nodes
    emit=next(n for n in shader if n.type=='EMISSION')
    for f,power in [(2880,.018),(2912,.018),(2916,.84),(2923,.84),(2925,.3),(2928,.018)]:
        socket=emit.inputs['Strength'];socket.default_value=power;socket.keyframe_insert('default_value',frame=f)

def rail_carriage(s, key, left, top, right, bottom):
    width=right-left; height=bottom-top
    def x(t):return left+width*t
    def y(t):return top+height*t
    s.plate(trace(2949,"collar."+key+"_envelope"),0,-48,"iron","black")
    s.plate([(x(.04),y(.09)),(x(.15),y(.03)),(x(.86),y(.05)),(x(.96),y(.17)),
             (x(.93),y(.39)),(x(.6),y(.42)),(x(.21),y(.32)),(x(.04),y(.33))],2,-2,"panel2")
    # Six non-identical cassettes with shoulder chamfers and visible gaps.
    for a,b,h in [(.012,.118,.68),(.132,.244,.71),(.257,.37,.74),(.378,.583,.70),(.592,.791,.68),(.802,.965,.65)]:
        xx=x(a);ww=width*(b-a); yy=y(.2); hh=height*h
        s.box(xx,yy,ww,hh,4,-2,"panel2" if a in (.132,.592) else "panel",ch=3)
        if a in (.012,.802,.257):
            s.box(xx+ww*.26,yy+hh*.20,ww*.51,hh*.61,4.8,4.3,"black",ch=2)
            s.box(xx+ww*.3,yy+hh*.22,ww*.43,hh*.54,5.1,4.7,"shaft",ch=1)
        else:
            s.box(xx+ww*.17,yy+hh*.32,ww*.62,hh*.25,4.5,4.1,"shaft",ch=1.4)
            for j in range(3):
                s.box(xx+ww*(.21+.14*j),yy+hh*.37,ww*.085,hh*.08,4.8,4.6,"black")
        s.box(xx+ww*.1,yy+hh*.8,ww*.33,1.4,4.7,4.25,"iron")
        s.box(xx+ww*.08,yy+hh*.14,2.1,2.1,4.75,4.1,"bright")
    for t in (.07,.26,.54,.76,.94):
        xp=x(t)
        # Clamp rail returns run along the shafts above and below the carriage.
        s.box(xp-.55,y(-13),1.1,height*28,-14,-18,"iron")
        s.box(xp-.60,y(-13),.50,height*28,-12.8,-14,"panel2")
        for side in (-1,1):
            sy=y(-.05 if side<0 else .86)
            s.box(xp-4.5,sy,9,10,2,-4,"shaft",ch=1.6)
    for t in (.12,.88):
        s.box(x(t)-7,y(.91),14,4,2,-4,"black")
        s.box(x(t)-2,y(.95),4,1.4,3,1,"glint")
    s.box(x(.37),y(.10),width*.24,3,2.3,-2,"bright",ch=1)
    if key=='near':
        s.plate(trace(2949,"collar.lamp"),6.1,4.1,"litcollar")
        s.box(x(.695),y(.45),width*.147,3.1,7.2,6.4,"shaft",ch=.6)
        s.box(x(.678),y(.42),width*.153,2.0,7,6.2,"litcollar",ch=.8)
        s.box(x(.697),y(.60),width*.132,1.4,7,6.2,"litcollar",ch=.5)
        s.anchor("collar.near_lamp",7)
    else:
        s.box(x(.17),y(.2),8,2,5,4.4,"glint")
        s.anchor("collar.far_left_cheek")
    for t in (.17,.28,.71,.795):
        s.box(x(t),y(.053),width*.05,3,4,1,"shaft",ch=1)
    s.box(x(.24),y(.98),width*.48,3,-3,-25,"black")

def finish_material(source,name,exposure=1,bounce=0,spec=.17):
    """An individual finish uses the source paint's procedural worn colour."""
    mat=source.copy()
    mat.name="spine/"+name
    tree=mat.node_tree
    bs=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    socket=bs.inputs['Base Color']
    original=socket.links[0].from_socket
    fade=tree.nodes.new('ShaderNodeHueSaturation')
    tree.links.new(original,fade.inputs['Color'])
    fade.inputs['Value'].default_value=exposure
    tree.links.new(fade.outputs['Color'],socket)
    for ident,value in (('Metallic',0),('Specular IOR Level',spec)):
        param=bs.inputs[ident]
        for link in list(param.links):tree.links.remove(link)
        param.default_value=value
    if bounce:
        tree.links.new(original,bs.inputs['Emission Color'])
        bs.inputs['Emission Strength'].default_value=bounce
    return mat,fade.inputs['Value']

def shaded_pier(m):
    result=dict(m)
    for key in ('shaft','panel2','panel'):
        name="softly lit pier "+key
        mat=bpy.data.materials.get("spine/"+name)
        if mat is None:
            mat,_=finish_material(m[key],name,1,.21,.22)
        result[key]=mat
    return result

def carriages(m):
    mat=sr.mat.paint("spine/carriage lamp shield",(.34,.42,.41),rough=.31)
    node=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    node.inputs['Emission Color'].default_value=(.66,.75,.73,1)
    for f,v in [(2919,.006),(2939,.13),(2949,.27),(2959,.65),(2964,.2),(2968,.004)]:
        power=node.inputs['Emission Strength'];power.default_value=v;power.keyframe_insert('default_value',frame=f)
    m=dict(m)
    m['litcollar']=mat
    for key in ('shaft','iron','panel','panel2','bright'):
        m[key],level=finish_material(m[key],"carriage painted "+key,.6,.095)
        for f,v in [(2899,.62),(2949,.61),(2959,.54),(2969,.3),(2984,.29)]:
            level.default_value=v;level.keyframe_insert('default_value',frame=f)
    shield,level=finish_material(mat,'carriage shield under sun',.68,0,.2)
    for f,v in [(2900,.12),(2942,.7),(2959,.9),(2968,.09),(2984,.08)]:
        level.default_value=v;level.keyframe_insert('default_value',frame=f)
    m['litcollar']=shield
    s=Section("Distant eight-bogie rail carriage",2949,(450,445),57)
    rail_carriage(s,"far",305,402,597,486)
    s.finish(m,[(2885,1670,650,.72),(2899,1354,474,.80),(2909,1209,430,.88),
                (2919,1057,418,.9),(2929,893,407,.95),(2939,700,421,1),
                (2949,450,445,1),(2959,146,472,1.18),(2969,-151,485,1.22),
                (2984,-480,510,1.4)])
    s=Section("Close segmented rail carriage and ice-blue lamps",2949,(1060,239),50)
    rail_carriage(s,"near",935,202,1185,271)
    s.finish(m,[(2909,1600,237,.54),(2919,1450,257,.62),(2929,1274,230,.72),
                (2939,1168,230,.80),(2949,1060,239,1),(2959,943,253,1.20),
                (2969,806,276,1.39),(2979,704,287,1.33),(2984,640,279,1.31)])

def segmented_pier(s,x,y,w,h):
    # A hollow-backed face skin is flanked by two raised bearing guides.
    s.box(x-6,y,w+12,h,-6,-44,"black",ch=6)
    for side in (0,1):
        xx=x+w*side
        s.box(xx-5,y-14,9,h+27,1,-17,"shaft",ch=2)
        s.box(xx-4,y+3,2.7,h-8,2,-10,"panel")
        s.box(xx+3,y+12,1.8,h-18,1,-6,"black")
    ys=y;j=0
    while ys<y+h:
        hh=min(102+[0,19,-9,29,5][j%5],y+h-ys)
        if hh>2:
            s.box(x+1,ys,w-2,hh-2,-1,-6,"panel2" if j%4==2 else "shaft",ch=2)
            s.box(x+3,ys+3,w-6,2.3,-.5,-2,"panel2")
            s.box(x+w-8,ys+hh*.70,4,hh*.21,.2,-1,"black")
            for xp in (x+7,x+w-9):
                s.box(xp,ys+5,2.4,3,1,-1,"bright")
        ys+=hh;j+=1

def knee_brace(s,x,y,side):
    a=(x,y);b=(x+side*136,y-154);c=(x+side*252,y-220)
    s.bar(a,b,29,-13,-38,"shaft")
    s.bar(b,c,35,-16,-58,"iron")
    s.bar((x+side*7,y+18),(b[0]+side*12,b[1]+14),9,-7,-20,"panel")
    s.bar((x+side*24,y+13),c,5,-28,-38,"panel2")
    s.bar((x,y-66),(c[0],c[1]-36),6,-30,-66,"panel2")
    for t in (.08,.24,.4,.68,.84):
        u=x+(b[0]-x)*t;v=y+(b[1]-y)*t
        s.box(u-6,v-3,12,6,-5,-14,"iron",ch=1)

def service_piers(m):
    m=shaded_pier(m)
    s=Section("Port column, lit inset and maintenance ways",2949,(229,505),77.95,True)
    segmented_pier(s,212,-30,116,1000)
    # The sunlit stripe is cut by an angular shadow thrown from the maintenance platform.
    pts=trace(2949,"column.light_break")
    s.plate([(228,405),(262,386),(296,349),(309,336),(311,441)]+list(reversed(pts[:-1])),3,1,"ivory")
    s.plate([(230,520),(291,468),(310,450),(311,842),(229,842)],2,.8,"panel")
    for yy in (419,549,653,757):
        s.bar((228,yy),(310,yy-2),2.1,5,3,"iron")
    s.bar((229,374),(229,725),3.6,4,1,"bright")
    s.anchor("column.sun_corner",3)
    for side in (-1,1):
        x=209 if side<0 else 331
        for j in range(4):
            s.box(x+j*2,-100,1.3,1060,-2,-6,"iron")
    for yy,direction in [(194,-1),(437,1),(617,-1),(777,1)]:
        s.bar((236,yy),(236+direction*127,yy-2),8,7,-12,"shaft")
        s.bar((236,yy+28),(236+direction*83,yy-2),4,7,-12,"iron")
    knee_brace(s,218,41,-1)
    s.finish(m,[(2949,229,505,1),(2955,128,730,1.09),(2959,96,856,1.17),
                (2965,83,978,1.28),(2969,83,1040,1.32),(2974,82,1123,1.41),
                (2979,102,1170,1.48),(2984,187,1195,1.54)])
    s=Section("Starboard column and flared underdeck knee",2949,(655,316),70.38,True)
    segmented_pier(s,654,100,86,830)
    s.seam(trace(2949,"tower.service_seam"),3.2,3,"black");s.anchor("tower.service_step",3)
    for p,q in zip(trace(2949,"tower.knee"),trace(2949,"tower.knee")[1:]):
        s.bar(p,q,17,2,-22,"shaft")
    knee_brace(s,750,178,1)
    for yy in (141,219,425,629):
        s.box(647,yy,13,22,3,-18,"iron",ch=3)
        s.box(643,yy+4,4,10,4,0,"bright",ch=1)
    s.box(739,116,4,804,3,-7,"panel")
    edge=sr.mat.emit("spine/chipped starboard return",(.64,.71,.67),.06)
    node=next(n for n in edge.node_tree.nodes if n.type=='EMISSION')
    for frame,strength in [(2919,.004),(2949,.009),(2959,.08),(2969,.04),(2979,.19),(2984,.47)]:
        param=node.inputs['Strength'];param.default_value=strength
        param.keyframe_insert("default_value",frame=frame)
    right_materials=dict(m,return_glint=edge)
    for y,height,width in [(116,46,.8),(172,19,1.0),(185,72,2.3),(264,61,1.45),
                            (333,103,1.7),(452,77,2.5),(541,60,1.1),(614,129,1.9)]:
        s.box(739,y,width,height,4,2,"return_glint")
    # The later pan exposes the flared head front-on. In the source the forward panel
    # remains upright while the camera solve follows the more distant lattice.
    s.finish(right_materials,[(2949,655,316,1),(2955,639,424,1.12),(2959,630,496,1.20),
                              (2965,631,587,1.39),(2969,652,636,1.41),
                              (2974,705,704,1.53),(2979,771,735,1.65),(2984,846,747,1.78)])
    s=Section("Inner pipework, maintenance landing and upper split gantry",2949,(528,268),65.5,True)
    for x in (486,571):
        s.box(x-8,-190,12,460,-5,-36,"iron")
        s.box(x-5,-186,3,438,-2,-20,"panel")
    for yy in (-155,-104,-12,61,125,197):
        s.bar((478,yy),(582,yy+11),6,-6,-18,"shaft")
        s.bar((480,yy+50),(575,yy+8),3,-8,-12,"panel2")
    for j,(xx,yy,w,h) in enumerate([(480,39,67,56),(517,127,66,78),(499,206,90,40)]):
        s.box(xx,yy,w,h,-3,-57,"shaft",ch=7)
        s.box(xx+5,yy+6,w*.63,h*.72,1,-5,"panel2",ch=2)
        for k in range(5):s.box(xx+8,yy+9+k*4,w*.38,1.7,1.5,0,"iron")
    deck=trace(2949,"column.gantry_deck")
    s.seam(deck,5,3,"bright")
    for j in range(6):
        x=493+j*14
        s.bar((x,269),(x+8,299),2.6,4,-1,"bright")
        s.bar((x+8,299),(x+16,269),2,4,0,"panel")
        s.box(x-1,250,2,15,2,-1,"panel")
    s.bar((493,251),(580,247),1.8,2,0,"panel")
    for x in (491,582):s.box(x-2,285,4,120,0,-6,"shaft")
    s.finish(m)
    # The rear support bridges the two high piers; leave an uninterrupted dark bay below.
    s=Section("Deck undercroft lattice and split motor block",2959,(281,210),45.5,True)
    for side in (-1,1):
        knee_brace(s,280+side*12,218,side)
        xx=197 if side<0 else 304
        s.box(xx,213,73,149,-10,-48,"iron",ch=9)
        for j in range(5):
            s.box(xx+6,225+j*22,57,11,-6,-14,"panel2",ch=2)
    s.box(271,186,27,36,1,-17,"badge",ch=3)
    for x in (275,283,290):s.box(x,185,2,39,2,.5,"iron")
    for x in (231,305,331):s.box(x,-125,3,320,-8,-12,"shaft")
    for yy in (-36,9):
        s.bar((-15,yy),(600,yy-28),16,-38,-65,"iron")
        for j in range(8):
            x=j*78
            s.bar((x,yy),(x+71,yy-46),4,-39,-61,"shaft")
    s.finish(m)

def run_in(obj,start):
    obj.hide_render=True
    obj.keyframe_insert('hide_render',frame=start-1)
    obj.hide_render=False
    obj.keyframe_insert('hide_render',frame=start)
    return obj

def fascia_details(s,x0,x1,y,mats):
    width=x1-x0
    # Separate large top drawers from the deep vertically ribbed lower apron.
    s.box(x0+4,y+46,width-8,4,3,1,"iron")
    s.box(x0+3,y+79,width-6,2.7,4,0,"shaft")
    for i in range(max(1,int(width//68))):
        xx=x0+i*69+6
        w=min(62,x1-xx-4)
        if w<5:break
        s.box(xx,y+8,w,34,4,0,("canopywash","canopypanel","canopypanel")[i%3],ch=3)
        if i%3==0:
            s.box(xx+7,y+12,w*.64,18,6,3,"panel",ch=3)
            s.box(xx+13,y+16,w*.27,7,7,5,"canopywash",ch=1)
        else:
            s.box(xx+10,y+18,w*.6,6,4.7,4.2,"canopywash")
        s.box(xx+2,y+43,w*.31,2,4.75,4.1,"iron")
    for j in range(int(width//14)):
        xx=x0+5+j*14
        s.box(xx,y+85,4.2,33,3,-2,"canopyrib",ch=.8)
    for j in range(int(width//115)):
        xx=x0+j*115+41
        s.box(xx,y+54,51,10,4,2,"canopywash",ch=2)

def canopy(m):
    for name,rgb,power in [('canopypanel',(.27,.32,.27),.10),('canopyrib',(.12,.16,.13),.08),('canopywash',(.81,.83,.72),.25)]:
        mat=sr.mat.paint("spine/"+name,rgb,rough=.39,wear=.41)
        bs=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        bs.inputs['Emission Color'].default_value=(*rgb,1);bs.inputs['Emission Strength'].default_value=power
        m[name]=mat
    s=Section("Foredeck port service fascia and diagonal ram",2984,(399,151),17)
    left=[list(p) for p in trace(2984,"canopy.left_fascia")]
    left[0][0]=left[-1][0]=-620
    s.plate(left,0,-55,"canopypanel","iron")
    fascia_details(s,-622,399,23,m)
    s.plate(trace(2984,"canopy.jamb"),13,-85,"canopywash","panel")
    s.plate([(410,73),(450,17),(467,8),(435,69),(416,87)],15,13,"canopypanel")
    s.plate([(399,134),(471,66),(470,89),(401,161)],16,14,"canopypanel")
    s.plate([(-430,163),(360,151),(369,193),(244,205),(214,246),(148,249),(-447,232)],-5,-70,"iron")
    s.plate(trace(2984,"canopy.diagonal"),4,-37,"canopywash","panel")
    s.bar((-22,413),(205,164),10,7,5,"canopypanel")
    s.bar((84,312),(210,181),9,5,3,"iron")
    s.bar((-57,464),(87,311),25,6,-21,"canopywash")
    s.plate([(-40,458),(43,373),(77,389),(95,425),(72,454),(38,465),(17,496),(-38,514)],10,-22,"canopywash")
    for a,b in [((-76,209),(115,34)),((53,73),(187,-24)),((184,40),(288,-30))]:
        s.bar(a,b,14,-12,-39,"canopywash")
    s.anchor("canopy.left_jamb");s.anchor("canopy.diagonal_knee",4)
    obj=s.finish(m,[(2977,726,-730,.48),(2978,685,-474,.59),(2979,640,-319,.7),
                    (2980,613,-221,.77),(2981,563,-93,.84),(2982,467,44,.90),
                    (2983,429,114,.96),(2984,399,151,1.)])
    run_in(obj,2977)
    s=Section("Foredeck starboard fascia and inset under-apron",2984,(740,154),18)
    right=[list(p) for p in trace(2984,"canopy.right_fascia")]
    right[1][0]=right[2][0]=1900
    s.plate(right,0,-75,"canopypanel","iron")
    fascia_details(s,740,1902,23,m)
    s.plate(trace(2984,"canopy.apron"),-2,-25,"canopypanel")
    for x in range(751,968,18):
        height=min(42,max(5,(987-x)*.45))
        s.box(x,182,4.1,height,-1,-3,"canopypanel")
    s.plate([(1000,164),(1530,154),(1530,265),(826,275),(904,234)],-10,-65,"shaft")
    s.anchor("canopy.right_jamb")
    obj=s.finish(m,[(2977,1310,-278,.71),(2979,1140,-145,.80),(2980,1072,-64,.86),
                    (2981,931,41,.92),(2982,851,99,.95),(2983,790,126,.98),(2984,740,154,1.)])
    run_in(obj,2977)
    s=Section("Center bay three recessed inspection frames",2984,(633,149),29)
    s.plate(trace(2984,"canopy.bay_sill"),0,-44,"bright")
    s.box(598,138,79,29,1,-2,"black",ch=2)
    s.box(602,139,70,21,1.8,.4,"iron")
    s.box(608,145,60,9,2.2,1.8,"black")
    s.box(532,44,171,65,-8,-80,"iron",ch=7)
    for yy in (47,91,113):
        s.box(542,yy,147,5,-5,-12,"panel2")
    for xx in (529,699):s.box(xx,39,4,153,-2,-13,"panel")
    s.bar((480,27),(739,24),7,1,-35,"canopypanel")
    s.anchor("canopy.bay_sill")
    obj=s.finish(soffit_palette(m),[(2969,700,-140,.76),(2973,680,-68,.81),(2977,658,42,.90),
                    (2979,651,112,.96),(2981,646,133,.98),(2984,633,149,1)])
    run_in(obj,2967)

def build():
    m=palette()
    sleeves(m)
    reflector(m)
    service_piers(m)
    carriages(m)
    canopy(m)
    hanging_slabs(m)
    upper_deck(m)

def hanging_slabs(m):
    m=shaded_pier(m)
    # Long pedestal disappearing upwards at the edge of the drum from 2899 onward.
    s=Section("Port grated service lift and hanging armor",2919,(326,538),98.5,True)
    segmented_pier(s,268,-336,66,795)
    s.box(273,-183,48,626,2,-17,"panel2",ch=3)
    for i in range(4):
        yy=-154+i*165
        s.box(278,yy,38,144,3,2,"shaft",ch=2)
        s.box(288,yy+29,17,28,3.7,3.2,"panel2",ch=3)
        s.box(295,yy+35,4,11,4.3,3.7,"iron")
        s.box(272,yy+109,8,22,5,0,"bright")
        for j in range(4):s.box(313,yy+62+j*5,8,1.8,5,3,"iron")
    s.box(338,-336,55,811,-5,-84,"iron",ch=6)
    for j in range(9):
        yy=-322+j*95
        s.box(340,yy,45,65,-2,-12,"black",ch=3)
        s.box(352,yy+10,34,46,2,-9,"shaft",ch=4)
        s.bar((348,yy+4),(388,yy+7),3.6,4,-4,"bright")
        s.box(381,yy+13,6,21,5,-3,"panel")
    for yy in (432,485,522):
        s.box(255,yy,144,12,9,-45,"shaft",ch=4)
        s.bar((275,yy+4),(375,yy+3),2.1,10,8,"panel")
        s.bar((370,yy+3),(393,yy+1),2.5,10,8,"glint")
    s.bar((252,457),(256,514),5,7,-4,"panel")
    s.bar((392,487),(390,526),3,8,4,"bright")
    s.bar((270,535),(385,541),10,0,-25,"panel2")
    s.box(336,456,42,17,4,-10,"bright",ch=4)
    s.box(343,458,24,7,5,4,"shaft")
    # The head moves a little relative to the far drum while the camera turns.
    s.finish(m,[(2891,383,-238,.87),(2899,353,74,.90),(2909,355,338,.98),
                (2919,326,538,1),(2929,260,765,1.08),(2941,80,1110,1.2)])

    s=Section("Outer right lattice support",2919,(1105,300),170,True)
    for x in (1029,1100,1186):
        s.box(x-4,-500,8,1620,-9,-33,"iron")
        s.box(x-4,-498,2,1616,-7,-9,"panel")
    for j,y in enumerate(range(-480,1012,108)):
        s.bar((1031,y),(1099,y+90),7,-16,-29,"shaft")
        s.bar((1101,y+90),(1184,y),4,-19,-25,"panel2")
        if j%3==0:s.bar((1041,y+16),(1053,y+32),2.5,-13,-16,"bright")
        s.box(1026,y+87,172,8,-10,-25,"iron")
    for x in (1040,1126):s.box(x,291,69,86,-4,-24,"panel2",ch=4)
    s.finish(m)

def soffit_palette(m):
    # These enclosed bays see scattered light from below. Their pressed panels are
    # painted anti-glare charcoal; only narrow rails get exposed-metal glints.
    result=dict(m)
    for key,color in {
            'iron':(.006,.010,.010),'shaft':(.012,.019,.019),
            'panel':(.021,.032,.031),'panel2':(.013,.021,.019),
            'bright':(.080,.095,.086),'black':(.003,.005,.006)}.items():
        mat=sr.mat.paint("spine/shaded soffit "+key,color,rough=.83,wear=.58)
        bs=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        for socket in ('Metallic','Specular IOR Level'):
            for link in list(bs.inputs[socket].links):mat.node_tree.links.remove(link)
            bs.inputs[socket].default_value=0 if socket=='Metallic' else .05
        result[key]=mat
    return result

def upper_deck(m):
    s=Section("Underdeck beams, cable trays and equipment sponsons",2969,(640,153),87)
    # Only the interrupted ceiling occupies the top strip. Negative spaces expose the far truss.
    for j,(x,w,offset) in enumerate([(-310,387,4),(99,255,9),(348,255,-9),(640,333,-6),(977,331,8),(1292,213,2)]):
        y=48+offset
        s.box(x,-148,w,182,-18,-95,"iron",ch=8)
        s.box(x+10,y-28,w-21,34,-5,-53,"shaft",ch=7)
        s.box(x+17,y-20,w*.74,8,-2,-6,"panel2")
        s.box(x+21,y+7,w-42,7,1,-19,"panel",ch=2)
        for k in range(4):
            u=x+13+k*w*.22
            s.box(u,-81,w*.19,38,-14,-22,"shaft",ch=6)
            s.bar((u,y-19),(u+16,y-1),4.5,0,-12,"iron")
            s.box(u+3,y+5,17,2.8,2,-5,"bright")
        xx=x+(.12 if j%2 else .64)*w
        s.box(xx,y+4,43,34,-5,-42,"iron",ch=7)
        s.box(xx+7,y+28,22,4,0,-7,"panel2")
    for x in range(-120,1440,168):
        s.bar((x,40),(x+115,141),4.6,-39,-55,"shaft")
        s.bar((x+115,141),(x+162,45),3.7,-41,-57,"panel2")
        s.box(x+103,126,20,9,-38,-60,"iron",ch=3)
    for yy in (99,136):
        s.bar((-180,yy),(1550,yy-29),8,-46,-65,"shaft")
    for j in range(8):
        x=28+j*170
        s.box(x,72,4,65,-44,-53,"panel2")
        s.bar((x,112),(x+94,110),2.5,-44,-47,"panel")
    s.finish(soffit_palette(m),[(2939,578,-566,.68),(2949,593,-274,.79),(2959,635,45,.91),
                (2969,640,153,1),(2979,620,222,1.12),(2984,654,238,1.14)])
    # Compact wire-mounted instrument package entering the top left of the final bay.
    s=Section("Rail-mounted monitor pod and docking lamp",2979,(499,170),35)
    s.plate([(415,126),(465,119),(494,135),(559,142),(566,154),(565,193),(555,198),
             (481,185),(461,185),(421,169)],0,-37,"shaft")
    s.plate([(425,130),(460,126),(466,138),(463,169),(429,161)],2,0,"panel2")
    s.bar((469,142),(552,153),4,2,-4,"panel")
    for x in (485,499,516,530):s.box(x,151+(x-485)*.09,8,20,2,-4,"black",ch=1)
    s.box(554,162,9,16,3,0,"red",ch=1)
    s.box(554,180,9,10,3,0,"bright",ch=1)
    s.bar((442,121),(389,26),5,-17,-31,"iron")
    s.bar((463,120),(440,69),3,-14,-22,"panel2")
    run_in(s.finish(m,[(2961,376,-134,.56),(2969,428,-51,.75),(2973,484,42,.86),
                       (2979,499,170,1),(2984,439,250,1.14)]),2960)
