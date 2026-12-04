"""SEV-02 gantry, frames 0..53. Run through tools/bl.sh after building x01_launch_arm."""
import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
from pathlib import Path
import json
import math
import random
import bpy
from mathutils import Vector, Matrix
from tools.sfm_scaffold import load
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(HERE))
from construction import Layout

SUN=(54,0,58)
LOOK=dict(key=5.7, haze=.64, sky_strength=.44, fog=.00015, grade_strength=.54,
          glow=.24, vignette=.11, grain=.012, exposure=.06,haze_rgb=(.37,.48,.43))
# Screen coordinates are on source frame zero. Independent depths keep the layers ordered
# over the sideways camera move. Scale follows the arbitrary SfM coordinate system.
CREW=[(838,525,87,158),(988,499,74,175),(1013,454,73,173),(1123,460,81,186),
      (1179,538,101,157),(1168,395,54,147),(1065,356,40,116),(736,563,64,174)]
LOCKERS=[(796,331,873,453),(901,370,957,459),(1170,386,1237,475),(1241,346,1314,490)]
STEAM_INLET=(89,266,100.03)
STEAM_OUTLET=(569,366,99.70)
STEAM_SUN=(.97,.94,.70)
STEAM_SHADE=(.31,.48,.40)
# Image x/y, depth, projected width/height, thickness, density, fill, lobe size in metres.
STEAM_CROWNS=[
    (7,352,100.82,170,301,1.34,3.5,1.42,1.35),
    (120,304,100.70,232,184,1.40,3.95,1.44,1.54),
    (211,270,100.44,100,113,1.12,3.5,1.38,.91),
    (367,270,100.73,169,189,1.50,4.3,1.47,1.48),
    (414,225,100.59,155,82,1.05,3.7,1.4,1.10),
    (390,318,99.81,214,156,1.32,4.4,1.65,1.68),
    (477,317,99.87,135,86,1.08,4.1,1.5,1.04),
    (513,351,99.79,149,76,1.04,2.25,.60,1.08),
]
# Shadowed and remote layers are softer in the film than the crests.
STEAM_LAYERS=[
    (207,426,100.41,374,239,1.46,4.4,.12,True,0),
    (412,437,100.39,402,238,1.53,4.3,.16,True,0),
    (379,405,99.26,216,158,.98,1.12,.47,True,7),
    (39,475,100.34,299,240,1.55,4.1,.36,True,0),
    (253,353,99.46,328,129,1.25,6.0,.07,True,26),
    (310,405,99.81,216,176,1.22,4.6,.18,True,8),
    (83,373,99.91,145,233,1.20,4.0,1.20,False,0),
    (270,258,101.43,120,109,1.27,4.6,.055,True,0),
    (582,366,99.68,235,89,1.06,2.5,.38,True,-6),
    (766,13,102.62,249,295,1.35,3.3,1.45,False,0),
    (877,23,102.70,218,320,1.45,3.8,1.48,False,0),
    (1056,46,102.48,191,277,1.45,3.2,1.4,False,0),
]
MATERIALS={
 'near':(.021,.031,.033),'iron':(.053,.066,.066),'edge':(.14,.16,.148),'teal':(.038,.089,.082),
 'glass':(.034,.052,.048),'glassrim':(.094,.118,.102),'beam':(.27,.29,.23),'cream':(.54,.48,.314),
 'ink':(.058,.060,.046),'pit':(.051,.091,.081),'yard':(.107,.100,.061),'walk':(.142,.135,.081),
 'pale':(.72,.73,.588),'far':(.236,.253,.198),'shutter':(.014,.021,.018),'safety':(.55,.383,.104)}
