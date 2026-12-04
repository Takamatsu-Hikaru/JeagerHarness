import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
from math import radians, sin, cos
import bpy
from shots.l9_sweep.transfer_rail import mount

# Pier locations triangulated from the 2991, 2995, 3001, 3005 and 3015 views.
PIER_AZ = -37.4
PIER_ROOT = 833
FASCIA_START = -31.1
FASCIA_RADIUS = 1077


def xyz(r, a, z, t=0):
    c,s = cos(radians(a)),sin(radians(a))
    return (r*c-t*s, r*s+t*c,z)


def build_dock():
    ivory = sr.mat.hull_white("pier sun bleached enamel",wear=.18,panel=2.8)
    pale = sr.mat.paint("pier cream repairs", (.62,.61,.51),rough=.33)
    alloy = sr.mat.paint("pier magnesium",(.28,.31,.29),rough=.27)
    dark = sr.mat.paint("pier charcoal",(.046,.066,.06),rough=.34)
    brown = sr.mat.paint("pier gasket",(.13,.115,.077),rough=.48)
    deck_offset = -70
    def box(label, size,r,a,z,t,mat,bevel=.35):
        z += deck_offset
        return sr.geo.box(label,size,xyz(r,a,z,t),rot=(0,0,a),bevel=bevel,mat=mat)

    for lane in [-16,16]:
        box("pier longitudinal keel",(222,11,22),PIER_ROOT+108,PIER_AZ,24,lane,alloy,1.2)
        for i,(l,h) in enumerate([(48,23),(53,27),(46,26),(40,19)]):
            r=PIER_ROOT+25+52*i
            box("service finger plated shoulder",(l,12,h),r,PIER_AZ,29,lane,ivory,1.6)
            box("service finger inset",(l*.52,3,4),r,PIER_AZ,34,lane+(5.5 if lane>0 else -5.5),dark)
            box("raised edge",(l*.84,2,2.1),r,PIER_AZ,30+h/2,lane+2,pale)
            box("registration panel",(3,1.2,6),r-9,PIER_AZ,26,lane+(6 if lane>0 else -6),brown)
    for i in range(6):
        r=PIER_ROOT+10+i*35
        box("cross tie",(4,38,6),r,PIER_AZ,20,0,dark)
    # Broadside curved beam in front of the fly-through, interrupted at its west end.
    deck_offset = -63
    for j in range(10):
        a=FASCIA_START+(j+.5)*1.65
        span=FASCIA_RADIUS*radians(1.65)
        box("dock fascia backed channel",(19,span+1,29),FASCIA_RADIUS,a,41,0,alloy,1.1)
        box("ivory fascia cassette",(22,span-.45,22),FASCIA_RADIUS+1,a,54,0,ivory,1.25)
        box("shadow skirt",(19,span-1,6),FASCIA_RADIUS-1,a,36,0,dark)
        box("cap rail",(8,span-.9,2.8),FASCIA_RADIUS+4,a,65,0,pale)
        for t in [-7,2,10]:
            box("fascia narrow ribs",(1.1,1.2,8),FASCIA_RADIUS+12.1,a,49,t,pale)
        for k in range(4):
            # Flush inspection covers with narrow latches, varied by service bay.
            t=-10+k*6.5
            if (j+k)%3:
                box("fascia access plate",(1.4,4.8,3.1+j%4),FASCIA_RADIUS+12.2,a,58.4,t,ivory,.12)
                box("latch",(1.6,2.8,.6),FASCIA_RADIUS+12.3,a,57.1,t,brown,.08)
        if j%3!=2:
            box("service hatch",(1.2,span*.51,6.5),FASCIA_RADIUS+12.2,a,57,0,alloy,0.3)
        if j%3 in (0,2):
            box("fascia top lid",(15,19,1.8),FASCIA_RADIUS-1,a,65.5,1,alloy)
            box("hinged ivory panel",(13,11,2.5),FASCIA_RADIUS-1,a,66,3,ivory)
        if j%3==0:
            box("crosswalk to hoop",(179,8,9),FASCIA_RADIUS-93,a,37,0,alloy)
    # Outboard undercroft fills the opening view below the transverse beam.
    for a in (-32,-28.5,-22.5,-17):
        r=FASCIA_RADIUS-39
        box("undercroft deep pylon",(36,52,230),r,a,-82,0,dark,3)
        for z in (-153,-112,-34,14):
            box("pylon stepped skirt",(41,56,6),r,a,z,0,alloy)
        for t in (-24,-9,18,24):
            box("pylon vertical channel",(3,1.8,186),r+18,a,-83,t,alloy)
        sr.geo.tube("bulkhead stay",xyz(r,a,-198),xyz(r+6,a+2.8,-36),4,verts=8,mat=dark)
    for a in (-36,-33.1,-29,-25):
        r=FASCIA_RADIUS-100
        box("shadowed underdeck plant",(123,52,44),r,a,-31,0,dark,3)
        for t in (-18,-5,12):
            box("maintenance doors",(2.2,10,27),r+61.5,a,-35,t,alloy,1.0)
        box("service gallery lip",(9,57,3),r+64,a,-46,0,alloy,.3)
        for t in (-25,-16,0,16,25):
            box("gallery posts",(1,1,7),r+66,a,-42,t,alloy,.1)
        box("gallery rail",(1.2,55,1),r+66,a,-38,0,pale,.1)
    deck_offset = 0
    # Pairs of elevated diagonal members cross open foil bays. Wider bolted heels
    # on the outer rail catch the grazing sun along the roll.
    for i in range(15):
        a=-62+4.6*i
        for side in (-1,1):
            p=xyz(698,a,-13,side*13)
            q=xyz(788,a+.45,19,side*2.5)
            sr.geo.tube("plated foil brace",p,q,3.1 if side==1 else 2.4,verts=6,mat=pale)
            sr.geo.tube("brace return",p,xyz(789,a+.45,-9,side*2.5),1.9,verts=6,mat=alloy)
        box("twin fillet bolting plate",(13,12,9),787,a+.45,15,0,alloy)
        box("rail slide",(9,8,2),787,a+.45,20,0,ivory)
        if i%4 in (0,1):
            box("maintenance tray",(16,19,5),755,a,3,5,dark)
    for i in range(13):
        a=-39+i*2.9
        box("inner rail vertical apron",(8,40,24),810,a,0,0,ivory,.65)
        for t in (-14,-4,6,16):
            box("apron hinge strap",(1.6,.85,19),814,a,0,t,alloy,.12)
            box("lower strip",(1.6,7.5,2.2),814,a,-7,t,pale,.2)
        box("inner rail shadow seam",(9,1.3,24),810,a,0,12,dark)
        if i%2==0:
            r=827+i%3*7
            box("deep dock pier",(28,32,179),r,a,-90,0,dark,2)
            for z in [-145,-80,-25]:
                box("foundation collar",(31,35,7),r,a,z,0,alloy)
            sr.geo.tube("underdeck diagonal",xyz(818,a,-17),xyz(r,a+3,-130),2.1,verts=8,mat=alloy)


