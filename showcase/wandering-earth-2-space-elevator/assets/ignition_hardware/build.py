"""Rigid hardware for the low-angle ignition close-up, reconstructed in the f587 camera."""
import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr

import json
import math
from pathlib import Path
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
DOC = json.loads((ROOT / 'shots/x05_ignition/LINES.json').read_text(encoding='utf-8'))
FIRST = DOC['frames']['587']
LAST = DOC['frames']['659']
FAR = (648, 103, 10.85)
NEAR = (508, 198, 9.75)
NAME = 'ignition_hardware'
# Camera projection is cached once; rebuilding thousands of bolts needs no depsgraph queries.
def mapper(cam):
    basis = [sr.proj.unproject(cam,587,p,1.) for p in ((0,0),(1000,0),(0,1000))]
    return lambda x,y,d: (basis[0]+(basis[1]-basis[0])*(x/1000)+(basis[2]-basis[0])*(y/1000))*d
def L(name):
    return FIRST['lines'][name]['pts']
def material(name,rgb,rough=.55,wear=.4):
    return sr.mat.paint('ign_'+name,rgb,rough=rough,wear=wear)
def d_at(depth,x,y):
    return depth(x,y) if callable(depth) else depth
def mesh(name,points,faces,mats,indices=None):
    center=sum(points,Vector())/len(points)
    data=bpy.data.meshes.new(name)
    data.from_pydata([v-center for v in points],[],faces)
    data.update()
    obj=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(obj)
    obj.location=center
    for mat in mats:
        data.materials.append(mat)
    if indices:
        for f,i in zip(data.polygons,indices):
            f.material_index=i
    return obj