def wall():
    body=sr.mat.paint('SEV weathered ivory',(.435,.406,.242),.80,.63)
    L.rect('Launch vehicle / ribbed side',-120,-75,665,265,102.65,body,1.2)
    for y in range(-22,310,5):
        L.strap('Corrugation valley',(93,y),(507,y-3),102.56,1.05,M['beam'],.027)
    for x in range(175,615,72): L.pipe('Panel joint',(x,-30),(x+3,288),102.48,1.15,M['ink'])
    for x,y in [(177,156),(271,201),(415,170),(224,233)]:
        L.strap('Embossed panel fold',(x,y+30),(x+20,y),102.47,1.3,M['beam'])
        L.strap('Fold return',(x+20,y),(x+48,y),102.47,1.2,M['beam'])
    for x,y in [(276,191),(178,174),(110,176)]:
        L.plate('Service port',[(x-4,y+7),(x-3,y),(x+2,y-3),(x+6,y+1),(x+6,y+17),(x-4,y+20)],102.40,.10,M['edge'])
    pts,d=L.trace('hull.plate',102.39)
    L.plate('Identification panel',pts,d,.06,body)
    for a,b in zip(pts,pts[1:]+pts[:1]): L.pipe('Panel rebate',a,b,d-.02,.9,M['ink'])
    for txt,x,y,h in [('SEV-02',351,129,24),('JRB UEG-G/E09A',351,153,9),('G-190',303,193,5),('PRESSURIZED SYSTEM',210,115,3.3)]:
        lettering=L.label(txt,x,y,102.34,h,M['ink'])
        if txt=='SEV-02': lettering.scale.x=.90
    for x,y,r in [(74,90,23),(96,134,12),(117,150,10)]:
        L.pipe('Header valve body',(x-88,y-2),(x+40,y),101.39,r,M['iron'])
        for off in (-32,-28,17,32): L.pipe('Valve flange',(x+off,y),(x+off+3,y),101.27,r+2,M['edge'])
    L.plate('Equipment housing',[(41,116),(135,110),(155,131),(155,174),(55,182)],101.68,.22,M['iron'])
    L.plate('Header return housing',[(-21,13),(160,9),(180,55),(153,80),(127,91),(95,101),(76,174),(38,165),(-12,131)],101.55,.54,M['near'],.06)
    L.rect('Manifold bracket',84,141,118,231,101.61,M['iron'],.21)
    for x in (26,87):
        L.pipe('Vertical supply bend',(x,94),(x+5,212),101.84,8,M['edge'])
        for y in (162,184): L.pipe('Pipe gland',(x+2,y),(x+3,y+4),101.69,9,M['beam'])
    for i in range(4):
        L.strap('Roof beam',(115+i*94,-29),(143+i*94,39),100.09,13,M['iron'],.33)
        L.plate('Roof girder gusset',[(111+i*94,-13),(151+i*94,35),(164+i*94,34),(149+i*94,-9)],100.03,.28,M['near'])
    L.plate('Overhead transfer deck',[(-80,-90),(499,-84),(454,24),(399,35),(251,31),(179,56),(78,67),(-62,58)],100.72,.73,M['iron'])
    for j in range(6): L.rect('Housing louvre',89,123+6*j,144,125+6*j,101.64,M['edge'])
    L.rect('Plant fascia',414,-95,1390,354,104.25,M['far'],1.6)
    L.plate('White inclined fairing',[(518,-95),(580,-83),(796,95),(771,145),(633,132)],103.28,.8,M['pale'])
    L.strap('Fairing seam',(578,-38),(765,124),103.18,5,M['glassrim'])
    L.plate('Receiving station roof',[(1004,-31),(1148,-24),(1322,21),(1322,158),(1223,139),(1131,102)],103.27,.4,M['pale'],.03)
    L.plate('Station fascia',[(1090,44),(1320,65),(1320,146),(1127,108)],103.03,.28,M['cream'])
    for text,x,y,h in [('UEG / 03',1227,41,6),('SPACE ELEVATOR',1216,96,6)]:
        L.label(text,x,y,102.98,h,M['glassrim'])
    L.facepin('Winged seal',1210,76,102.96,5,M['glassrim'])
    for sign in [-1,1]:
        L.strap('Seal wing',(1210,77),(1210+sign*22,71),102.94,3.7,M['glassrim'])
    for x in (980,1324):
        sr.kit.truss_beam(L.p(x,150,103.5),L.p(x-9,-42,103.5),.29,seed=x,bays=6,name='Bay roof derrick')
    for x in range(750,1450,118):
        L.rect('Distant siding',x,242,x+115,312,102.83,M['far'])
        for y in range(250,307,5): L.rect('Vent louvre',x+3,y,x+111,y+1.7,102.78,M['glassrim'])
    for y in [232,239,248]: L.pipe('Service main',(700,y),(1365,y+6),102.67,1.8,M['beam'])
    # Open undercroft and equipment on the far apron, seen over the crew's heads.
    rng=random.Random(47)
    for x in range(761,1390,47):
        w=rng.randint(22,41); y=rng.randrange(282,304); h=rng.randrange(15,31)
        L.rect('Palletized pump',x,y,x+w,y+h,100.94,M['glassrim'])
        L.rect('Pump weather hood',x-1,y-2,x+w+3,y+1,100.90,M['beam'])
        for xx in (x+3,x+w-4): L.rect('Pump corner strip',xx,y+1,xx+2,y+h,100.88,M['far'])
    for x in (858,911,1216,1299):
        L.strap('Loading-lane fence',(x,344),(x+6,275),100.83,4,M['glassrim'])
        L.pipe('Fence rail',(x,293),(x+49,284),100.79,1.4,M['beam'])
    for side in (882,1207):
        for j in range(5):
            x=side+j*(4 if side<1000 else -4); y=348-j*9
            L.strap('Lane divider post',(x,y),(x+1,y-38),100.72+j*.06,2.2,M['edge'])
            L.plate('Divider screen',[(x,y-36),(x+4,y-43),(x+3,y-19),(x-1,y-13)],100.77+j*.06,.06,M['glassrim'])
    L.rect('Far checkpoint',945,316,982,338,100.73,M['far'])
    L.rect('Checkpoint sign',947,320,980,327,100.69,M['glass'])
    for x in (758,941,1108,1251):
        L.strap('Undercroft brace',(x,245),(x+18,219),102.36,4,M['glassrim'])
    for j in range(10):
        L.strap('Far access stair',(1213+j*7,322-j*5),(1252+j*7,327-j*5),101.96,3,M['beam'])
    # Paneled station fascia catches the sky from the right.
    for x in (1090,1190,1260):
        L.strap('Fascia seam',(x,44),(x+12,111),102.99,1.25,M['glassrim'])
    L.plate('Dock roof overhang',[(1070,8),(1141,18),(1174,46),(1121,42)],102.99,.35,M['pale'])
    for x,y in [(1095,-13),(1135,-14),(1168,-9),(1300,106)]:
        L.strap('Bay roof railing',(x,y),(x+2,y+32),103.01,2.1,M['glassrim'])
    L.strap('Bay roof guard header',(1075,-5),(1186,4),103.00,2.7,M['glassrim'])

