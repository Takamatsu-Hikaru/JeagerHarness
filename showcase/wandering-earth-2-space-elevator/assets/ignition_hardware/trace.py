"""Frame-587 hand tracing and independently registered spread-frame image overlays."""
import json
from pathlib import Path
import cv2
import numpy as np

SHOT = Path(__file__).resolve().parents[2] / 'shots/x05_ignition'
FRAMES = (587, 599, 611, 623, 635, 647, 659)
LINES = {
    'tray.edge': ('silhouette', [(296,90),(397,0),(877,-9),(883,30),(885,55),(880,72),(866,87),(755,185)]),
    'tray.hem': ('fold', [(791,-4),(873,46),(873,60),(860,74),(762,157)]),
    'cradle.outer': ('step', [(341,251),(392,183),(461,104),(523,56),(563,32),(601,20),(639,17),(675,22),(714,37),(743,58),(760,82),(767,103),(762,129),(748,150),(697,212),(630,291),(555,377)]),
    'arm.upper': ('fold', [(54,159),(137,139),(225,118),(265,99),(303,75),(374,17),(402,-4)]),
    'arm.lower': ('silhouette', [(49,185),(81,179),(135,179),(225,172),(242,163),(262,143),(279,159),(302,150),(309,92)]),
    'wall.jamb': ('fold', [(307,214),(330,216),(339,235),(330,256),(319,277),(307,430),(294,563)]),
    'wall.slot': ('step', [(318,281),(327,284),(310,533),(303,526),(318,281)]),
    'bell_far.liner': ('step', [(594,101),(600,87),(618,76),(644,72),(671,73),(690,83),(701,99),(702,112),(693,127),(679,137),(611,136),(597,122),(594,101)]),
    'bell_near.liner': ('step', [(455,196),(461,183),(478,172),(500,166),(526,167),(548,178),(559,191),(560,205),(550,221),(532,232),(482,232),(464,219),(455,204),(455,196)]),
    'clamp.cheek': ('silhouette', [(1130,136),(1134,119),(1143,108),(1157,101),(1174,101),(1191,107),(1210,115),(1230,122),(1181,177),(1159,181),(1142,158),(1130,136)]),
    'clamp.guard': ('fold', [(1275,58),(1219,121),(1163,183),(1107,244),(1071,282),(1067,291),(1071,300),(1088,312),(1104,318),(1121,317),(1131,307),(1139,291),(1153,279)]),
}
ANCHORS = {'tray.corner':(885,55), 'cradle.crown':(639,17), 'arm.hinge':(279,159),
           'wall.knee':(319,277), 'wall.slot_foot':(310,533), 'bell_far.centre':(648,103),
           'bell_near.centre':(508,198), 'clamp.pin':(1158,128), 'clamp.hook':(1104,318)}
def image(f):
    return cv2.imread(str(SHOT / 'ref' / f'{f:04}.jpg'), cv2.IMREAD_GRAYSCALE)
def read_shifts(base, target):
    # Templates lie on the stamped metal, shoulder and pin, outside the changing flame.
    patches = [(260,113,34,28),(194,63,26,24),(352,44,32,22),(861,44,21,18),
               (290,144,16,15),(1160,128,26,25),(325,242,24,29)]
    offsets = []
    for x,y,w,h in patches:
        a = base[y-h:y+h,x-w:x+w]
        b = target[y-h-12:y+h+12,x-w-12:x+w+12]
        res = cv2.matchTemplate(b, a, cv2.TM_CCOEFF_NORMED)
        _, score, _, (dx,dy) = cv2.minMaxLoc(res)
        offsets.append([dx-12,dy-12,score])
    return offsets
def run():
    frames = {}
    base = image(587)
    for f in FRAMES:
        shifts = read_shifts(base, image(f))
        shift = np.median([s[:2] for s in shifts if s[2]>.65], axis=0)
        def point(name, q):
            index = (5 if name.startswith('clamp.') else 6 if name.startswith('wall.') else
                     3 if name.startswith('tray.') else 0 if name.startswith('arm.') else None)
            delta = shifts[index][:2] if index is not None and shifts[index][2]>.75 else shift
            return [int(round(v+d)) for v,d in zip(q,delta)]
        frames[str(f)] = {'anchors':{k:point(k,v) for k,v in ANCHORS.items() if k!='clamp.hook' or f>=611},
                          'lines':{k:{'kind':typ,'pts':[point(k,q) for q in pts]} for k,(typ,pts) in LINES.items()}}
        if f>=635:
            # Measured outline of the tapered casting and front edge of its shoe on the late frame.
            late = {'clamp.yoke': [(1289,137),(1289,382),(1219,480),(1179,581),(936,581),(976,517),(994,489),(1005,455),(1032,424),(1052,395),(1107,337),(1144,296),(1168,249)],
                    'clamp.shoe': [(1006,449),(1023,413),(1040,402),(1093,434),(1080,455),(1059,482),(1019,464)]}
            for name,path in late.items():
                frames[str(f)]['lines'][name]={'kind':'silhouette' if name.endswith('yoke') else 'step','pts':[point(name,q) for q in path]}
        # The return of the guard is covered by vapour at ignition. It can first be measured at 611.
        if f < 611:
            frames[str(f)]['lines']['clamp.guard']['pts'] = frames[str(f)]['lines']['clamp.guard']['pts'][:4]
    doc = {'shot':'x05_ignition','frames':frames,
           'parts':{n:{'shape':v} for n,v in [('tray','hemmed die-formed mounting pan'),('cradle','open horseshoe return flange'),('arm','folded flange and hinge'),('wall','jamb with recessed channel'),('bell_far','flared annular liner'),('bell_near','flared annular liner'),('clamp','clevis and bent tubular guard')]},
           'ratios':['aperture width / image width = .084','projected mouth separation / image width = .132','guard OD / cheek width is about .12']}
    (SHOT/'LINES.json').write_text(json.dumps(doc,indent=1)+'\n',encoding='utf-8')
if __name__=='__main__':
    run()

