"""Reference-led Red Ressha: three cars, five visual bays, actual nested hinges.

All geometry is in approximate millimetres. Painted wheel/rod castings are fixed
relief; small underbody rollers are independent objects. No pose swaps.
"""
import math
import bpy
from mathutils import Vector, Matrix
from geometry import *
from head import head
from interfaces import HINGES,PIN_RADIUS,BORE_RADIUS
from partition import front_section

LENGTHS=(80.,64.,138.,82.)
FRONT_SECTION=20.5  # Short striped section: torso/chest height checked in front view.
FRONT_AXIS_HEIGHT=44.0  # Two mm bearing standoff clears the middle roof during nose rotation.

def wheel(name,x,z,r,y,parent,spokes=8):
    s=1 if y>0 else -1
    cylinder(name+' recess',(x,y,z),r+.55,.5,'black_recess',parent,axis=(0,1,0))
    ring(name+' moulded rim',(x,y+s*.65,z),r,r-.95,1.15,'black_plastic',parent,axis=(0,1,0))
    cylinder(name+' hub',(x,y+s*1.1,z),1.55,1.7,'black_plastic',parent,axis=(0,1,0),segments=32)
    for j in range(spokes):
        a=math.pi*2*j/spokes
        p=[(x+1.2*math.cos(a),y+s*.75,z+1.2*math.sin(a)),(x+(r-.8)*math.cos(a),y+s*.75,z+(r-.8)*math.sin(a))]
        pipe(name+f' cast spoke {j}',p,.48,'black_plastic',parent)
    cylinder(name+' pivot',(x,y+s*2,z),.65,.24,'gunmetal',parent,axis=(0,1,0),segments=20)

def wheelbank(prefix,positions,z,r,y,parent,rod=True):
    s=1 if y>0 else -1
    for i,x in enumerate(positions):wheel(prefix+str(i),x,z,r,y,parent)
    if rod:
        p=[(x,y+s*2.05,z-1.9) for x in positions]
        line(prefix+' coupling rod',p,.66,'black_plastic',parent)
        for x in positions:
            cylinder(prefix+f' crank {x}',(x,y+s*2.18,z-1.9),1.05,.8,'black_plastic',parent,axis=(0,1,0),segments=24)
        line(prefix+' angled connecting rod',[(positions[0]-5,y+s*2.8,z+4),(positions[-1]-2,y+s*2.8,z-1.9)],.63,'black_plastic',parent)

def rollers(prefix,parent,length,xs=None):
    # Real little running wheels on the underside, visible in the new photos.
    for x in (xs if xs is not None else (length*.20,length*.79)):
        cylinder(prefix+f' running roller {x}',(x,0,2.6),3.1,20,'black_plastic',parent,axis=(0,1,0),segments=40)
        cylinder(prefix+f' running axle {x}',(x,0,2.6),.9,28,'screw',parent,axis=(0,1,0),segments=24)
        for s in (-1,1):ring(prefix+f' axle mount {x} {s}',(x,s*12.3,2.6),3.5,1.0,2.1,'scarlet',parent,axis=(0,1,0))

def chassis(prefix,parent,length,width=35,roller_xs=None):
    # Open underside, longitudinal side webs and end crossmembers.
    for s in (-1,1):
        box(prefix+f' side structural rail {s}',(length/2,s*(width/2-1.2),8),(length-2,2.4,12),'scarlet',parent,.7)
        profile(prefix+f' black side casting {s}',[(1,6),(5,2),(length-5,2),(length-1,5),(length-1,16),(1,16)],s*(width/2-.3),s*(width/2+1.2),'black_plastic',parent,bevel=.5)
    for x in (3,length-3):box(prefix+f' crossmember {x}',(x,0,9),(4,width-3,6),'scarlet',parent,.5)
    for x in (length*.33,length*.66):box(prefix+f' underside strengthening rib {x}',(x,0,11),(1.8,width-3,3),'scarlet',parent,.2)
    rollers(prefix,parent,length,roller_xs)

def roof_section(prefix,parent,x0,x1,width,z,slope=3):
    # A single continuous arched cross section, with small drafted shoulders.
    cross=[(-width/2,0),(-width/2,z-slope),(-width*.39,z-.7),(-width*.22,z),
           (width*.22,z),(width*.39,z-.7),(width/2,z-slope),(width/2,0)]
    # Only the top shell is solid; longitudinal side plates are separate.
    top=cross[1:7]
    poly=top+[(y,h-1.6) for y,h in reversed(top)]
    return profile(prefix,poly,x0,x1,'scarlet',parent,plane='YZ',bevel=.38)