def bridge():
    old=set(bpy.context.scene.objects)
    roof,d=L.trace('bridge.roof',101.61); sill,_=L.trace('bridge.sill',d)
    (x,y),(x2,y2)=roof
    base=sill[0][1]
    L.plate('Bridge / dark glass',[(x,y),(1400,y2),(1400,base+4),(x,base)],d+.065,.38,M['glass'])
    for a,b in ((roof[0],(1400,y2)),(sill[0],(1400,base+4))):
        L.strap('Pale bridge chord',a,b,d-.10,8,M['beam'],.18)
    L.pipe('Roof flashing',(x-6,y-2),(1395,y2-2),d-.13,2.4,M['pale'])
    L.strap('Lower shadow chord',(x,base+6),(1400,base+10),d,4,M['iron'])
    for j in range(16):
        xx=x+j*45
        L.rect('Window mullion',xx,y+3,xx+2.4,base-2,d-.03,M['glassrim'])
        L.strap('Diagonal window brace',(xx+2,y+6 if j%2==0 else base-8),(xx+43,base-8 if j%2==0 else y+6),
                d-.035,2.8,M['glassrim'],.035)
        if j%5==3:
            L.strap('Skylight reflection',(xx+11,y+16),(xx+26,y+40),d-.055,1.6,M['beam'],.018)
            L.strap('Second reflection',(xx+15,y+16),(xx+28,y+37),d-.060,.9,M['glassrim'],.018)
        if j%3==0:
            L.pipe('Rear handrail glimpse',(xx+6,base-12),(xx+39,base-11),d-.025,.7,M['glassrim'])
    L.plate('Sliding nose',[(x-61,y-4),(x-2,y-4),(x+9,y+3),(x+9,base-1),(x-4,base+7),(x-57,base+2)],d-.04,.32,M['cream'])
    for k in range(2): L.rect('Door inset',x-51+29*k,y+5,x-35+29*k,base-3,d-.1,M['glassrim'])
    for k in range(2): L.rect('Door windows',x-48+29*k,y+9,x-40+29*k,y+40,d-.14,M['glass'])
    before=set(bpy.context.scene.objects)-old
    root=bpy.data.objects.new('Retracting pedestrian bridge',None); bpy.context.collection.objects.link(root)
    for obj in before: obj.parent=root
    L.anchors({'bridge.roof','bridge.sill'})
    for name in L.lines['anchors']:
        if name.startswith('bridge.'): bpy.data.objects['anchor:'+name].parent=root
    # Translate rigidly on the horizontal slide; measured on the left jamb, independent of pan.
    doc=json.loads((HERE/'LINES.json').read_text())['frames']
    for frame in doc:
        f=int(frame); ax,ay=doc[frame]['lines']['bridge.roof']['pts'][0]
        wp=L.p(x,y,d)
        px0,_,_=sr.proj.project(cam,f,wp)
        px1,_,_=sr.proj.project(cam,f,wp+L.right)
        root.location=L.right*((ax-px0)/(px1-px0))
        root.keyframe_insert(data_path='location',frame=f)
    sc.frame_set(0)
    pts,d=L.trace('lamp.head')
    a,b=pts
    for end in [a,b]:
        L.rect('Lamp head',end[0]-1 if end==a else end[0]-20,end[1],end[0]+23 if end==a else end[0],end[1]+10,d,M['iron'])
    L.pipe('Lamp yoke',a,b,d+.03,2.0,M['edge'])
    L.pipe('Lamp post',(844,118),(845,355),d,2.1,M['edge'])
    for x in (1177,1321):
        L.strap('Fixed gate pier',(x,111),(x-8,320),101.2,12,M['glassrim'],.35)