def slab(name, outline, depth, mat, thickness=.05, edge=None):
    p=[P(x,y,d_at(depth,x,y)) for x,y in outline]
    back=[P(x,y,d_at(depth,x,y)+thickness) for x,y in outline]
    n=len(p)
    faces=[tuple(range(n-1,-1,-1)),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    return mesh(name,p+back,faces,[mat,edge or mat],[0,1]+[1]*n)
def path(name,points,depth,radius,mat,round_corners=False):
    p=[P(x,y,d_at(depth,x,y)) for x,y in points]
    curve=bpy.data.curves.new(name,'CURVE')
    curve.dimensions='3D'
    curve.resolution_u=5
    curve.bevel_depth=radius
    curve.bevel_resolution=2
    if round_corners:
        seg=curve.splines.new('BEZIER')
        seg.bezier_points.add(len(p)-1)
        for v,co in zip(seg.bezier_points,p):
            v.co=co
            v.handle_left_type=v.handle_right_type='AUTO'
    else:
        seg=curve.splines.new('POLY')
        seg.points.add(len(p)-1)
        for v,co in zip(seg.points,p):
            v.co=(*co,1.)
    ob=bpy.data.objects.new(name,curve)
    bpy.context.collection.objects.link(ob)
    curve.materials.append(mat)
    return ob
def rail(name,profile,widths,depth,front,edge):
    vs=[]
    for i,(x,y) in enumerate(profile):
        a,b=profile[max(0,i-1)],profile[min(len(profile)-1,i+1)]
        dx,dy=b[0]-a[0],b[1]-a[1]
        w=widths[i] if isinstance(widths,list) else widths
        length=math.hypot(dx,dy)
        u,v=-dy*w/length,dx*w/length
        d=d_at(depth,x,y)
        # Front face sweeps across the visible edge, then turns into a deeper return.
        vs.extend([P(x-u*.44,y-v*.44,d+.028),P(x+u*.38,y+v*.38,d),P(x+u*.60,y+v*.60,d+.060)])
    fs=[]; mi=[]
    for i in range(len(profile)-1):
        for j in range(2):
            a=3*i+j; fs.append((a,a+3,a+4,a+1));mi.append(j)
    return mesh(name,vs,fs,[front,edge],mi)
def ellipse(cx,cy,rx,ry,n=48,phase=0):
    return [(cx+rx*math.cos(i*math.tau/n+phase),cy+ry*math.sin(i*math.tau/n+phase)) for i in range(n)]
def tray_depth(x,y):
    return 1/(1/12.60-.000010*(x-640)+.000032*y)
def housing():
    outer=L('tray.edge')
    outline=[*outer,(699,236),(633,303),(555,378),(545,329),(482,283),
             (399,255),(336,249),(307,222),(303,181)]
    slab('tray die formed body',outline,tray_depth,M['body'],.38,M['steel'])
    rail('rolled perimeter edge',outer,[9,10,11,12,12,11,9,6],lambda x,y:tray_depth(x,y)-.025,M['edge'],M['body'])
    rail('folded lip',L('tray.hem'),[10,10,8,5,4],lambda x,y:tray_depth(x,y)-.047,M['dark'],M['steel'])
    for i in (1,2,6,10):
        x=783+i*7; y=-14+i*4.9
        rail('tray bead %02d'%i,[(x,y),(x-3,y+7)],1.35,lambda x,y:tray_depth(x,y)-.10,M['edge'],M['dark'])
    # The box side turns towards the camera here. Its base runs down-left from the cropped top.
    def side_d(x,y): return tray_depth(x,y)-.24
    slab("tray left side return",[(294,85),(403,-8),(531,-17),(514,0),(421,66),(358,127),(328,161),(308,151),(299,131)],side_d,M['side'],.16,M['metal'])
    rail("tray plated side cap",[(293,85),(355,35),(410,-8)],8,lambda x,y:side_d(x,y)-.06,M['trim'],M['steel'])
    rail("tray left undercut",[(328,156),(343,128),(373,100),(439,42),(502,-5)],11,lambda x,y:side_d(x,y)-.10,M['body'],M['steel'])
    for i in range(14):
        x=315+i*9.0; y=97-i*7.1
        slab("left skirt lap %02d"%i,[(x,y),(x+7,y-5.4),(x+8,y+8),(x+3,y+17),(x-1,y+16)],
             lambda x,y:side_d(x,y)-.042,M['edge'] if i%4==0 else M['side'],.04,M['body'])
    for i in (0,3,4,8):
        x=771+i*10.5; y=140-i*8.8
        slab("tray corner castellations "+str(i),[(x,y),(x+8,y-7),(x+4,y-13),(x-4,y-7)],
             lambda x,y:tray_depth(x,y)-.09,M['side'],.035)
    # Diagonal reinforcement over the left lip, broad and chamfered near the mounting flange.
    slab('reinforcement knee',[(542,-13),(564,-8),(495,87),(484,96),(466,88),(468,78)],
         lambda x,y:tray_depth(x,y)-.46,M['trim'],.13,M['edge'])
    # Different faces of the perimeter catch the fire as the casting turns away at its shoulder.
    edge=[(752,182),(799,139),(847,97),(871,75),(880,63),(881,49),(875,32),(836,1)]
    rail('stamped shoulder outer ledge',edge,[4,5,5,7,8,8,5,3],lambda x,y:tray_depth(x,y)-.14,M['bronze'],M['body'])
    rail('stamped shoulder shadow channel',[(x-4,y-6) for x,y in edge],[4,4,5,6,6,6,5,2],
         lambda x,y:tray_depth(x,y)-.16,M['burnt'],M['side'])
    path('lower bezel seam',[(347,210),(390,236),(431,252),(472,261),(508,265),(550,259),(588,244),(618,227)],
         lambda x,y:tray_depth(x,y)-.045,.014,M['steel'],True)
def cradle():
    prof=L('cradle.outer')
    # Cubic, variable-width edge sweep. The arc and its tangent match at each station.
    w=[2,5,6,9,11,12,12,12,12,13,13,13,12,11,10,8,2]
    smooth=[];width=[]
    for i in range(len(prof)-1):
        a,b,c,e=[Vector(prof[max(0,min(j,len(prof)-1))]) for j in (i-1,i,i+1,i+2)]
        for j in range(4):
            t=j/4
            pos=(2*b+(-a+c)*t+(2*a-5*b+4*c-e)*t*t+(-a+3*b-3*c+e)*t**3)*.5
            smooth.append(tuple(pos))
            width.append(w[i]+t*(w[i+1]-w[i]))
    smooth.append(prof[-1]);width.append(w[-1])
    rail('open cradle flange',smooth,width,
         lambda x,y:tray_depth(x,y)-.48,M['flange'],M['bronze'])
    path('rolled bright lip on return',smooth[41:],lambda x,y:tray_depth(x,y)-.53,.017,M['flange'])
    for i in (2,4,7,12,15):
        x,y=prof[i]
        slab('flange keeper %d'%i,[(x-2,y-1),(x+1,y-2),(x+4,y),(x+1,y+2)],
             lambda x,y:tray_depth(x,y)-.51,M['edge'],.04)
def bore_material():
    mat=sr.mat.emit('ign_hot bore',(1,.63,.29),1.22)
    nt=mat.node_tree
    coords=nt.nodes.new('ShaderNodeTexCoord')
    grain=nt.nodes.new('ShaderNodeTexNoise')
    grain.inputs['Scale'].default_value=3.4
    grain.inputs['Detail'].default_value=1.7
    nt.links.new(coords.outputs['Generated'],grain.inputs['Vector'])
    ramp=nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position=.24
    ramp.color_ramp.elements[0].color=(1,.38,.11,1)
    ramp.color_ramp.elements[1].position=.68
    ramp.color_ramp.elements[1].color=(1,.74,.35,1)
    nt.links.new(grain.outputs['Fac'],ramp.inputs[0])
    em=next(n for n in nt.nodes if n.type=='EMISSION')
    nt.links.new(ramp.outputs['Color'],em.inputs['Color'])
    return mat

def nozzle(label,spec,line):
    x,y,d=spec
    points=L(line)
    rx=(max(p[0] for p in points)-min(p[0] for p in points))/2
    ry=(max(p[1] for p in points)-min(p[1] for p in points))/2
    # A raised dark combustion collar ends in a flared segmented bore. The upstream joint
    # sits higher in the image; this makes the fluted exterior visible along the top arc.
    n=96; verts=[]; rows=[(.70,-52,.81),(1.02,-38,.63),(1.16,-23,.43),(1.10,-8,.16),(1.,0,0),(.90,0,.064),(.72,6,.18)]
    for j,(r,off,dd) in enumerate(rows):
        for i in range(n):
            a=i*math.tau/n
            corr=1+(.025 if j in (0,1,2) else .014)*math.cos(12*a+.4)
            verts.append(P(x+rx*r*corr*math.cos(a),y+off+ry*r*corr*math.sin(a),d+dd))
    faces=[]; ids=[]
    for j in range(len(rows)-1):
        for i in range(n):
            a=j*n+i;b=j*n+(i+1)%n
            faces.append((a,b,b+n,a+n))
            ids.append((1 if i%8 in (1,2) else 0) if j<3 else (1 if j==3 else (0 if math.sin(i*math.tau/n)<-.22 else 3)))
    faces.append(tuple(range((len(rows)-1)*n,len(rows)*n)))
    ids.append(4)
    mesh(label+' fluted bell and throat',verts,faces,[M['burnt'],M['metal'],M['liner'],M['hotfold'],M['hot']],ids)
    # The mouth is a bowl. Broad overlapping petals fold inward, leaving gaps into the dark
    # rear liner. Its three-quarter silhouette is broken across the upper half of the bore.
    for k in range(8):
        a=math.tau*(k+.13)/8
        span=(.62,.59,.70,.60,.56,.54,.52,.57)[k]
        inner=(.80,.79,.83,.81,.72,.66,.74,.64)[k]
        points=[]
        for radial,delta,dy,depth in [(1.01,-span*.55,0,-.06),(1.02,span*.53,0,-.06),
                                     (inner+.035,span*.38,4,-.105),(inner,-span*.26,3,-.125)]:
            angle=a+delta
            points.append(P(x+rx*radial*math.cos(angle),y+ry*radial*math.sin(angle)+dy,d+depth))
        outer_mat=M['ceramic'] if k%3 else M['warm_ceramic']
        facet=mesh(label+' ceramic lip petal '+str(k),points,[(0,1,2),(0,2,3)],[outer_mat,M['ceramic_fold']],[0,1])
    for i in range(11):
        a=math.pi+i*math.pi/10
        prof=[(x+rx*.88*math.cos(a),y-44+ry*.88*math.sin(a)),(x+rx*1.12*math.cos(a),y-22+ry*1.12*math.sin(a))]
        rail(label+' cooling fin '+str(i),prof,2.4,d+.25,M['steel'],M['dark'])
def left_machine():
    def rear(x,y): return 13.5-.003*y
    # Re-use the project's plated kit: the recess behind the beam shows its layered dark fittings.
    for i,(x,y,w,h) in enumerate([(55,35,2.1,2.9),(231,11,1.65,1.75)]):
        b=sr.kit.hull_block((w,h,.64),seed=183+i,dirty=True,markings=False,name='machine plated bay '+str(i))
        b.rotation_euler=CAM.matrix_world.to_quaternion().to_euler()
        b.location=P(x,y,13.85)
        for slot in b.material_slots:
            if slot.material and slot.material.get('sr_kind') in ('hull_white','paint'):
                slot.material=M['machine']

    for name,poly in [('left cowl',[(-50,-48),(132,-40),(116,35),(111,93),(89,146),(-35,107)]),
                      ('hinge cowling',[(123,-12),(175,-10),(152,53),(161,99),(121,113),(113,104)]),
                      ('upper plate',[(202,-26),(325,-26),(318,41),(271,64),(201,84),(195,62)])]:
        slab(name,poly,rear,M['machine'],.23,M['dark'])
    slab("back of machine under arm",[(-25,111),(83,141),(229,117),(308,83),(307,138),(276,160),(238,162),(225,176),(134,180),(69,183),(41,194),(-22,180)],
         12.4,M['shadow'],.25)
    # The return is part of the arm. Its rolled face darkens as it bends down into the cloud.
    stations=[(33,170,180),(43,169,195),(61,168,213),(88,169,233),(123,167,251),
              (162,162,263),(205,154,273),(246,146,278),(276,134,279),(307,118,274)]
    pts=[];faces=[]
    for x,top,bottom in stations:
        for t in (0,.12,.32,.57,.79,.93,1):
            pts.append(P(x,top+(bottom-top)*t,11.96+.66*t*t))
    for i in range(len(stations)-1):
        for j in range(6):
            a=i*7+j;faces.append((a,a+1,a+8,a+7))
    returned=mesh('rounded shadow return beneath arm',pts,faces,[M['arm_return']])
    for face in returned.data.polygons:
        face.use_smooth=True
    for x,y in [(149,26),(171,16),(188,65),(143,112),(236,79)]:
        slab("breaker recess",[(x-7,y-9),(x+11,y-10),(x+12,y+7),(x-6,y+10)],12.73,M['dark'],.05)
    # Shallow gaskets and cable cleats in the broken shadow between the cowl plates.
    slab("arm mounting gasket",[(114,74),(140,72),(138,110),(160,105),(158,132),(119,141)],12.5,M['dark'],.12)
    for j,h in enumerate((15,32,53,74)):
        slab("switch cavity "+str(j),[(150,h),(171,h-3),(175,h+6),(158,h+14),(153,h+11)],12.72,M['shadow'],.08)
    for i,(x,w) in enumerate([(19,45),(77,40),(221,28)]):
        path('stamped ridge '+str(i),[(x+9,-4),(x,72),(x+w-6,83),(x+w,76)],13.05,.009,M['edge'])
    top=L('arm.upper'); base=L('arm.lower')
    slab('folded mounting arm',top+[(408,5),(322,84),(309,100)]+list(reversed(base[:-1])),
         11.77,M['machine'],.21,M['dark'])
    rail('top arm rolled return',top,4.5,11.72,M['machine'],M['dark'])
    lower=[(50,184),(79,178),(134,178),(225,171),(242,162),(261,144),(261,150),(244,174),(227,186),(134,193),(79,191),(48,194)]
    slab("arm lower flange", lower,11.79,M['shadow'],.15,M['dark'])
    rail('lower arm shadow',base[:6],8.,11.73,M['steel'],M['dark'])
    for i in range(15):
        x=92+i*8.6; y=155-(x-92)*.23
        path('pressed arm notch '+str(i),[(x,y),(x-.8,y+10)],11.745,.006,M['edge'])
    for cx,cy,w,h in [(278,124,17,67),(62,179,10,46)]:
        q=[(cx-w,cy-h*.46),(cx+w*.75,cy-h*.55),(cx+w,cy+h*.32),(cx+3,cy+h*.52),(cx-w,cy+h*.28)]
        slab('hinge cheek',q,11.54,M['edge'],.15,M['dark'])
        for ey in [cy-10,cy+12]:
            slab('hinge rivet',ellipse(cx,ey,3.2,4,12),11.51,M['steel'])
def wall_depth(x,y):
    return 1/(1/11.84+.00015*(y-220))

def wall():
    # sloping broad wall with stamped returns and one open, deep channel at its leading edge
    d=wall_depth
    jamb=L('wall.jamb')
    slab('wall underbody side',[(305,216),(343,217),(413,242),(551,356),(576,595),(275,601)],
         d,M['wall'],.24,M['dark'])
    rail('stepped leading jamb',jamb,[6,12,14,14,15,14,14],lambda x,y:d(x,y)-.09,M['trim'],M['wall'])
    # The leading face is a beveled box section. Its narrow channel bed sits between two proud rails.
    slab('jamb bright forward face',[(307,218),(330,216),(340,235),(329,255),(321,280),(307,526),(326,546),(328,586),(275,585),(291,402),(302,264)],
         lambda x,y:d(x,y)-.195,M['jamb'],.08,M['edge'])
    slot=L('wall.slot')
    slab('channel recess',slot[:-1],lambda x,y:d(x,y)-.275,M['dark'],.03)
    rail('jamb channel return',[(327,284),(310,532),(326,549)],3.0,lambda x,y:d(x,y)-.285,M['edge'],M['dark'])
    for i,x in enumerate((341,368,401,439,487,527)):
        slab('pressed wall flute '+str(i),[(x-2,267+i*7),(x+4,261+i*8),(x+4,363),(x-7,579),(x-14,584)],
             lambda x,y:d(x,y)-.075,M['wall_fold'],.055,M['edge'])
        path('wall pressing '+str(i),[(x,267+i*8),(x-4,365+i*5),(x-14,577)],lambda x,y:d(x,y)-.045,
             .014 if i%2 else .022,M['edge'],True)
def clamp():
    cheek=L('clamp.cheek')[:-1]
    # Rear load-bearing yoke: a tapered cast member with broad bevels and a rectangular shoe.
    # Vapour in front of this member opens late in the shot.
    dx=LAST['anchors']['clamp.pin'][0]-FIRST['anchors']['clamp.pin'][0]
    dy=LAST['anchors']['clamp.pin'][1]-FIRST['anchors']['clamp.pin'][1]
    def late_profile(name):
        return [(x-dx,y-dy) for x,y in LAST['lines'][name]['pts']]
    yoke=late_profile('clamp.yoke')
    vs=[];fs=[]
    # The rear casting has a continuous oval-square crown across its breadth, with two flattened sides.
    for y in (144,193,249,296,337,374,402,424,448,466,488,508,528,549,579):
        hits=[]
        for a,b in zip(yoke,yoke[1:]+yoke[:1]):
            if min(a[1],b[1])<=y<max(a[1],b[1]):
                hits.append(a[0]+(b[0]-a[0])*(y-a[1])/(b[1]-a[1]))
        if len(hits)<2:
            continue
        left,right=min(hits),max(hits)
        for t in (0,.035,.09,.15,.27,.43,.59,.72,.83,.9,.96,1):
            crown=math.sqrt(max(0.,1-(2*t-1)**2))
            vs.append(P(left+t*(right-left),y,17.05-.57*crown))
    for i in range(len(vs)//12-1):
        for j in range(11):
            k=i*12+j;fs.append((k,k+12,k+13,k+1))
    cast=mesh('clamp tapered load yoke',vs,fs,[M['yoke']])
    for face in cast.data.polygons:
        face.use_smooth=True
    for i,(x,y,r) in enumerate([(1190,250,13),(1047,430,10),(1086,429,8)]):
        slab('yoke lug '+str(i),ellipse(x,y,r,r*.62,20),16.53,M['edge'],.07)
    slab('coupling casting',late_profile('clamp.shoe'),16.46,M['shoe'],.14,M['dark'])
    rail('shoe lower bevel',[(1006,450),(1021,455),(1058,476)],8,16.42,M['edge'],M['dark'])
    slab('yoke back strut',[(1004,488),(1059,482),(1021,580),(944,580),(980,516)],16.50,M['shoe'],.11)

    path('clamp upright',[(1187,-42),(1184,1),(1182,43),(1178,103),(1172,126)],13.9,.235,M['pipe'],True)
    path('upright return',[(1171,-14),(1170,41),(1165,108)],13.93,.048,M['dark'])
    slab('clevis rear cheek',[(x+9,y-4) for x,y in cheek],13.65,M['dark'],.22)
    slab('clevis front cheek',cheek,13.5,M['cheek'],.16,M['pipe'])
    slab('pivot washer',ellipse(1158,128,21.5,20,40),13.47,M['edge'],.05)
    slab('pivot face',ellipse(1158,128,16.2,15.5,40),13.45,M['cheek'],.025)
    blade=[(1289,58),(1293,112),(1172,235),(1153,233),(1154,218)]
    slab('flattened diagonal clevis blade',blade,13.38,M['cheek'],.19,M['pipe'])
    rail('blade side return',[(1284,113),(1172,235),(1154,236)],6,13.35,M['pipe'],M['dark'])
    # Complete the bent guard from the late-frame trace; undo rigid displacement measured at pin.
    guard=late_profile('clamp.guard')
    path('curved tubular guard',guard,13.12,.087,M['pipe'],True)
    for x,y in [(1253,81),(1139,291)]:
        rail('guard collar',[(x-4,y+5),(x+5,y-6)],16,13.02,M['edge'],M['pipe'])
def markers():
    depths={'tray.corner':tray_depth(885,55),'cradle.crown':tray_depth(639,17)-.48,
            'arm.hinge':11.54,'wall.knee':wall_depth(319,277)-.195,
            'wall.slot_foot':wall_depth(310,533)-.275,'bell_far.centre':FAR[2],
            'bell_near.centre':NEAR[2],'clamp.pin':13.45,'clamp.hook':13.12}
    anchors={**FIRST['anchors'],'clamp.hook':(1104,318)}
    for n,(x,y) in anchors.items():
        obj=bpy.data.objects.new('marker '+n,None);obj['trace_anchor']=n
        bpy.context.collection.objects.link(obj)
        obj.location=P(x,y,depths[n]);obj.empty_display_size=.08
def main():
    global CAM,P,M
    sr.scene.reset('x05_ignition')
    CAM=sr.cam.make('construction camera',lens=28)
    sr.cam.set_keys(CAM,[{'f':587,'loc':(0,0,0),'look':(0,4.695,8.829),'roll':-8}])
    bpy.context.scene.frame_set(587)
    P=mapper(CAM)
    M={'body':material('sooted tray',(.030,.006,.001),.67),
       'edge':material('burnished edge',(.097,.060,.028),.42),
       'steel':material('worn steel',(.078,.047,.023),.42),
       'burnt':material('heat scale',(.036,.026,.018),.68),
       'metal':material('bronze rib',(.11,.075,.051),.53),
       'trim':material('ceramic edge',(.49,.43,.34),.37),
       'dark':material('channel',(.028,.022,.017),.57),
       'machine':material('weathered olive grey',(.090,.091,.050),.68,.57),
       'wall':material('wall sand enamel',(.153,.044,.008),.62,.52),
       'pipe':material('guard steel',(.033,.011,.003),.44),
       'cheek':material('clamp paint',(.080,.051,.022),.54),
       'flange':material('heat polished flange',(.72,.36,.11),.33,.40),
       'bronze':material('worn rolled lip',(.23,.070,.015),.39,.52),
       'side':material('skirt bronze',(.14,.052,.014),.57),
       'shadow':material('arm shadow',(.065,.057,.037),.66),
       'jamb':material('worn jamb edge',(.35,.21,.091),.39),
       'wall_fold':material('wall flute',(.098,.040,.011),.62),
       'yoke':material('dull olive yoke',(.112,.053,.024),.68),
       'shoe':material('machine shoe',(.165,.081,.026),.58),
       'arm_return':material('shadowed lower arm',(.037,.013,.004),.78,.50),
       'ceramic':sr.mat.emit('ign_pale ceramic',(1,.63,.36),2.9),
       'warm_ceramic':sr.mat.emit('ign_tawny ceramic',(1,.46,.19),1.85),
       'ceramic_fold':sr.mat.emit('ign_ceramic fold',(1,.39,.14),1.52),
       'liner':sr.mat.emit('ign_liner',(1,.50,.19),3.0),
       'hotfold':sr.mat.emit('ign_hotfold',(1,.42,.15),2.3),
       'hot':bore_material()}
    for name in ('arm_return','pipe','yoke'):
        bsdf=next(n for n in M[name].node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        bsdf.inputs['Specular IOR Level'].default_value=.15
    housing();cradle();nozzle('far',FAR,'bell_far.liner');nozzle('near',NEAR,'bell_near.liner')
    left_machine();wall();clamp();markers()
    collection=sr.geo.collection(NAME,[o for o in bpy.context.scene.objects if o!=CAM])
    sr.asset.save(collection,NAME)
if __name__=='__main__':
    main()