def pipebank(prefix,parent,x0,x1,y,z0):
    s=1 if y>0 else -1
    # Three parallel pipes with their own bends and transverse mounting saddles.
    for j in range(3):
        z=z0+j*1.85
        coords=[(x0,y,z),(x0+7,y,z),(x0+11,y,z+2.4),(x1-6,y,z+2.4),(x1-3,y,z+4.4)]
        line(prefix+f' silver bent pipe {j}',coords,.48,'gunmetal',parent,1.2)
    for x in (x0+14,x1-12):
        box(prefix+f' pipe saddle {x}',(x,y+s*.22,z0+3.0),(1.35,1.15,8.2),'gunmetal',parent,.18)
        for zz in (z0-.7,z0+7):bolt(prefix+' saddle rivet',x,y+s*.9,zz,'gunmetal',parent,r=.32)

def undercast(prefix,parent,length,y):
    s=1 if y>0 else -1
    line(prefix+' brake supply pipe',[(3,y,14),(length*.4,y,14),(length*.43,y,12),(length-3,y,12)],.4,'black_plastic',parent)
    for x in range(6,int(length)-5,14):
        profile(prefix+' cast frame shoulder',[(x-4,5),(x-4,10),(x-2,12),(x+4,12),(x+5,6),(x+2,4)],y-s*.15,y+s*.6,'black_plastic',parent,bevel=.18)
        side_hatch(prefix+' spring pocket',x,9,6,4,y+s*.7,'black_plastic',parent)
        for z in (7.8,8.8,9.8):line(prefix+' spring rib',[(x-2,y+s*1.15,z),(x+2,y+s*1.15,z)],.25,'black_plastic',parent)
        for xx in (x-3.1,x+3.8):bolt(prefix+' cast fastener',xx,y+s*.8,11.7,'black_plastic',parent,.4)