def deck():
    # The deck lip runs obliquely up the frame. The side of the pit shows through the steam.
    L.rect('Pit in shade',-120,258,1360,715,103.14,M['pit'],.4)
    for coords in [[(255,632),(863,304),(865,304),(775,632)],[(775,632),(865,304),(896,302),(839,632)],
                   [(839,632),(896,302),(1365,288),(1385,645)]]:
        L.apron('Work apron',coords,M['yard'],.05)
    L.apron('Near walking lane',[(742,590),(979,316),(1170,316),(1066,590)],M['walk'],.028)
    for x in range(775,1420,75):
        L.apron('Concrete expansion joint',[(x,602),(x+65,309),(x+66.1,309),(x+1.4,602)],M['edge'],.012)
    for x in range(908,1320,14):
        L.apron('Threshold hazard hatch',[(x,484),(x+2.4,484),(x+6.4,490),(x+4,490)],M['safety'],.008)
    for x,y in ((821,482),(947,479),(1196,486)):
        L.apron('Ramp landing',[(x,y),(x+43,y+1),(x+42,y+5),(x-2,y+4)],M['safety'],.004)
    for x,y in ((987,494),(1022,483),(1143,489),(1171,534),(840,523)):
        L.apron('Black rubber strip',[(x,y),(x+13,y+.2),(x+12,y+2),(x-1,y+1.8)],M['iron'],.001)
    pts,d=L.trace('apron.rail',98.79)
    a,b=map(Vector,pts)
    for j in range(7):
        u=j/6; q=a.lerp(b,u)
        L.pipe('Deck lip upright',q,q+Vector((0,121)),d,1.8,M['beam'])
    for j in (0,13,35,58,82,105):
        L.pipe('Pit handrail',a+Vector((0,j)),b+Vector((0,j)),d,2.7 if j==0 else 1.25,M['beam'])
    L.plate('Walkway side in shadow',[(281,563),(583,420),(583,571),(275,663)],99.34,.13,M['teal'])
    q,d=L.trace('apron.splash',98.83)
    L.plate('Safety parapet',q,d,.19,M['iron'],.02)
    for j in range(2):
        x=580+j*44; y=390-j*19
        L.plate('Parapet panel',[(x,y),(x+39,y-16),(x+39,y+40),(x,y+58)],d-.06,.03,M['yard'])
        L.strap('Parapet cap',(x-2,y),(x+41,y-18),d-.11,4,M['beam'])
        L.strap('Parapet pale belt',(x,y+72),(x+41,y+53),d-.08,13,M['beam'])
    pts,ld=L.trace('locker.door',99.39)
    for idx,(x,y,x1,y1) in enumerate(LOCKERS):
        if idx==1: x,y=pts[0]; x1,y1=pts[2]
        d=ld+.04*idx
        case=M['edge'] if idx in (0,2) else M['cream']
        L.rect('Cabinet casing',x-4,y-6,x1+4,y1+4,d+.05,case,.38)
        L.plate('Cabinet roof',[(x-4,y-6),(x+7,y-13),(x1+13,y-11),(x1+4,y-6)],d+.07,.04,M['beam'])
        L.plate('Cabinet side',[(x1+4,y-5),(x1+13,y-10),(x1+11,y1-7),(x1+3,y1+4)],d+.1,.06,M['edge'])
        L.rect('Shutter door',x,y,x1,y1,d,M['near'] if idx==0 else M['shutter'])
        for xx in range(int(x+4),int(x1),5 if idx else 60):
            L.rect('Shutter corrugation',xx,y+2,xx+1.2,y1-2,d-.02,M['iron'])
        L.strap('Recessed door track',(x-2,y+2),(x-2,y1),d-.04,2.6,M['edge'])
        for j in range(3):
            L.rect('Lift cover fastener',x1+5,y+6+j*23,x1+7,y+10+j*23,d-.045,M['ink'])
        L.rect('Door inventory plate',x+3,y-5,x+16,y-1,d-.035,M['far'])
        if idx in (1,2):
            L.plate('Locker access ramp',[(x,y1),(x1,y1),(x1-5,y1+21),(x-15,y1+17)],d-.08,.04,M['cream'])
        if idx==0:
            L.rect('Open maintenance bay',x+3,y+4,x1-3,y1-3,d-.10,M['shutter'])
            L.rect('Bay inner lip',x+1,y+1,x1-1,y+7,d-.16,M['edge'])
            L.strap('Bay side flange',(x1-2,y),(x1-4,y1),d-.18,3,M['cream'])
            for j in range(3):
                L.rect('Bay header vent',x+5+j*20,y+2,x+17+j*20,y+7,d-.19,M['glassrim'])
    for x,y in [(982,357),(1086,359)]:
        for xx in [x,x+62]:
            L.pipe('Turnstile upright',(xx,y),(xx-2,y+111),99.96,2.5,M['iron'])
        L.rect('Entry gate lintel',x-2,y,x+64,y+10,99.84,M['edge'])
        L.label('ACCESS  //  02',x+30,y+5,99.79,3.1,M['pale'])
        for xx in [x+5,x+44]:
            L.pipe('Gate scanner hood',(xx,y-1),(xx+12,y-1),99.78,3.3,M['iron'])
            L.facepin('Gate sensor',xx+6,y+2,99.70,1.5,M['glass'])
        for xx in [x,x+61]: L.rect('Gate lower pillar',xx-2,y+69,xx+3,y+110,99.84,M['iron'])
    L.plate('Turnstile kiosk',[(1049,396),(1077,397),(1074,469),(1081,479),(1045,477),(1051,432)],99.26,.17,M['cream'])
    L.rect('Kiosk terminal',1053,399,1074,411,99.18,M['near'])
    for y,w in [(416,11),(424,8),(431,7),(444,5),(463,9)]:
        L.rect('Kiosk controls',1061-w/2,y,1061+w/2,y+2,99.16,M['ink'])
    for i,(x,y) in enumerate([(861,454),(679,488),(657,516),(1280,470)]):
        cargo=sr.kit.cargo_cube((.79,.37,.40),seed=i+4,loc=L.p(x,y,98.45),name='Stacked transit case')
        for slot in cargo.material_slots:
            if slot.material and any(tag in slot.material.name.lower() for tag in ('hull','white','foil')):
                slot.material=M['edge']
    for x,y,w in [(790,529,113),(911,542,107),(1005,481,94),(1165,541,123)]:
        L.plate('Teal wind screen',[(x,y),(x+w,y+4),(x+w-1,y+55),(x-2,y+51)],97.83,.08,M['teal'])
        for xx in (x,x+w): L.pipe('Wind screen foot',(xx,y),(xx-1,y+68),97.75,2.1,M['iron'])
        L.pipe('Screen cap',(x,y),(x+w,y+4),97.72,2.2,M['near'])
    for x,y in [(924,480),(1160,484),(908,535)]:
        L.pipe('Walking lane guide',(x,y),(x-2,y+43),98.35,1.6,M['iron'])
        L.rect('Stanchion foot',x-6,y+42,x+5,y+44,98.31,M['near'])