def build_cabin(station):
    # Three thick, recessed light boxes on the broad end of a transfer cabin.
    root=bpy.data.objects.new("Windowed transfer cabin",None)
    bpy.context.scene.collection.objects.link(root)
    shell=sr.mat.paint("cabin graphite green",(.095,.142,.14),rough=.33)
    edge=sr.mat.paint("cabin machined metal",(.37,.43,.40),rough=.27)
    trim=sr.mat.paint("cabin black rubber",(.018,.030,.036),rough=.45)
    stripe=sr.mat.paint("cabin sill ochre",(.38,.25,.077))
    glass=sr.mat.emit("window blue haze",(.14,.49,.59),1.24)
    glow=sr.mat.emit("window inner scatter",(.65,.94,1.0),2.95)
    def part(name,size,loc,mat,b):
        obj=sr.geo.box(name,size,loc,bevel=b,mat=mat)
        obj.parent=root
    part("cabin pressure shell",(10.6,3.8,6.4),(0,.32,-3.3),shell,.82)
    part("cabin raised roof",(8.0,.38,5.2),(-.4,2.23,-3.2),edge,.26)
    part("cabin sill",(10.3,.40,1.4),(0,-1.38,-.42),edge,.16)
    part("cabin stripe",(9.8,.17,.21),(0,-1.67,-.34),stripe,.06)
    part("upper weatherseal",(9.8,.16,.35),(0,1.43,-.02),edge,.07)
    for j,(x,w) in enumerate([(-3.13,3.45),(.54,2.65),(3.67,2.1)]):
        part("window stepped bezel",(w+.38,2.27,.70),(x,0,.08),trim,.35)
        part("window ceramic rim",(w+.11,1.88,.36),(x,0,.50),edge,.30)
        part("frosted viewport",(w,1.59,.25),(x,0,.67),glass,.26)
        for side in [-1,1]:
            part("pane light",(w*.83,.51,.18),(x,.33*side,.79),glow,.15)
    for j in range(6):
        part("roof vent",(.17,.12,1.35),(1.0+.4*j,2.45,-2.7),trim,.04)
    for x in (-3.3, 3.3):
        part("cabin dock mounting shoe", (1.45, 1.25, 3.0),
             (x, -2.12, -2.0), trim, .12)
    mount(root, station, shell)