def side_details(prefix,parent,length,y,style):
    s=1 if y>0 else -1
    yy=y+s*.7
    if style=='tender':
        box(prefix+' grey cast side',(length/2,y,26),(length-3,1.3,22),'gunmetal',parent,.7)
        pipebank(prefix,parent,3,length*.60,yy,21)
        pipebank(prefix+' top return',parent,4,length-4,yy,31)
        for z in (20,24,28):
            line(prefix+' vertical feed',[(6,yy+s*.4,z),(12,yy+s*.4,z),(15,yy+s*.4,z+1)],.32,'gunmetal',parent)
        side_hatch(prefix+' rear maintenance hatch',length*.80,27,15,15,yy,'gunmetal',parent)
        line(prefix+' lower vertical valve',[(length*.55,yy+1*s,19),(length*.55,yy+1*s,31),(length*.65,yy+1*s,31)],.60,'gunmetal',parent)
        for x in (8,15,22,29):bolt(prefix+' valve',x,yy,31.5,'gunmetal',parent,.42)
        wheelbank(prefix+' wheels',[11,29],8,7,y+s*1.4,parent,rod=False)
        wheel(prefix+' small rear wheel',49,6.5,3.3,y+s*1.4,parent,spokes=6)
        line(prefix+' lower curved frame',[(3,y+s*2,5),(7,y+s*2,2.8),(34,y+s*2,2.8),(40,y+s*2,7),(56,y+s*2,7)],.5,'black_plastic',parent,1.1)
        for x in (6,20,39,56):side_hatch(prefix+' lower box',x,15,5,4,y+s*1.5,'black_plastic',parent)
    elif style=='mid_front':
        box(prefix+' grey upper cassette',(35,y,28),(67,1.3,19),'gunmetal',parent,.6)
        for j in range(3):
            box(prefix+f' long horizontal casting {j}',(33,y+s*.8,24+j*4.5),(63,1.9,3.8),'gunmetal',parent,.45)
        for x in (10,48,64):
            line(prefix+' panel join',[(x,y+s*1.82,20),(x,y+s*1.82,36)],.18,'black_recess',parent)
        wheelbank(prefix+' wheels',[12,30,55],6,3.5,y+s*1.0,parent,rod=False)
        undercast(prefix,parent,71,y+s*1.7)
        for x in range(7,67,11):side_hatch(prefix+' axle casing',x,14.5,7.3,5.2,y+s*1.4,'black_plastic',parent)
    elif style=='mid_back':
        side_hatch(prefix+' rod recess',32,28,57,17,y,'red_recess',parent)
        for z in (24.5,31):
            box(prefix+f' short rounded housing {z}',(19,y+s*2,z),(17,4.1,5.4),'gunmetal',parent,.95)
            box(prefix+' thin return casing',(43,y+s*.7,z),(30,1.4,1.5),'gunmetal',parent,.28)
        box(prefix+' left housing mounting block',(6,y+s*.8,28),(7,2.8,15),'gunmetal',parent,.7)
        line(prefix+' long inlet',[(4,y+s*1.8,35.2),(59,y+s*1.8,35.2),(61,y+s*1.8,31)],.48,'gunmetal',parent)
        wheelbank(prefix+' wheels',[12,30,50],5.8,3.6,y+s*1.3,parent,rod=False)
        undercast(prefix,parent,65,y+s*1.8)
        for x in (7,22,44,58):
            line(prefix+' suspension casting',[(x-3,y+s*1.8,13),(x,y+s*1.8,10),(x+4,y+s*1.8,13)],.65,'black_plastic',parent)
    elif style=='rear':
        box(prefix+' silver window belt',(length/2,y,28),(length-4,1.4,16.8),'gunmetal',parent,.35)
        # Window recesses, border rail and narrow mullions, all actual relief.
        for x in range(9,int(length)-3,10):
            side_hatch(prefix+' window',x,28.5,8.8,12.4,y+s*.8,'gunmetal',parent)
        for z in (20.4,36.0):box(prefix+' belt rim',(length/2,y+s*1.1,z),(length-3,.6,.7),'silver_paint',parent,.15)
        wheelbank(prefix+' wheels',[12,25,56,69],6,4.0,y+s*1.2,parent,rod=False)
        undercast(prefix,parent,LENGTHS[3],y+s*1.6)
        for x in range(7,int(length)-3,11):side_hatch(prefix+' underframe casting',x,14,7.8,5,y+s*1.2,'black_plastic',parent)
    # White paint is a close-fitting thin band, not a separate thick plank.
    box(prefix+' white running band',(length/2,y+s*1.6,18.8),(length-2,.12,2.1),'white_paint',parent,.05)
    for x in range(5,int(length)-1,8):bolt(prefix+' band recessed dot',x,y+s*1.72,18.9,'black_plastic',parent,.22)
    if s>0:
        # Reverse photographs show screw wells that the display side does not have.
        for x in (length*.25,length*.78):
            cylinder(prefix+' reverse recessed screw well',(x,y+s*1.82,27),2.1,.13,'black_recess',parent,axis=(0,1,0),segments=32)
            cylinder(prefix+' screw in well',(x,y+s*1.95,27),.8,.12,'screw',parent,axis=(0,1,0),segments=24)
            line(prefix+' screw slot',[(x-.50,y+s*2.04,27),(x+.5,y+s*2.04,27)],.12,'black_recess',parent)