def tower_platform():
    pts,d=L.trace('tower.leg',98.40)
    a,b=map(Vector,pts)
    for side in (0,-31):
        L.pipe('Tower chord',a+Vector((side,-100)),b+Vector((side,0)),d,1.9,M['iron'])
    # Open lattice. The tower is nearly vertical in image but tilted relative to the camera plane.
    for j in range(14):
        u=(j-2)/12; v=(j-1)/12
        q=a+(b-a)*u; r=a+(b-a)*v
        for start,end in ((q,r+Vector((-31,0))),(q+Vector((-31,0)),r),(q,q+Vector((-31,0)))):
            L.pipe('Tower lattice',start,end,d+.01,1.05,M['iron'])
    # A racetrack guard is seen almost side-on, with an open back and a deep front toe board.
    def arc(t,h=0):
        return (118+171*math.cos(t),498+37*math.sin(t)-12*math.cos(t)-h)
    path=[arc(2*math.pi*i/44) for i in range(45)]
    L.plate('Observation deck',path[:-1],97.72,.14,M['edge'])
    for i in range(44):
        t1=2*math.pi*i/44; t2=2*math.pi*(i+1)/44
        towards=math.sin((t1+t2)/2)
        dd=97.48 if towards>=0 else 98.65
        for h,r in [(70,2.3),(42,1.75),(16,1.55),(-3,3.2)]:
            L.pipe('Platform rolled rail',arc(t1,h),arc(t2,h),dd,r,M['iron'])
        if i%4==0:
            L.pipe('Platform stanchion',arc(t1,-4),arc(t1,70),dd,2.1,M['iron'])
        if towards>=0:
            L.plate('Platform edge skirt',[arc(t1),arc(t2),arc(t2,-17),arc(t1,-17)],97.55,.13,M['iron'])
    for x in (47,80,201,238,271): L.strap('Cantilever upright',(x,501),(x-5,602),98.21,7,M['iron'],.17)
    for a,b in [((-9,515),(109,543)),((119,544),(215,517)),((220,520),(272,488))]:
        L.strap('Outer structural channel',a,b,97.29,6.1,M['near'],.16)
    for x in (38,68,100,234,254):
        L.strap('Basket kickplate clip',(x,512 if x<120 else 488),(x-1,529 if x<120 else 509),97.23,3.3,M['edge'])
    for i in range(7):
        t=.12+i*.20
        L.strap('Raised curb rib',arc(t,-20),arc(t,26),97.41,6.5,M['near'],.14)
    for y in (521,536):
        L.strap('Support frame',(-28,y-13),(125,y+7),97.40,5,M['near'])
        L.strap('Outrigger',(125,y+7),(269,y-15),97.44,5.7,M['iron'])
    L.pipe('Platform aerial',(138,465),(138,319),98.16,1.6,M['iron'])
    L.rect('Aerial splice box',135,332,143,352,98.12,M['edge'])
    L.plate('Observer instrument box',[(214,394),(265,390),(269,408),(214,414)],97.78,.11,M['edge'])
    for x in (222,238,252): L.facepin('Instrument dial',x,401,97.70,3.3,M['near'])

