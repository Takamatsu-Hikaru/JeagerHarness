"""Measure the exposed warm ribbon in each guide, and record the other traced foreground edges."""
import json
from pathlib import Path

import cv2
import numpy as np

SHOT = Path(__file__).resolve().parents[1]
FRAMES = [829,841,853,865,881,899,917,930]
# Endpoints of the left tower's dark recess at x=15 and 225. These describe the
# cross-section at successive elevations along the rising shot, not moving points.
RECESS = [(78,201),(71,179),(49,176),(106,220),(104,217)]
BANK = [[(950,330),(947,363),(927,389),(886,412),(832,428),(759,437)],
        [(951,330),(946,362),(920,395),(885,409),(834,425),(770,430)],
        [(952,330),(946,368),(928,393),(885,419),(831,437),(760,439)],
        [(951,330),(944,372),(919,403),(873,429),(818,447),(751,452)],
        [(952,329),(944,376),(914,413),(863,441),(811,455),(747,463)],
        [(954,330),(943,381),(910,417),(861,445),(808,459),(748,466)],
        [(953,330),(944,376),(910,414),(859,443),(807,459),(748,467)],
        [(952,327),(945,373),(913,410),(861,440),(808,457),(754,467)]]

def color_ridge(im, y, lo, hi):
    strip = im[y-1:y+2,lo:hi].astype(float).mean(axis=0)
    return int(lo + np.argmax(strip[:,2] - strip[:,0]))

manifest = {"shot":"x07_topdown","frames":{},"parts":{},"ratios":[
    "The C guide has a rust-red lip at the right of a thicker blue-grey rib. It is about 27 pixels across at the upper crop, then 12 pixels at the sleeve.",
    "The three left guide ribs disappear independently behind the car side. The service mast passes behind the ribs and clears the left edge between 885 and 895."
]}
for i,f in enumerate(FRAMES):
    im = cv2.imread(str(SHOT/"ref"/f"{f:04d}.jpg"))
    x1=color_ridge(im,12,1110,1160)
    x2=color_ridge(im,255,850,875)
    c=[[x1,12],[x2,255]]
    a=[[color_ridge(im,10,140,164),10],[209+(f==829),63]]
    lo=[[color_ridge(im,556,462,505),556],[528,519]]
    lines={}
    def trace(name,kind,pts):lines[name]={"kind":kind,"pts":pts}
    trace("guideC.red_lip","paint",c)
    trace("guideC.sill_track","fold",[[x2-20,274],[835,288],[736,366],[671,413],[560,493],[500,540],[450,564]])
    trace("guideA.red_lip","paint",a)
    trace("guideB.red_lip","paint",lo)
    trace("guideLeft.upper_chord","fold",[[14,4],[242,157]])
    trace("guideLeft.web","fold",[[14,100],[245,228]])
    trace("guideLeft.lower_chord","fold",[[14,186],[267,292]])
    trace("ventC.outer_shear","silhouette",BANK[i])
    trace("ventC.hot_axis","fold",[[809,370],[778,378],[744,396],[686,435]])
    if i < len(RECESS):
        y0,y1=RECESS[i]
        trace("tower.recess","step",[[15,y0],[225,y1]])
    manifest["frames"][str(f)]={"anchors":{"guideC.lip_at_sleeve":c[1],"guideA.lip_at_sleeve":a[1],"ventC.lip":BANK[i][0]},"lines":lines}
for n,d in {"guideC":"Main guide through right sleeve, oxidised red rim on shaded steel.",
            "guideA":"Tapered upper-left guide through brass sleeve.",
            "guideB":"Lower guide beyond nose.",
            "guideLeft":"Parallel structural strips between tower and car.",
            "ventC":"Clockwise bent shear layer behind the right outer corner; orange core farther inboard.",
            "tower":"Tapered service mast with cap, recessed ribbing and open ladder chords."}.items():manifest["parts"][n]={"shape":d}
manifest["tower_cap_observations"]={"887":[92,350],"889":[144,358]}
(SHOT/"fx_lines.json").write_text(json.dumps(manifest,indent=1)+"\n", encoding="utf8")