def locomotive(parent):
    L=80
    chassis('A ',parent,L,35,roller_xs=(16,42))
    # The generic end crossmember is replaced by the shared internal bearing
    # web below; leaving both would block the fixed tongue during rotation.
    for obj in list(parent.children):
        if obj.name.startswith('A  crossmember 77'):bpy.data.objects.remove(obj,do_unlink=True)
    # Round the inside rear corner about the shared axis. Outer decorative
    # wheel relief lies outside B's side wall; the load-bearing frame needs a
    # genuine swept clearance through intermediate angles.
    arc=[(60+19*math.cos(a),20+19*math.sin(a)) for a in [(-math.pi/2)*i/48 for i in range(49)]]
    cut=profile('A pivot clearance cutter',[(60,-10),(90,-10),(90,20)]+arc,-25,25,'scarlet',parent,bevel=0)
    for o in list(parent.children):
        if o.name.startswith(('A  side structural rail','A  black side casting','A  crossmember 77')):
            duplicate=cut.copy();duplicate.data=cut.data.copy();bpy.context.collection.objects.link(duplicate)
            boolean_cut(o,duplicate)
    bpy.data.objects.remove(cut,do_unlink=True)
    # Boiler: swept circular nose followed by a subtly squared shoulder.
    rings=[]
    for x,r in [(0,15.1),(1,16.6),(6,17.0),(27,17.0),(32,16.2),(35,14.9)]:
        rings.append([(x,r*math.sin(a),23.5+r*math.cos(a)) for a in [2*math.pi*i/80 for i in range(80)]])
    sweep_rings('A continuous red boiler',rings,'scarlet',parent)
    cylinder('A red round nose',(0,0,23.5),15.1,1.0,'scarlet',parent,axis=(1,0,0),segments=80,bevel=.28)
    ring('A white frontal paint ring',(-.64,0,23.5),16.2,13.9,.28,'white_paint',parent,axis=(1,0,0),n=96)
    for j in range(15):
        angle=2*math.pi*j/15
        yy=15.03*math.sin(angle);zz=23.5+15.03*math.cos(angle)
        cylinder('A collar moulded rivet',(-.91,yy,zz),.33,.22,'white_paint',parent,axis=(1,0,0),segments=20,bevel=.07)
    for angle in (.65,2.35,3.9,5.5):
        line('A collar segment join',[(-.805,rr*math.sin(angle),23.5+rr*math.cos(angle)) for rr in (14.1,16.0)],.075,'gunmetal',parent)
    # Curved white shoulder bands follow the same boiler, with crown left red.
    for s in (-1,1):
        verts=[];faces=[]
        for x in (1,6,18,27,32,34):
            r={1:16.6,6:17.,18:17.,27:17.,32:16.2,34:15.333}[x]+.12
            for j in range(16):
                a=s*(.67+j/15*.55);verts.append((x,r*math.sin(a),23.5+r*math.cos(a)))
        for k in range(5):
            for j in range(15):faces.append((k*16+j,k*16+j+1,(k+1)*16+j+1,(k+1)*16+j))
        mesh(f'A curved white boiler shoulder {s}',verts,faces,'white_paint',parent,smooth=True)
    cylinder('A chimney stem',(15,0,42),3.1,5.2,'scarlet',parent,segments=48)
    cylinder('A chimney flared lip',(15,0,44.7),4.1,1.3,'scarlet',parent,segments=48,bevel=.5)
    cylinder('A chimney recessed top',(15,0,45.4),2.9,.08,'red_recess',parent,segments=48)
    cylinder('A steam dome',(31,0,40),3.4,3.8,'scarlet',parent,segments=48,bevel=1)
    cylinder('A front lamp housing',(-.8,0,39),1.45,2.3,'scarlet',parent,axis=(1,0,0),segments=32)
    cylinder('A front lamp dark lens',(-2,0,39),1.18,.2,'black_plastic',parent,axis=(1,0,0),segments=32)
    ring('A lamp rim',(-2.08,0,39),1.28,1.12,.15,'silver_paint',parent,axis=(1,0,0),n=40)
    profile('A worn amber lamp marking',[(-.75,38.8),(-.55,39.6),(0,39.1),(.55,39.6),(.75,38.8),(.3,38.15),(-.3,38.15)],-2.16,-2.11,'eyes',parent,plane='YZ',bevel=.04)
    # Steam machinery behind the red boiler.
    cross=[(-16.5,16),(-16.5,32),(-15.7,35),(-12.5,37),(-8,38),(8,38),(12.5,37),(15.7,35),(16.5,32),(16.5,16)]
    machinery=profile('A rear grey machinery body',cross,34,79,'gunmetal',parent,plane='YZ',bevel=.5)
    # The front-video pivot is inside this housing, not at the car-end seam.
    # A hollow internal bearing pocket admits the fixed tongue from B.
    cavity=box('A bearing pocket cutter',(65,0,18),(32,26,36),'scarlet',parent,0)
    boolean_cut(machinery,cavity)
    bearing=cylinder('A cross shaft bore cutter',(60,0,20),BORE_RADIUS,40,'scarlet',parent,axis=(0,1,0),segments=48,bevel=0)
    boolean_cut(machinery,bearing)
    box('A internal rotating bearing web',(55.5,0,20),(3,28,4),'gunmetal',parent,.35)
    for y in (-10,-6,6,10):
        line('A crown raised steam line',[(36,y,38.1),(51,y,38.1),(55,y,39),(77,y,39)],.55,'gunmetal',parent,1.2)
    for x in (45,62,75):
        line('A curved crown strap',[(x,-16,33),(x,-12,37.5),(x,-8,38.7),(x,8,38.7),(x,12,37.5),(x,16,33)],.6,'gunmetal',parent,1)
    for s in (-1,1):
        y=s*17.2
        pipebank(f'A {s}',parent,37,78,y,26)
        for j in range(3):
            line('A front feed return',[(34,y,25+j*2.4),(42,y,25+j*2.4),(45,y,23+j*2.4),(48,y,23+j*2.4)],.42,'gunmetal',parent,1)
        for x,z in ((46,34),(64,20),(72,21)):
            cylinder('A valve cap',(x,y+s*.8,z),1.0,1.0,'gunmetal',parent,axis=(0,1,0),segments=24)
        for zz in (20.8,23.1):line('A long valve pipe',[(36,y,zz),(60,y,zz),(66,y,zz+2),(79,y,zz+2)],.55,'gunmetal',parent)
        for x in (44,62,75):box('A transverse saddle',(x,y+s*.5,30),(1.4,1.2,14),'gunmetal',parent,.22)
        side_hatch('A rear square valve',69,27,14,13,y+s*.9,'gunmetal',parent)
        # Front red inset plate with a rounded stepped border and rivets.
        outline=[(3,23),(3,32),(8,35),(30,35),(32,32),(32,22),(15,22),(12,20),(4,20)]
        profile('A red side cast panel',outline,y-s*.6,y+s*.25,'scarlet',parent,bevel=.5)
        line('A side fine silver panel rim',[(x,y+s*.4,z) for x,z in outline+[outline[0]]],.19,'gunmetal',parent,.8)
        for z in (23,26,29,32,35):bolt('A front vertical rivets',32,y+s*.6,z,'gunmetal',parent,.38)
        side_hatch('A black front service hatch',16,12,23,14,y+s*.6,'black_plastic',parent)
        for xx in (7,14,22):
            profile('A front raised mould channel',[(xx,5.5),(xx+1,4.5),(xx+2.3,5.5),(xx+2.3,13),(xx,13)],y+s*.9,y+s*1.6,'black_plastic',parent,bevel=.2)
        line('A squared lower hatch border',[(4,y+s*1.9,7),(4,y+s*1.9,16),(12,y+s*1.9,16),(14,y+s*1.9,18),(27,y+s*1.9,18),(27,y+s*1.9,11)],.48,'black_plastic',parent)
        side_hatch('A small lower squared casting',29,7.2,7,7,y+s*1.0,'black_plastic',parent)
        cylinder('A lower cast boss',(29,y+s*1.8,7.2),1.6,.5,'black_plastic',parent,axis=(0,1,0),segments=28)
        for zz in (18.8,20.3,21.7):line('A thin lower pipe',[(2,y+s*.9,zz),(14,y+s*.9,zz),(16,y+s*.9,zz-.8),(30,y+s*.9,zz-.8)],.32,'black_plastic',parent,.4)
        line('A black stepped pipe',[(3,y+s*1.1,20),(20,y+s*1.1,20),(20,y+s*1.1,18),(30,y+s*1.1,18)],.46,'black_plastic',parent)
        for x in (6,12,25,30):bolt('A front black cast bolt',x,y+s*1.3,18,'black_plastic',parent,.4)
        stripe=[(35,16.8),(45,24),(79,24),(79,20.8),(48,20.8),(39,14),(35,14)]
        profile('A stepped white running stripe',stripe,y+s*1.55,y+s*1.70,'white_paint',parent,bevel=.12)
        for x,z in ((37,16),(42,20),(48,22.5),(55,22.5),(63,22.5),(71,22.5),(77,22.5)):
            bolt('A stripe dot',x,y+s*1.83,z,'black_plastic',parent,.25)
        wheelbank('A driving wheel',[42,58,74],8.7,7.8,y+s*.8,parent)
        if s>0:
            for x,z in ((22,29),(57,30)):
                cylinder('A reverse screw recess',(x,y+s*1.7,z),2.3,.14,'black_recess',parent,axis=(0,1,0),segments=32)
    profile('A black pilot buffer',[(-8,3),(-8,5),(0,9),(6,9),(8,2)],-21,21,'black_plastic',parent,bevel=.5)
    for s in (-1,1):cylinder('A buffer round',(-6,s*17,7.4),2.3,3.5,'black_plastic',parent,axis=(1,0,0),segments=32)
    for y in range(-16,17,4):line('A pilot raised rib',[(-7,y,4.8),(-1,y,8.8)],.4,'black_plastic',parent)
    # Supplementary front photograph: circular handwheel with crossed spokes.
    ring('A raised nose handwheel',(-.88,0,23.5),3.65,3.08,.55,'scarlet',parent,axis=(1,0,0),n=64)
    for s in (-1,1):
        line('A handwheel crossed spoke',[(-1.11,-3.1,23.5-s*3.1),(-1.11,3.1,23.5+s*3.1)],.24,'scarlet',parent)
        line('A handwheel outside cast ear',[(-.86,s*3.1,26.6),(-.86,s*4.4,27.9)],.28,'scarlet',parent)
    cylinder('A handwheel central spindle',(-1.18,0,23.5),.47,.15,'scarlet',parent,axis=(1,0,0),segments=24)
    line('A front header plate rim',[(-.88,-4.5,30),(-.88,4.5,30),(-.88,4.5,32),(-.88,-4.5,32),(-.88,-4.5,30)],.34,'scarlet',parent,.4)
    profile('A front header shallow recess',[(-4,30.45),(4,30.45),(4,31.55),(-4,31.55)],-.74,-.56,'red_recess',parent,plane='YZ',bevel=.2)
    for zz in (17.2,28):
        line('A front door cast hinge',[(-.84,-7.7,zz),(-.84,-11.1,zz)],.35,'scarlet',parent)
        cylinder('A front door hinge barrel',(-.97,-9.4,zz),.45,1.1,'scarlet',parent,axis=(0,0,1),segments=24)
    line('A nose lower vertical casting',[(-.70,0,10.5),(-.70,0,18.5),(-.70,1.5,20)],.18,'scarlet',parent)
    for a in (-1,1):
        line('A front side inset',[(-.66,a*8,21),(-.66,a*8,25)],.15,'red_recess',parent)
        line('A black curved front side brace',[(5,a*18.7,14),(3,a*18.7,24),(1,a*18.7,29),(-1,a*17.3,29)],1.15,'black_plastic',parent,1)

