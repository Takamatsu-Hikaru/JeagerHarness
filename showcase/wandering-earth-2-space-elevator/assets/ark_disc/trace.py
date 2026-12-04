"""Landmark strokes read at native resolution. Each is a visible part edge."""
import json
from pathlib import Path
import cv2
import numpy as np
from scipy.interpolate import PchipInterpolator

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FRAMES = {
3040: {
'rim.outside': [(34,112),(20,176),(15,261),(16,350),(27,466),(48,561)],
'rim.work_rail': [(273,0),(248,110),(239,218),(249,322),(274,433),(315,553)],
'foil.outer_termination': [(386,0),(364,112),(368,225),(393,354),(430,448),(480,553)],
'habitat.outer_lip': [(529,0),(507,115),(512,201),(540,315),(604,436),(681,536)],
'foil.inner_band_outer_edge': [(652,0),(629,104),(635,195),(665,298),(710,393),(777,488)],
'rim.gap_start': [(34,112),(95,127)],
'spine.radiator': [(956,344),(1097,402),(1070,478),(936,418),(956,344)]},
3060: {
'crown.cross_well': [(900,219),(965,251),(1040,273),(1116,287),(1190,283),(1240,269)],
'crown.head': [(800,169),(904,172),(905,216),(887,316),(818,331),(780,240),(800,169)],
'well.bore': [(1050,108),(1114,116),(1160,159),(1173,226),(1146,284)],
'well.spoke': [(1051,244),(1090,218),(1119,202)],
'rim.outside': [(219,0),(175,106),(146,212),(132,318),(130,429),(145,562)],
'habitat.outer_lip': [(611,0),(543,89),(500,187),(479,306),(484,400)],
'foil.inner_band_outer_edge': [(715,0),(642,76),(597,162),(570,246),(560,322)],
'spine.cheek': [(771,197),(806,155),(907,156),(911,197),(899,321),(822,336)]},
3080: {
'crown.cross_well': [(708,330),(746,382),(789,416),(862,440),(917,444)],
'crown.head': [(628,244),(680,251),(721,270),(714,341),(687,350),(630,318),(628,244)],
'well.bore': [(755,281),(787,246),(833,234),(878,247),(919,283),(945,333),(937,372)],
'well.spoke': [(884,342),(908,339),(945,337)],
'rim.outside': [(348,0),(300,61),(260,132),(230,217),(214,311)],
'rim.gap_start': [(169,311),(216,316)],
'habitat.outer_lip': [(650,0),(554,75),(499,157),(467,242)],
'spine.cheek': [(456,317),(498,311),(499,396),(469,405)],
'foil.inner_band_outer_edge': [(602,124),(561,171),(534,221)],
'paddle.tip': [(110,25),(177,57),(239,90)]},
3120: {
'rim.outside': [(370,145),(336,215),(312,301),(305,389),(317,468),(344,556)],
'rim.gap_start': [(429,111),(456,85)],
'paddle.side': [(193,177),(318,214),(307,264),(177,225),(193,177)],
'foil.inner_band_outer_edge': [(541,244),(511,296),(501,358),(510,428),(533,496)],
'well.bore': [(636,326),(655,305),(685,294),(719,302),(750,327),(761,364),(746,400),(700,426)],
'spine.cheek': [(522,171),(554,150),(585,181),(566,201)]},
3300: {
'rim.outside': [(452,103),(498,67),(555,42),(613,29),(665,30),(726,43),(781,72),(821,106)],
'rim.gap_start': [(382,244),(390,244)],
'guide.outer_arc': [(462,244),(463,293),(474,347),(503,390),(548,426),(600,449)],
'foil.inner_band_outer_edge': [(571,177),(603,163),(638,158),(683,164),(715,180)],
'well.bore': [(594,268),(612,250),(636,244),(659,252),(676,268)],
'spine.axis_nw': [(596,261),(545,235),(497,205),(451,187)],
'spine.axis_ne': [(681,262),(731,228),(777,197),(814,171)],
'spine.axis_s': [(638,351),(640,398),(642,441)],
'paddle.side': [(427,441),(351,492),(368,516),(442,458)],
'paddle.se': [(805,503),(833,490),(887,558)]}}
KINDS={'rim':'silhouette','paddle':'silhouette','foil':'seam','guide':'step','well':'fold','habitat':'step','spine':'fold','crown':'silhouette'}
COLORS={'silhouette':(75,230,245),'seam':(60,142,255),'step':(226,90,244),'fold':(255,175,60)}
spec={'shot':'ark_disc','frames':{},'parts':{
'rim':{'shape':'Interrupted rail and two inner ladder tracks','builder':'build_rim'},
'paddle':{'shape':'Paired outboard photovoltaic wings and crosswise service rig','builder':'build_appendages'},
'foil':{'shape':'Recessed trapezoid membranes','builder':'build_membranes'},
'guide':{'shape':'Foreground guide bogies and interrupted raised rail','builder':'build_elevated_guide'},
'crown':{'shape':'Perforated elevated bridge between skew plated spine heads','builder':'build_crown_bridge'},
'well':{'shape':'Recessed bearing pit crossed by radial beams','builder':'build_well'},
'habitat':{'shape':'Stepped wedge roof belt','builder':'build_habitat'},
'spine':{'shape':'Paired cheeks flanking a darker radiator','builder':'build_spines'}},
'construction':{'rim_bulge_m':54,'rim_bulge_azimuth_deg':-22,'rim_bulge_halfwidth_deg':35,
 'spoke_azimuths_deg':[149,36,-88],'paddles_deg_m':[[64,1328],[106,1276],[218,1360],[311,1410]],
 'foil_bands_m':[[364,501,-39,30,2],[622,752,-46,48,2]],'rim_break_deg':[316,329],
 'crown_arc_xy_radius_height':[-44,-10,301,612],'crown_arc_sectors':[[44,146],[156,204],[250,273],[312,349]]},
'ratios':['3300: rim radius ~253 px; projected opening ~45 px (0.18R); outer edge of inner foil ~127 px (0.50R).',
'3300: habitat inner/outer edges ~0.50/0.59R; bronze outer shelves end near 0.75R, silver ladder tracks 0.78-0.84R.',
'3040: at y=275 left rail on x=15 gives ~1047m, left ladder edge x=240 gives ~849m using -20m deck plane.',
'3300: main trunks extend NW/NE/S at 149/36/-88 degrees; lower paddles reach about 1.36/1.41R.']}
(HERE/'lines').mkdir(exist_ok=True)
for f,strokes in FRAMES.items():
    shot='l9_sweep' if f<3090 else 'l10_ark_reveal'
    im=cv2.imread(str(ROOT/'shots'/shot/'ref'/f'{f}.jpg'))
    lines={}; anchors={}
    for i,(name,pts) in enumerate(strokes.items()):
        kind=KINDS[name.split('.')[0]]
        lines[name]={'kind':kind,'pts':pts}
        p=np.array(pts)
        t=np.r_[0,np.linalg.norm(np.diff(p,axis=0),axis=1).cumsum()]
        xy=PchipInterpolator(t,p,axis=0)(np.linspace(0,t[-1],80)) if len(pts)>3 and name not in ('paddle.side','spine.radiator','spine.cheek') else p
        cv2.polylines(im,[xy.round().astype('int32')],False,COLORS[kind],2,cv2.LINE_AA)
        x,y=pts[0]; cv2.circle(im,(x,y),3,(65,75,255),-1)
        cv2.putText(im,name,(x+4,max(14,y-6)),0,.39,(15,15,15),3,cv2.LINE_AA)
        cv2.putText(im,name,(x+4,max(14,y-6)),0,.39,COLORS[kind],1,cv2.LINE_AA)
    landmarks = {
        3040: {'outer_pier.north':[250,81],'outer_pier.middle':[250,204],'outer_pier.south':[258,346]},
        3060: {'well.spindle':[1003,260]}, 3080: {'well.spindle':[842,338],'west.tip':[198,378]},
        3120: {'well.spindle':[693,357]}, 3300: {'well.spindle':[637,291]}}
    anchors = landmarks[f]
    for label,(x,y) in anchors.items():
        cv2.drawMarker(im,(x,y),(60,75,255),cv2.MARKER_CROSS,11,2)
        cv2.putText(im,label,(x+4,y+14),0,.42,(60,100,255),1,cv2.LINE_AA)
    spec['frames'][str(f)]={'anchors':anchors,'lines':lines}
    cv2.imwrite(str(HERE/'lines'/f'{f}.jpg'),im)
(HERE/'LINES.json').write_text(json.dumps(spec,indent=2)+'\n')
views = [cv2.imread(str(HERE/'lines'/f'{f}.jpg')) for f in FRAMES]
cv2.imwrite(str(HERE/'lines/traces.jpg'),np.vstack([
    cv2.resize(view,(640,282),interpolation=cv2.INTER_AREA) for view in views]))
