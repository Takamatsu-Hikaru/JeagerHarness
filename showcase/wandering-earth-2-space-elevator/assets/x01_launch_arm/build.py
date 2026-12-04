import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
from pathlib import Path
from mathutils import Vector
import bpy, math
from tools.sfm_scaffold import load
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'shots/x01_gantry'))
from construction import Layout

def mast():
    pts,d=L.trace('pylon.shell')
    L.plate('Cast spine',pts,d,.76,dark,.045)
    pts,d=L.trace('pylon.edge',99.05)
    for a,b in zip(pts,pts[1:]):
        L.strap('Rolled outer lip',a,b,d,11,steel,.24)
    pts,d=L.trace('pylon.web',99.41)
    for a,b in zip(pts,pts[1:]):
        L.strap('Cast web',a,b,d,9,steel,.42)
    for a,b,w in [((457,62),(482,258),10),((483,254),(548,248),10),((478,271),(551,261),5),
                  ((490,-12),(458,75),11),((546,60),(565,280),8),((528,301),(534,367),14)]:
        L.strap('Return flange',a,b,99.18,w,steel,.27)
    q,d=L.trace('pylon.cover',98.55)
    L.plate('Bolted ochre shroud',q,d,.36,ochre,.035)
    for x,y in ((562,9),(619,16),(578,129),(625,120),(540,116),(550,202),(554,272)):
        L.facepin('Cover stud',x,y,d-.07,3.1,bright)
        L.facepin('Recessed hex',x,y,d-.083,1.3,dark)
    for x,y in ((588,78),(613,77)):
        L.strap('Access hatch seam',(x-8,y-14),(x+6,y-13),98.52,1.5,dark)
        L.strap('Access hatch seam',(x-8,y-14),(x-6,y+5),98.52,1,dark)
    L.label('UEG / 02 SERVICE',594,35,98.49,4.8,dark)
    L.label('HYDRAULIC SYSTEM',594,42,98.49,2.6,dark)
    for a,b in [((579,142),(590,319)),((597,144),(611,316)),((614,227),(638,351))]:
        L.strap('Lower slide guide',a,b,99.15,11,steel,.32)
    L.plate('Rear sliding beam',[(574,142),(620,130),(634,306),(587,337)],99.84,.5,dark,.035)
    for shift in (19,0):
        shape=[(588+shift,226),(605+shift,225),(625+shift,247),(628+shift,329),(598+shift,344)]
        L.plate('Deep telescoping guide fin',shape,99.08+shift*.016,.38,blue,.035)
        L.strap('Guide exposed edge',shape[1],shape[2],99.03+shift*.016,3,steel)
    L.plate('Inclined load bracket',[(622,213),(647,199),(671,211),(712,283),(685,305),(661,286)],99.51,.58,blue,.055)
    L.plate('Bellcrank rear flank',[(640,308),(691,286),(726,330),(714,378),(669,388),(646,354)],99.30,.52,dark,.04)
    L.strap('Bellcrank rim',(650,348),(678,373),99.21,6,steel)

def rams():
    for i,key in enumerate(('boom.ram_near','boom.ram_far')):
        pts,d=L.trace(key,98.13+i*.17)
        a,b=map(Vector,pts); v=b-a
        depth=lambda u: d+u*(99.12-d)
        L.pipe('Polished piston',a,b,d,7.2,bright,depth(1))
        for lo,hi,r,m in [(0,.12,11,dark),(.1,.16,9,steel),(.52,.96,11.5,steel),(.55,.59,12,bright),(.9,1,12,dark)]:
            L.pipe('Barrel or gland',a+v*lo,a+v*hi,depth(lo),r,m,depth(hi))
        off=Vector((-9,2))
        L.pipe('Pressure line',a+v*.15+off,b+off,depth(.15)-.05,2.1,bright,depth(1)-.05)
        for u,pt in enumerate((a,b)):
            x,y=pt
            dd=depth(u)
            L.plate('Clevis cheek',[(x-15,y-15),(x+7,y-17),(x+16,y-5),(x+12,y+14),(x-14,y+15)],dd-.14,.19,dark,.035)
            L.facepin('Clevis annulus',x,y,dd-.22,10,steel)
            L.facepin('Ground axle face',x,y,dd-.27,6.5,steel)
            L.facepin('Axle retaining screw',x+1,y,dd-.29,2.2,bright)
    for i in range(3):
        for a,b in zip([(580+i*5,153),(596+i*5,189),(641+i*5,264)],[(596+i*5,189),(641+i*5,264),(681+i*5,288)]):
            L.pipe('Return hose',a,b,99.25,2,dark)