def tender(parent):
    L=64;chassis('B ',parent,L)
    box('B underbody closing skin',(32,0,14.1),(58,31,1.8),'scarlet',parent,.6)
    box('B underside coupling cover',(32,0,12.8),(24,16,1.4),'black_plastic',parent,.7)
    for x in (1.4,62.6):
        box('B structural end wall',(x,0,25),(2.6,32,24),'scarlet',parent,.45)
    for s in (-1,1):
        box('B structural side wall',(L/2,s*16.3,25),(L-2,2.4,21),'scarlet',parent,.5)
        side_details(f'B {s} ',parent,L,s*17.5,'tender')
    roof_section('B continuous roof shell',parent,1,63,35,39)
    profile('B raised roof cab',[(39,39),(42,42),(59,42),(62,39)],-12.4,12.4,'scarlet',parent,bevel=.7)
    box('B small roof recess',(49,0,42.15),(10,9,.3),'red_recess',parent,.35)
    for y in (-11,11):line('B roof longitudinal ridge',[(5,y,39.2),(31,y,39.2),(35,y,40)],.55,'scarlet',parent)

def middle(parent):
    L=138;chassis('C+D ',parent,L)
    box('MID underbody closing skin',(69,0,14.1),(132,31,1.8),'scarlet',parent,.6)
    for s in (-1,1):
        box('MID red side wall',(L/2,s*16.4,26),(L-2,2.8,24),'scarlet',parent,.55)
        side_details(f'C {s} ',parent,71,s*17.6,'mid_front')
        bay=empty(f'D relief bay {s}',parent,(72,0,0));side_details(f'D {s} ',bay,65,s*17.6,'mid_back')
    roof_section('MID continuous roof',parent,1,137,35.6,38.2)
    profile('MID stepped roof front',[(-0.,37),(0,42),(8,42),(12,39),(27,39),(32,36)],-15,15,'scarlet',parent,bevel=.65)
    profile('MID rear crown housing',[(77,38),(81,42),(90,42),(96,38)],-14,14,'scarlet',parent,bevel=.75)
    for x in (20,68,103):
        box('MID top raised console',(x,0,39),(11,22,1.9),'scarlet',parent,.65)
        side_hatch('MID rooflike side insert',x,34,8,4,-18,'gunmetal',parent)
    for y in (-12,12):line('MID long roof rails',[(33,y,38.4),(66,y,38.4),(70,y,36.5)],.65,'scarlet',parent)
    # Lower carrier locating recess for the folded roof/head support.
    box('MID carrier seat',(133,0,36.6),(7,22,2.4),'red_recess',parent,.4)
    box('MID end cap and head support',(137.2,0,20),(1.6,33,36),'scarlet',parent,.4)
    for y in (-8.6,8.6):box('MID latch guide',(133,y,38.5),(6,1.5,3.4),'scarlet',parent,.3)