def people():
    # Use the standing, posed CC0 suits already built in the EVA library. Meshes retain the UV detail.
    with bpy.data.libraries.load(str(ROOT/'build/assets/eva_rig.blend'),link=False) as (src,dst):
        dst.meshes=sorted(n for n in src.meshes if n.startswith('EVA standing pressure suit'))
    suits=[m for m in dst.meshes if m]
    if not suits: raise RuntimeError('Standing meshes missing from eva_rig library')
    def workcloth(source,observer):
        mat=source.copy(); mat.name='Observer fatigues' if observer else 'Work suit / grey canvas'
        nt=mat.node_tree; new=nt.nodes.new; wire=nt.links.new
        bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
        base=bs.inputs['Base Color'].links[0].from_socket
        z=new('ShaderNodeSeparateXYZ'); wire(new('ShaderNodeTexCoord').outputs['Generated'],z.inputs[0])
        ramp=new('ShaderNodeValToRGB'); ramp.color_ramp.interpolation='EASE'
        colors=[(0,(.11,.12,.094)),(.15,(.20,.20,.144)),(.49,(.39,.36,.229)),(.54,(.105,.110,.080)),
                (.79,(.150,.151,.107)),(.85,(.235,.214,.147)),(.88,(.76,.76,.66))]
        if observer:
            colors=[(0,(.11,.122,.084)),(.15,(.38,.36,.247)),(.52,(.49,.44,.311)),(.57,(.22,.218,.15)),
                    (.81,(.45,.392,.254)),(.86,(.056,.074,.051)),(.95,(.056,.074,.051))]
        for j,(pos,col) in enumerate(colors):
            e=ramp.color_ramp.elements[j] if j<2 else ramp.color_ramp.elements.new(pos)
            e.position=pos; e.color=(*col,1)
        wire(z.outputs['Z'],ramp.inputs[0])
        dye=new('ShaderNodeMixRGB'); dye.blend_type='MULTIPLY'; dye.inputs[0].default_value=1
        wire(base,dye.inputs[1]); wire(ramp.outputs[0],dye.inputs[2]); wire(dye.outputs[0],bs.inputs['Base Color'])
        if not observer:
            helmet=new('ShaderNodeValToRGB'); helmet.color_ramp.elements[0].position=.889
            helmet.color_ramp.elements[1].position=.921
            wire(z.outputs['Z'],helmet.inputs[0]); coat=new('ShaderNodeMixRGB')
            wire(helmet.outputs[0],coat.inputs[0]); wire(dye.outputs[0],coat.inputs[1])
            coat.inputs[2].default_value=(.46,.46,.375,1); wire(coat.outputs[0],bs.inputs['Base Color'])
        return mat
    dyed={k:workcloth(suits[0].materials[0],k) for k in (True,False)}
    from assets.eva_rig.crew import point_bone
    before=set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(ROOT/'assets/_downloads/astronaut-in-spacesuit-rigged.glb'))
    imported=set(bpy.data.objects)-before
    rig=next(o for o in imported if o.type=='ARMATURE')
    cloth=next(o for o in imported if o.type=='MESH' and any(m.type=='ARMATURE' for m in o.modifiers))
    rig.animation_data_clear(); cloth.animation_data_clear()
    dec=cloth.modifiers.new('Apron garment detail','DECIMATE'); dec.ratio=.19
    walkers=[]
    for variant in range(3):
        dec.show_viewport=False
        for bone in rig.pose.bones: bone.matrix_basis=Matrix.Identity(4)
        bpy.context.view_layer.update()
        for sign,side in ((1,'Left'),(-1,'Right')):
            lead=sign*(variant-1)
            point_bone(rig,side+'Arm',side+'ForeArm',(sign*.27,.032*lead,1.06))
            point_bone(rig,side+'ForeArm',side+'Hand',(sign*.32,-.073+lead*.15,.82))
            point_bone(rig,side+'UpLeg',side+'Leg',(sign*.116,-.081-lead*.15,.54))
            point_bone(rig,side+'Leg',side+'Foot',(sign*.14,-lead*.21,.105))
        dec.show_viewport=True
        bpy.context.view_layer.update(); dg=bpy.context.evaluated_depsgraph_get()
        ev=cloth.evaluated_get(dg)
        me=bpy.data.meshes.new_from_object(ev,preserve_all_data_layers=True,depsgraph=dg)
        me.transform(ev.matrix_world)
        z=[v.co.z for v in me.vertices]
        me.transform(Matrix.Scale(1.9/(max(z)-min(z)),4)@Matrix.Translation((0,0,-min(z))))
        me.materials.clear(); me.materials.append(dyed[False])
        walkers.append(me)
    for ob in imported: bpy.data.objects.remove(ob,do_unlink=True)
    for i,(x,y,h,yaw) in enumerate([(190,480,202,85)]+CREW):
        mesh=suits[0].copy() if i==0 else walkers[i%3]
        mesh.materials[0]=dyed[i==0]
        obj=bpy.data.objects.new('Platform observer' if i==0 else 'Apron crew %02d'%i,mesh)
        sc.collection.objects.link(obj)
        # Keep feet on the ground and body vertical, with its height corrected for camera elevation.
        d=98.12 if i==0 else 98.96+(510-y)*.011+max(0,min((840-x)/70,1))*1.20
        obj.location=L.p(x,y,d)
        obj.rotation_euler.z=math.radians(yaw)
        factor=h*d/L.focal/(1.9*L.up.z)
        obj.scale=(factor*(.84 if not i else .98),factor*.89,factor)
        if i:
            start=obj.location.copy()
            for f,amount in [(0,0),(30,0),(42,.55),(53,1)]:
                obj.location=start+L.right*((i%3-1)*.09*amount)+L.up*(.08*amount)
                obj.keyframe_insert(data_path='location',frame=f)
    L.pipe('Observer pack antenna',(164,341),(155,306),97.77,1.2,M['near'])
    L.strap('Radio lanyard',(213,351),(220,369),97.24,2.1,M['ink'])
    L.strap('Handheld receiver',(214,349),(222,363),97.29,4.7,M['iron'])