def knuckle():
    pts,d=L.trace('boom.link',98.64)
    L.plate('Elbow paired cheek',pts,d,.46,blue,.055)
    a=L.plate('Stiffening cheek',[(692,290),(768,311),(776,325),(750,338),(708,320)],98.51,.11,steel,.025)
    L.strap('Cheek bevel',(713,413),(772,339),98.52,8,steel,.07)
    for x,y,r in [(781,323,12),(713,409,12),(694,296,7),(766,348,4)]:
        L.facepin('Grease boss',x,y,98.43,r,dark); L.facepin('Pin cap',x,y,98.40,r*.66,steel)
    for i in range(3):
        L.pipe('Braided elbow hose',(790+i*3,316),(790+i*4,347),98.39,1.6,dark)
        L.pipe('Braided elbow hose',(790+i*4,347),(781+i*4,371),98.39,1.6,dark)
    for a,b in [((700,302),(821,288)),((781,324),(826,294)),((550,335),(686,293))]:
        L.pipe('Tie bar',a,b,99.43,4.3,steel)
    q,d=L.trace('boom.yoke',99.50)
    for a,b,w in [(q[0],q[1],15),(q[1],q[2],14),(q[2],q[3],12),(q[3],q[4],12),(q[4],q[5],14),(q[5],q[0],14),
                  (q[0],q[3],7),(q[1],q[5],6)]:
        L.strap('Open fork spar',a,b,d,w,dark,.42)
    for x,y in [(711,440),(780,372),(784,393)]:
        L.rect('Bearing case',x-14,y-11,x+18,y+11,98.91,steel,.20)
        for j in range(3): L.rect('Cast fin',x-13,y-9+j*7,x+18,y-7+j*7,98.84,dark)
    L.rect('Base mounting shoe',693,504,806,516,99.16,dark,.35)

def header():
    pts,d=L.trace('roof.strut')
    L.strap('Rear diagonal brace',*pts,d,17,dark,.31)
    for i in range(3):
        y=15+i*15
        L.pipe('Valve manifold',(-70,y-18),(465,y+9),99.65,6+i,steel)
    for i in range(7):
        x=i*77-38
        L.pipe('Pipe coupling',(x,33),(x+6,33),99.61,10,dark)
        pts=[(x,52),(x+10,57),(x+28,63),(x+49,62),(x+66,54)]
        for a,b in zip(pts,pts[1:]): L.pipe('Hanging hoses',a,b,99.91,2.6,dark)

if __name__=='__main__':
    sr.scene.reset('x01_gantry')
    cam,_=load('x01_gantry')
    L=Layout(cam)
    blue=sr.mat.paint('Ram | blue-grey enamel',(.037,.053,.060),.43,.55)
    dark=sr.mat.hull_grey('Ram | recessed channel',.014,.63)
    steel=sr.mat.paint('Ram | worn edges',(.035,.047,.051),.49,.58)
    bright=sr.mat.metal_bright('Ram | ground metal',.24)
    ochre=sr.mat.paint('Ram | ochre access cover',(.40,.35,.218),.64,.65)
    previous=set(bpy.data.objects)
    mast(); rams(); knuckle(); header()
    coll=sr.geo.collection('x01_launch_arm',sorted(set(bpy.data.objects)-previous,key=lambda o:o.name))
    for name,pt in L.lines['anchors'].items():
        key,index=name.rsplit('.',1)
        if key in L.used:
            d=L.used[key]
            if key.startswith('boom.ram_'):
                d=(99.12 if index=='1' else d)-.27
            coll['anchor:'+name]=list(L.p(*pt,d))
    sr.asset.save(coll,'x01_launch_arm')