def rear(parent,carrier):
    L=82;chassis('E ',parent,L,roller_xs=(11,76))
    for s in (-1,1):
        box('E hollow shell wall',(L/2,s*16.9,25),(L-2,2.2,24),'scarlet',parent,.6)
        side_details(f'E {s} ',parent,L,s*18,'rear')
    # The actual roof becomes the external back after the rear car folds.
    # User step photos 2/3 retain the wheel bands on the inside of the fold.
    for x,w in ((2,2),(81.2,1.4)):
        box('E hollow end web',(x,0,25),(w,33,23),'scarlet',parent,.6)
    box('E cavity floor',(41,0,4),(76,31,1.2),'scarlet',parent,.4)
    lid=profile('E moving roof carrier',[(0,-13),(7,-16),(81,-16),(85,-12),(85,12),(81,16),(7,16),(0,13)],-.3,1.5,'scarlet',carrier,plane='XY',bevel=.65)
    bore=cylinder('carrier neck bore cutter',(60,0,.6),2.05,4,'scarlet',carrier,segments=64,bevel=0)
    boolean_cut(lid,bore)
    for y in (-12,12):box('E carrier roof rail',(45,y,2.0),(69,1.6,1.6),'scarlet',carrier,.45)
    box('E roof handle',(36,0,2.3),(13,10,2.2),'scarlet',carrier,.75)
    for y in (-12,12):box('E head platform locating support',(55,y,4),(7,3,8),'scarlet',carrier,.4)
    for y in (-12,12):box('E extended carrier hinge ear',(0,y,37),(9,3.6,4),'scarlet',parent,.6)
    side_hatch('E tail coupler plaque',78,11,5,7,-18.7,'black_plastic',parent)
    box('E black tail connector',(85,0,7),(8,19,6),'black_plastic',parent,.7)
    box('E tail coupling slot',(88,0,10.08),(3,8,.15),'black_recess',parent,.2)