def steam():
    # The scene compresses depth; these extents are measured on the frame-zero
    # construction plane, with thickness specified independently in scene units.
    facing=L.rotation@Matrix.Rotation(-math.pi/2,3,'X').to_quaternion()
    for i,(x,y,d,w,h,t,density,fill,lobe) in enumerate(STEAM_CROWNS):
        unit=d/L.focal
        bank=sr.fx.smoke_volume('Vent crown %02d'%i,L.p(x,y,d),(w*unit,t,h*unit),
                                 density,STEAM_SUN,drift=(.85,0,.26),ms=fill,
                                 kind='billow',lobe=lobe,seed=32+i*7,churn=.9)
        bank.rotation_mode='QUATERNION'
        bank.rotation_quaternion=facing
        steam_timing(bank)

    for i,(x,y,d,w,h,t,density,fill,shadow,tilt) in enumerate(STEAM_LAYERS):
        unit=d/L.focal
        rgb=STEAM_SHADE if shadow else STEAM_SUN
        bank=sr.fx.smoke_volume('Vent backing %02d'%i,L.p(x,y,d),(w*unit,t,h*unit),
                                 density,rgb,1.12,drift=(.71,0,.18),ms=fill,kind='bank',seed=61+i*7)
        bank.rotation_mode='QUATERNION'
        bank.rotation_quaternion=facing@Matrix.Rotation(math.radians(tilt),3,'Y').to_quaternion()
        steam_timing(bank)

    inlet=L.p(*STEAM_INLET)
    outlet=L.p(*STEAM_OUTLET)
    axis=outlet-inlet
    blast=sr.fx.smoke_volume('Vent blast / main nozzle',inlet.lerp(outlet,.5),
                             (axis.length,2.4,3.5),3.7,STEAM_SUN,
                             drift=(4.5,0,0),ms=.84,kind='jet',seed=5,lobe=1.27)
    blast.rotation_euler=axis.to_track_quat('X','Z').to_euler()
    steam_timing(blast)


