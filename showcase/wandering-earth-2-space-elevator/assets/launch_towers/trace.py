"""Trace structural edges, fit repeated corner rays, and export building constraints."""
import json
from pathlib import Path
import cv2
import numpy as np
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
SHOT = HERE.parents[1] / 'shots/x06_liftoff'
FRAMES = (660,680,700,720,732,740,746)
KEYS = {r['f']:r for r in json.loads((SHOT/'sfm/dense_0.json').read_text())}

def camera(f):
    k = KEYS[f]
    return np.array(k['loc']), Rotation.from_euler('xyz',k['rot'],degrees=True), k['lens']*1280/36

def ray(f,p):
    c,r,lens = camera(f)
    v = r.apply([(p[0]-640)/lens,(282-p[1])/lens,-1])
    return c,v/np.linalg.norm(v)

def intersect(f,p,y):
    c,v = ray(f,p)
    return c + v*(y-c[1])/v[1]

def project(f,w):
    c,r,lens = camera(f)
    q = r.inv().apply(np.array(w)-c)
    return [640-lens*q[0]/q[2],282+lens*q[1]/q[2]]

def triangulate(obs):
    aa,bb = [],[]
    for f,p in obs.items():
        c,v = ray(f,p)
        normal = np.eye(3)-np.outer(v,v)
        aa.append(normal)
        bb.extend(normal@c)
    return np.linalg.lstsq(np.vstack(aa),bb,rcond=None)[0]

# Named, manually read corner observations. The jaw/recess junctions are sharp early;
# the final view has two very distinct sliding-plate stops. Occluded anchors are omitted.
obs = {
 'L.jawFoot':{660:[441,282],680:[440,282],700:[440,282],720:[440,282],732:[437,452]},
 'L.jawShoulder':{660:[441,185],680:[441,185],700:[441,185],720:[441,185],732:[439,355]},
 'L.jawNose':{660:[527,222],680:[527,222],700:[527,222],720:[527,222],732:[523,393]},
 'L.ramStop':{660:[344,154],680:[344,154],700:[344,154],720:[344,154],732:[345,323]},
 'L.cradleHeel':{660:[322,251],680:[322,251],700:[322,251],720:[322,251],732:[317,422]},
 'R.jawNose':{660:[731,202],680:[731,202],700:[731,202],720:[731,202],732:[729,373]},
 'R.slideFoot':{732:[888,37],740:[884,271],746:[889,390]},
 'R.channelHeel':{732:[1016,125],740:[1020,365],746:[1033,493]},
 'L.boxFoot':{732:[314,191],740:[309,414],746:[298,532]},
}
anchors = {n:triangulate(p) for n,p in obs.items()}

# Each entry drives a named physical component. Pixel rails are extended as straight construction
# lines only inside the engineering bounds. Upper mast edges continue past the camera crop.
lines = {}
def record(name,frame,kind,pts,plane):
    lines[name] = dict(f=frame,kind=kind,pts=pts,plane=plane)

record('L.out',746,'silhouette',[[389,0],[242,556]],32)
record('L.in',746,'silhouette',[[554,0],[517,558]],32)
record('L.rail',746,'fold',[[506,2],[445,558]],27)
record('L.outerRib',746,'step',[[402,4],[280,510]],30)
record('R.in',746,'silhouette',[[774,0],[842,558]],-4)
record('R.out',746,'silhouette',[[1076,0],[1252,361]],-8)
record('R.guide',746,'fold',[[954,0],[1114,443]],-10)
record('L.ram',660,'fold',[[386,1],[366,150]],30)
record('L.jaw',660,'silhouette',[[441,185],[527,222],[526,240],[441,282],[441,185]],26)
record('R.jaw',660,'silhouette',[[731,202],[835,115],[837,252],[732,223],[731,202]],-1)
record('R.flankJaw',660,'fold',[[1177,14],[1270,-12],[1270,163],[1186,206],[1177,14]],-18)
record('L.cradle',660,'step',[[322,192],[363,251],[322,251],[322,192]],33)
record('R.slide',746,'step',[[827,77],[877,54],[942,367],[889,390],[827,77]],-7)
record('R.channel',746,'seam',[[956,195],[983,178],[1034,493],[1008,501],[956,195]],-10)
record('L.shoe',746,'step',[[345,269],[383,249],[335,533],[298,532],[345,269]],27)
record('L.head',746,'silhouette',[[154,0],[125,71],[14,303]],-2)
record('L.bridge',746,'fold',[[150,12],[240,17],[321,30],[378,31]],12)
# Dark cables and one backlit pale stay stand against the late sky.
for n,pts,y in [
    ('L.guy1',[[212,0],[27,468]],38),('L.guy2',[[258,0],[95,426]],44),
    ('L.guy3',[[316,0],[146,559]],52),('L.guy4',[[344,0],[185,559]],63),
    ('R.guy1',[[1180,215],[1257,351]],1),('R.guy2',[[1201,235],[1262,321]],9),
    ('R.highGuy',[[1231,0],[1265,62]],-8),
    ('L.centerGuy',[[608,0],[589,562]],80),('L.centerGuide',[[637,0],[640,561]],75),
    ('R.centerGuide',[[698,0],[736,559]],48),('R.centerGuy',[[765,0],[759,65]],60)]:
    record(n,746,'seam',pts,y)