def hinge(prefix,parent,center,axis=(0,1,0),width=33,r=3.6,moving=None):
    x,y,z=center
    # Three real knuckles with a common through pin. Geometry grouped with
    # the parent here, while the child is attached to the same centre.
    for shift,span in ((-width*.39,width*.22),(0,width*.42),(width*.39,width*.22)):
        pos=Vector(center)+Vector(axis)*shift
        part=ring(prefix+' knuckle',pos,r,BORE_RADIUS,span,'scarlet',parent,axis=axis,n=32)
        if shift==0 and moving:
            bpy.context.view_layer.update();world=part.matrix_world.copy()
            part.parent=moving;part.matrix_basis=moving.matrix_world.inverted() @ world
    cylinder(prefix+' steel through pin',center,PIN_RADIUS,width+1.0,'screw',parent,axis=axis,segments=32)
    for sign in (-1,1):
        pos=Vector(center)+Vector(axis)*sign*(width/2+.7)
        cylinder(prefix+' pin end',pos,1.5,.6,'screw',parent,axis=axis,segments=24)

def train(master):
    mid=empty('MID_car',master,(144,0,0));middle(mid)
    ff=empty('JOINT_front_fold',mid,(FRONT_SECTION,0,FRONT_AXIS_HEIGHT));front_section(mid,ff,cut=FRONT_SECTION)
    t=empty('TENDER_car',ff,(-64-FRONT_SECTION,0,-FRONT_AXIS_HEIGHT));tender(t)
    for y in (-12.9,12.9):box('MID front bearing web',(FRONT_SECTION+2.5,y,40),(5,3,8),'scarlet',mid,.45)
    # Offset connection leaf: preserves straight-train dimensions while bringing
    # the folded chest up to the middle-car top. It is not a sliding body swap.
    for y in (-11,11):box('FRONT offset connection leaf',(-FRONT_SECTION/2,y,-2.5),(FRONT_SECTION+2,4,2.4),'scarlet',ff,.55)
    # New front video: the hinge lies within A's rear machinery casting. The
    # fixed B tongue enters that pocket; the shared shaft is not the shell seam.
    # Keep every straight-train body position unchanged when moving the pivot.
    lf=empty('JOINT_locomotive_fold',ff,(-84-FRONT_SECTION,0,20-FRONT_AXIS_HEIGHT));l=empty('LOCOMOTIVE_car',lf,(-60,0,-20));locomotive(l)
    for y in (-8,8):
        box('B shared front bearing tongue',(-10,y,20),(24,3,5),'scarlet',t,.5)
    rf=empty('JOINT_rear_fold',mid,(142,0,-2))
    for y in (-12,12):box('MID rear folding clevis extension',(138,y,2),(9,3.5,7),'scarlet',mid,.55)
    rs=empty('REAR_connector_frame',rf,(0,0,22));r=empty('REAR_car',rs,(0,0,-20))
    carrier_mount=empty('CARRIER_roof_frame',r,(-4,0,39))
    carrier=empty('JOINT_head_carrier',carrier_mount)
    rear(r,carrier)
    head_mount=empty('HEAD_neck_mount',carrier,(60,0,-3.5));head_mount.rotation_euler.y=math.pi
    flip=empty('JOINT_head_flip',head_mount)
    box('HEAD rotating mounting plate',(0,0,-.9),(30,28,1),'scarlet',flip,.4)
    cylinder('HEAD turning neck',(0,0,-3),2.0,3.6,'scarlet',flip,axis=(0,0,1),segments=64,bevel=.05)
    h,doors,face=head(flip);h.rotation_euler.z=-math.pi/2;h.scale=(.82,.82,.82)
    hinge('FRONT ',mid,(FRONT_SECTION,0,FRONT_AXIS_HEIGHT),**{'width':HINGES['front']['width'],'r':HINGES['front']['radius']},moving=ff)
    hinge('LOCO ',t,(-20,0,20),**{'width':HINGES['locomotive']['width'],'r':HINGES['locomotive']['radius']},moving=lf)
    hinge('REAR ',mid,(142,0,-2),**{'width':HINGES['rear']['width'],'r':HINGES['rear']['radius']},moving=rf)
    ring('rear connector locating boss',(0,0,0),8.5,3.0,3,'scarlet',rs,axis=(1,0,0))
    cylinder('rear connector pin',(0,0,0),2.8,9,'screw',rs,axis=(1,0,0))
    hinge('CARRIER ',r,(-4,0,39),**{'width':HINGES['carrier']['width'],'r':HINGES['carrier']['radius']},moving=carrier)
    for obj in (ff,lf,rf,carrier,flip,*doors):
        obj['role']='independent revolute joint; all attached parts retain identity'
    return dict(mid=mid,front=ff,loco=lf,rear=rf,connector=rs,carrier=carrier,flip=flip,head=h,doors=doors,face=face)