def steam_timing(obj):
    # The source holds the opening image through frame 30; the steam then rolls
    # at normal speed with the camera and retracting bridge.
    for fc in obj.data.materials[0].node_tree.animation_data.drivers:
        fc.driver.expression=fc.driver.expression.replace('frame','(max(frame-30,0)+min(frame,30)*.035)')


def atmosphere():
    # Isolate distant sunlit architecture in the very shallow, long-lens reconstruction.
    # The extra bounce on those surfaces compensates for the compressed wall-to-crane spacing.
    architecture=bpy.data.collections.new('Distant concrete and cladding')
    for obj in sc.objects:
        if obj.name.startswith(('Station fascia','Receiving station','Fascia seam','Winged seal','Seal wing',
                                'Plant fascia','Service main','Far access','Loading-lane')):
            architecture.objects.link(obj)
    fill=sr.light.area('Overcast sky on far apron',L.p(1220,-290,92),L.p(1160,110,103),9,5200,(1,.96,.78))
    fill.light_linking.receiver_collection=architecture
    bpy.data.objects['look_sun'].data.angle=math.radians(10)
    nt=sc.node_tree; out=next(n for n in nt.nodes if n.type=='COMPOSITE')
    src=out.inputs[0].links[0].from_socket
    blur=nt.nodes.new('CompositorNodeBlur'); blur.filter_type='GAUSS'
    blur.size_x=1; blur.size_y=1
    nt.links.new(src,blur.inputs[0])
    mask=nt.nodes.new('CompositorNodeBoxMask'); mask.name='Source film aperture'
    mask.x=.5; mask.y=.5; mask.mask_width=1257/1280; mask.mask_height=1
    gate=nt.nodes.new('CompositorNodeMixRGB'); gate.inputs[1].default_value=(0,0,0,1)
    nt.links.new(mask.outputs[0],gate.inputs[0]); nt.links.new(blur.outputs[0],gate.inputs[2])
    nt.links.new(gate.outputs[0],out.inputs[0])

sc=sr.scene.reset('x01_gantry')
cam,cloud=load('x01_gantry')
sr.cam.set_keys(cam,json.loads((HERE/'cam_dense.json').read_text()))
L=Layout(cam)
M={name:sr.mat.paint('Gantry | '+name,rgb,.63,.39) for name,rgb in MATERIALS.items()}
sr.look.day(sc,SUN,**LOOK)
sc.frame_set(0)
arm=sr.asset.load('x01_launch_arm')
template=next(c for c in bpy.data.collections if c.get('sr_template')=='__src__x01_launch_arm')
for name in template.keys():
    if name.startswith('anchor:'): sr.proj.anchor(name[7:],template[name],parent=arm)
wall(); bridge(); deck(); tower_platform(); people(); steam(); atmosphere()
L.anchors(set(L.used)-{'bridge.roof','bridge.sill'})
# Concentrate the volume sampling on the camera-visible machinery layers.
sc.eevee.use_volume_custom_range=True
sc.eevee.volumetric_start=94
sc.eevee.volumetric_end=107
cam.data.dof.use_dof=True
cam.data.dof.focus_distance=99.4
cam.data.dof.aperture_fstop=2.4
sc.frame_set(0)
sr.scene.save(HERE/'scene.blend')