def readjust(name,idx,p):
    match = {('L.jaw',0):'L.jawShoulder',('L.jaw',4):'L.jawShoulder',
             ('L.jaw',3):'L.jawFoot',('L.jaw',1):'L.jawNose',
             ('R.jaw',0):'R.jawNose',('R.jaw',4):'R.jawNose',
             ('L.cradle',2):'L.cradleHeel',('R.slide',3):'R.slideFoot',
             ('L.shoe',3):'L.boxFoot',('R.channel',2):'R.channelHeel'}
    key = match.get((name,idx))
    if key: return anchors[key]
    d=lines[name]
    if name=='L.jaw' and idx==2: return intersect(d['f'],p,anchors['L.jawNose'][1])
    return intersect(d['f'],p,d['plane'])

for n,d in lines.items():
    d['xyz']=[readjust(n,i,p).round(5).tolist() for i,p in enumerate(d['pts'])]

out={'shot':'x06_liftoff','frames':{},'parts':{},'ratios':[
    '746: clear lane between the inner flanges is 0.17 frame widths at the top and 0.25 at the bottom.',
    '660: west and east launch jaws project about 0.07 and 0.08 frame widths into the launch bay.']}
for f in FRAMES:
    frame=out['frames'][str(f)]={'anchors':{'tower.'+n:p[f] for n,p in obs.items() if f in p},'lines':{}}
    for n,d in lines.items():
        # Show the construction view and only the relevant check edges in the intermediate sheets.
        if f in (680,700,720) and n not in ('L.jaw','R.jaw','L.ram','L.cradle','R.flankJaw'): continue
        if f==660 and d['f']!=660: continue
        if f in (732,740) and n not in ('L.out','L.in','R.in','R.out','R.slide','L.jaw','R.jaw','L.rail','L.guy2','R.channel'): continue
        pp=d['pts'] if f==d['f'] else [project(f,v) for v in d['xyz']]
        clipped=[]
        for a,b in zip(pp,pp[1:]):
            ok,pa,pb=cv2.clipLine((11,0,1257,564),tuple(round(v) for v in a),tuple(round(v) for v in b))
            if ok:
                if not clipped or clipped[-1]!=pa: clipped.append(pa)
                clipped.append(pb)
        if clipped: frame['lines']['tower.'+n]={'kind':d['kind'],'pts':clipped}
out['parts']['tower.bays']={'shape':'double-depth service frame with guide flanges, sliding plates and recessed machinery'}
out['parts']['tower.jaws']={'shape':'projecting, ribbed wedge service decks and west lower cradle'}
out['parts']['tower.guy']={'shape':'fanned independent guy lines strung across the open sky'}
(SHOT/'tower_lines.json').write_text(json.dumps(out,indent=1))
(HERE/'construction.json').write_text(json.dumps({'lines':lines,'anchors':{n:v.round(5).tolist() for n,v in anchors.items()}},indent=1))
for n,v in anchors.items():
    err=[np.linalg.norm(np.array(project(f,v))-p) for f,p in obs[n].items()]
    print(n,'world',v.round(1),'max px',round(max(err),2))
