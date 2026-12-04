"""Measure foreground roof motion on the reference; draw SEV-02 stencils without plate imagery."""
from pathlib import Path
import json
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SHOT = Path(__file__).resolve().parents[1]
BASE = 870
FRAMES = (829, 841, 853, 865, 881, 899, 917, 930)
# Ordered in construction order, referenced by the shot mesh builder.
SHAPES = {
    'roof.pad': ('step', [(300,163),(572,1),(717,174),(422,376)]),
    'roof.pad_foot': ('fold', [(300,163),(292,186),(397,392),(422,376)]),
    'roof.crown': ('silhouette', [(249,135),(267,107),(535,-44),(617,-32),(652,0),(789,158),(801,180),(807,246),(793,272),(751,302),(718,171),(570,-4),(300,163),(283,177)]),
    'roof.port': ('silhouette', [(249,135),(284,171),(298,182),(398,392),(423,382),(466,453),(500,494),(480,502),(435,500),(389,495),(374,486),(335,412),(282,311),(243,287),(239,184)]),
    'roof.brow': ('fold', [(397,392),(423,376),(717,174),(739,143),(784,176),(805,228),(790,275),(745,314),(547,473),(506,497),(475,465),(445,458),(425,439)]),
    'roof.port_end': ('fold', [(397,392),(431,380),(455,413),(474,461),(445,459),(429,443)]),
    'roof.glass_outer': ('step', [(491,387),(710,225),(751,281),(751,312),(545,464),(501,416)]),
    'roof.glass': ('fold', [(497,388),(707,235),(738,287),(731,310),(542,446),(506,412)]),
    'roof.glass_header': ('seam', [(506,407),(719,253)]),
    'roof.sill': ('paint', [(547,453),(745,308)]),
    'roof.shoulder_vent': ('step', [(711,176),(739,147),(756,163),(729,192)]),
    'roof.aft_gutter': ('step', [(296,123),(311,94),(521,-24),(538,-16),(523,13),(331,124)]),
    'roof.port_vent': ('seam', [(319,273),(355,331)]),
    'roof.skirt': ('fold', [(367,479),(385,491),(443,500),(480,500),(500,492),(494,502),(444,509),(382,497)]),
    'shoe.a': ('silhouette', [(143,66),(155,46),(206,36),(224,40),(248,68),(305,72),(320,86),(267,119),(249,146),(202,118),(165,98)]),
    'shoe.c': ('silhouette', [(755,331),(790,283),(832,253),(861,249),(893,274),(951,307),(955,343),(948,367),(916,384),(868,385),(838,371),(781,359)]),
    'shoe.fan': ('step', [(888,281),(948,306),(953,319),(946,353),(936,360),(881,341),(879,330)]),
    'shoe.fan_rim': ('seam', [(895,310),(905,303),(917,303),(929,310),(939,321),(940,334),(932,343),(916,344),(904,337),(896,325),(895,310)]),
    'shoe.b': ('silhouette', [(450,517),(504,487),(548,475),(589,454),(616,455),(633,477),(627,523),(615,579),(507,591),(481,555),(445,557)]),
}
ANCHORS = {'xroof.pad_port':(300,163),'xroof.pad_starboard':(717,174),
           'xroof.pad_near':(422,376),'xroof.window_left':(497,388),
           'xroof.window_right':(707,235),'xroof.port_chine':(374,486),
           'xroof.fan_hub':(918,324),'xroof.guide_a':(163,71)}
def grey(f):
    return cv2.imread(str(SHOT/'ref'/f'{f:04}.jpg'),0)