def set_pose(master,a,front=0,loco=0,rear=0,carrier=0,flip=90,doors=90,stand=0):
    for key,angle in [('front',front),('loco',loco),('rear',rear),('carrier',carrier)]:
        a[key].rotation_euler.y=math.radians(angle)
    a['flip'].rotation_euler.z=math.radians(flip)
    from door_mechanism import angle
    a['doors'][0].rotation_euler.z=math.radians(angle(-1,doors))
    a['doors'][1].rotation_euler.z=math.radians(angle(1,doors))
    ang=math.radians(stand);master.rotation_euler.y=ang
    master.location=-(Matrix.Rotation(ang,3,'Y') @ Vector((1.44,0,0)))+Vector((0,0,.08))

def animate(master,a):
    keys=[(1,{}),(16,{}),(48,dict(front=180)),(72,dict(front=180,loco=-90)),
          (96,dict(front=180,loco=-90)),
          (126,dict(front=180,loco=-90,rear=180,stand=-90)),
          (153,dict(front=180,loco=-90,rear=180,carrier=-180,stand=-90)),
          (174,dict(front=180,loco=-90,rear=180,carrier=-180,flip=0,stand=-90)),
          (190,dict(front=180,loco=-90,rear=180,carrier=-270,flip=0,stand=-90)),
          (200,dict(front=180,loco=-90,rear=180,carrier=-270,flip=0,doors=10,stand=-90)),
          (240,dict(front=180,loco=-90,rear=180,carrier=-270,flip=0,doors=10,stand=-90))]
    for frame,pose in keys:
        set_pose(master,a,**pose)
        for obj in (master,a['front'],a['loco'],a['rear'],a['carrier'],a['flip'],*a['doors']):
            obj.keyframe_insert(data_path='rotation_euler',frame=frame)
        master.keyframe_insert(data_path='location',frame=frame)
    bpy.context.scene.frame_start=1;bpy.context.scene.frame_end=240
    for name,frame in [('STRAIGHT TRAIN',1),('front fold',48),('locomotive fold',72),('front seated',96),('rear fold',126),('carrier',153),('head',174),('FOLDED / HEAD OPEN',200)]:
        bpy.context.scene.timeline_markers.new(name,frame=frame)