def measure():
    source=grey(BASE)
    mask=np.zeros_like(source); cv2.fillPoly(mask,[np.int32([(282,148),(579,-4),(728,174),(416,386)])],255)
    key=cv2.goodFeaturesToTrack(source,350,0.005,4,mask=mask)
    result={}; poses={}
    for f in range(829,931):
        target=grey(f); b,ok,_=cv2.calcOpticalFlowPyrLK(source,target,key,None)
        back,status,_=cv2.calcOpticalFlowPyrLK(target,source,b,None)
        use=ok.ravel().astype(bool)&status.ravel().astype(bool)&(np.linalg.norm((back-key)[:,0],axis=1)<.45)
        aff,inliers=cv2.estimateAffinePartial2D(key[use],b[use],method=cv2.RANSAC,ransacReprojThreshold=.8)
        poses[f]=aff.tolist()
        if f not in FRAMES: continue
        def track(p): return np.round(aff@[*p,1],2).tolist()
        def anchor(p):
            # read the local displacement separately; a flat patch uses the nearby pad motion.
            if min(p[0],p[1],1280-p[0],564-p[1])<8: return track(p)
            pt=np.float32(p).reshape(1,1,2); t,s,_=cv2.calcOpticalFlowPyrLK(source,target,pt,None)
            rev,rs,_=cv2.calcOpticalFlowPyrLK(target,source,t,None)
            if s.item() and rs.item() and np.linalg.norm(rev-pt)<.45 and np.linalg.norm(t.ravel()-track(p))<3:
                return np.round(t.ravel().astype(float),2).tolist()
            return track(p)
        result[f]={'anchors':{n:anchor(p) for n,p in ANCHORS.items()},
                   'lines':{n:{'kind':k,'pts':[track(p) for p in pts]} for n,(k,pts) in SHAPES.items()}}
    geometry={n:pts for n,(k,pts) in SHAPES.items()}
    (SHOT/'car_pose.json').write_text(json.dumps({'poses':poses,'geometry':geometry,'anchors':ANCHORS},indent=1))
    (SHOT/'car_lines.json').write_text(json.dumps({'shot':'x07_topdown','frames':result,'parts':{'roof':{'shape':'sloped shell, non-slip pad and glazed recess'},'shoe':{'shape':'cable shoes with a recessed exhaust fan'}},'ratios':['870 glass width along sill / corresponding pad edge = 0.73']},indent=1))
def stencil():
    # Rectified (480 x 530) deck marking. Plastic masks are built from their design curves.
    scale=3; im=Image.new('L',(480*scale,530*scale)); dr=ImageDraw.Draw(im)
    def rr(bb,r,ink): dr.rounded_rectangle([v*scale for v in bb],r*scale,fill=ink)
    rr((125,187,229,336),29,235); rr((157,218,201,308),8,0)
    # Swept top bowl, diagonal and square foot of the 2.
    # Cubic Bezier sections keep the upper bowl smooth and square off the stencil cuts.
    pts=[(245,240),(245,221)]
    def bez(c0,c1,end):
        start=np.asarray(pts[-1]); a=np.asarray(c0); b=np.asarray(c1); e=np.asarray(end)
        for t in np.linspace(0,1,18)[1:]: pts.append(tuple((1-t)**3*start+3*t*(1-t)**2*a+3*t*t*(1-t)*b+t**3*e))
    bez((245,196),(255,187),(279,187));pts.append((311,187));bez((336,187),(344,201),(344,227))
    bez((344,249),(340,258),(323,271));pts.extend([(279,306),(344,305),(344,332),(246,334),(246,300)])
    bez((246,290),(249,287),(258,279));pts.append((300,246));bez((312,236),(314,232),(312,224))
    bez((311,217),(308,215),(300,215));pts.append((288,215));bez((279,215),(277,221),(277,230))
    pts.extend([(277,240),(245,240)]); dr.polygon([(int(x*scale),int(y*scale)) for x,y in pts],fill=235)
    font=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',170); temp=Image.new('L',(400,220)); t=ImageDraw.Draw(temp); t.text((0,0),'UEG',font=font,fill=225)
    im.paste(temp.crop(temp.getbbox()).resize((144*scale,49*scale)),(164*scale,59*scale))
    rr((208,427,259,473),24,181)
    for side in [-1,1]:
        for j in range(3):
            xs=[0,84-14*j,68-12*j,0]; ys=[439+6*j,439+6*j,445+6*j,446+6*j]
            dr.polygon([((234+side*x)*scale,y*scale) for x,y in zip(xs,ys)],fill=181)
    im.resize((960,1060),Image.Resampling.LANCZOS).save(SHOT/'tex'/'roof_stencil_r2.png')
if __name__=='__main__':
    measure(); stencil()
