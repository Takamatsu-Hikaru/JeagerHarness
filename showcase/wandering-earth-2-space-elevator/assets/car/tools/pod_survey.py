"""Recompute the G11 pod trace sheet and camera checks from project references."""
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

CAR = Path(__file__).resolve().parents[1]
SHOTS = CAR.parents[1] / "shots"
X03, X07, L4 = "x03_platform", "x07_topdown", "l4_car01"

# All coordinates use the reference's 1280 x 564 top-left frame.
# Silhouettes are used as envelope widths; only material points are triangulated.
TRACE = {
    (X03, 271): {
        "collar": ("silhouette", [(359,369),(361,365),(367,362),(386,362),(396,365),(399,369)]),
        "barrel": ("silhouette", [(359,369),(359,389),(358,397)]),
        "left latch": ("fold", [(333,410),(343,401),(356,396),(358,398),(347,404),(339,411)]),
        "right latch": ("step", [(326,395),(328,409),(335,425),(342,425),(341,416)]),
        "strut": ("fold", [(344,414),(362,400),(378,391)]),
        "fan guard": ("silhouette", [(274,423),(278,414),(284,412),(315,410),(322,412),(325,420)]),
        "face aperture": ("step", [(330,451),(369,449),(372,452),(372,517),(333,522),(331,519)]),
        "column": ("seam", [(384,446),(396,444),(399,507),(398,522),(381,521)]),
        "stencil": ("paint", [(285,450),(304,449),(304,462),(285,463)]),
        "service slot": ("step", [(294,494),(299,492),(303,496),(303,509),(292,514),(292,499)]),
    },
    (X07, 870): {
        "collar": ("silhouette", [(179,72),(181,78),(190,83),(199,82),(211,75),(220,65),(221,61)]),
        "barrel": ("silhouette", [(184,81),(207,100),(240,126),(252,109),(256,100),(221,65)]),
        "brace upper": ("fold", [(223,61),(236,65),(305,76),(309,81)]),
        "brace lower": ("fold", [(252,103),(276,91),(308,78)]),
    },
    (X07, 865): {},  # fan footprint is supplied by the tracked x07 sheet
    (L4, 2256): {
        "collar": ("silhouette", [(405,167),(413,170),(431,173),(444,172),(451,170)]),
        "barrel": ("silhouette", [(405,170),(405,210),(410,227)]),
        "strut": ("fold", [(452,180),(459,182),(501,224),(515,241)]),
        "pod crown": ("fold", [(418,230),(450,224),(500,224),(506,237)]),
    },
    (L4, 2300): {
        "face aperture": ("step", [(454,85),(450,140),(449,193),(491,202)]),
        "stencil": ("paint", [(386,52),(401,54)]),
    },
}
PINS = {"fan rail corner": (315,411), "latch tip": (327,396),
        "bay sill corner": (333,520), "02 dash": (288,437)}
COLOURS = {"silhouette":"#64dcea","fold":"#f0bd68","step":"#e67ea2","seam":"#c6b4f6","paint":"#b6e097"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def cameras(shot, name):
    return {x["f"]: x for x in read(SHOTS / shot / name)}


def projection(key):
    rot = Rotation.from_euler("xyz", key["rot"], degrees=True).as_matrix()
    world_to_cv = np.diag([1., -1., -1.]) @ rot.T
    focal = 1280 * key["lens"] / 36
    k = np.array([[focal,0,640],[0,focal,282],[0,0,1]])
    return k @ np.column_stack((world_to_cv, -world_to_cv @ np.array(key["loc"])))


def project(matrix, position):
    h = matrix @ np.append(position,1)
    return h[:2]/h[2]


def fit(keys, observations):
    a, mats, measured = [], [], []
    for f,p in observations.items():
        m = projection(keys[f])
        a.extend([p[0]*m[2]-m[0],p[1]*m[2]-m[1]])
        mats.append(m)
        measured.append(p)
    h = np.linalg.svd(a)[2][-1]
    residual = lambda xyz: (np.array([project(m,xyz) for m in mats])-measured).ravel()
    xyz = least_squares(residual,h[:3]/h[3],loss="soft_l1").x
    errors = residual(xyz).reshape(-1,2)
    return {"xyz": xyz.round(4).tolist(), "rms_px": round(float(np.sqrt(np.mean(np.sum(errors**2,axis=1)))),2),
            "min_view_depth": round(min(float(m[2] @ np.append(xyz,1)) for m in mats),2),
            "observations":{str(f):np.asarray(v,dtype=float).round(2).tolist() for f,v in observations.items()}}


def reference(shot,f):
    return SHOTS/shot/"ref"/f"{f:04}.jpg"


def track(shot, points, start, end):
    def grey(f):
        return cv2.imread(str(reference(shot,f)),cv2.IMREAD_GRAYSCALE)
    coords = np.array(list(points.values()),np.float32).reshape(-1,1,2)
    records = {start:coords.copy()}
    current = grey(start)
    valid = np.ones(len(coords),bool)
    direction = 1 if end>start else -1
    for f in range(start+direction,end+direction,direction):
        following = grey(f)
        nxt, flags, _ = cv2.calcOpticalFlowPyrLK(current,following,coords,None,winSize=(15,15),maxLevel=2)
        back, flags2, _ = cv2.calcOpticalFlowPyrLK(following,current,nxt,None,winSize=(15,15),maxLevel=2)
        valid &= flags.ravel().astype(bool) & flags2.ravel().astype(bool) & (np.linalg.norm((back-coords)[:,0],axis=1)<.80)
        recorded = nxt.copy()
        recorded[~valid] = np.nan
        records[f] = recorded
        coords,current = nxt,following
    return records


def main():
    x03 = cameras(X03,"cam_dense.json")
    x07 = cameras(X07,"cam_dense.json")
    l4 = cameras(L4,"cameras_r2.json")
    front = read(SHOTS / X03 / "LINES.json")["frames"]
    rigid = {**track(X03,PINS,271,255), **track(X03,PINS,271,293)}
    fits = {n:fit(x03,{f:v[i,0] for f,v in rigid.items() if np.isfinite(v[i]).all()}) for i,n in enumerate(PINS)}
    fits["sleeve centre"] = fit(x03,{int(f):d["anchors"]["car.sleeve_lf"] for f,d in front.items()})
    mouth = np.array(fits["sleeve centre"]["xyz"])
    # Diameter is measured in car X/Y-plane, transformed with calibrated shot registration.
    basis = np.array(read(SHOTS / X03 / "car_registration.json")["matrix"])[:3,:2]
    angles = np.linspace(0,2*np.pi,181)
    ring = basis @ np.stack([np.cos(angles),np.sin(angles)])
    mat = projection(x03[271])
    def width(radius):
        return np.ptp([project(mat,mouth+radius*p)[0] for p in ring.T])
    fits["mouth_diameter_m"] = round(2*least_squares(lambda r:width(r[0])-40,[2.8]).x[0],2)
    hero = read(SHOTS/L4/"hero_lines.json")["frames"]
    l4obs = {int(f):d["anchors"]["sleeve.C"] for f,d in hero.items() if "sleeve.C" in d["anchors"]}
    l4fits = {"sleeve centre":fit(l4,l4obs),
              "brace upper pin":fit(l4,{2244:(229,190),2250:(351,170),2256:(455,183)})}
    for name, bundle in fits.items():
        if not isinstance(bundle,dict):continue
        inv = np.linalg.inv(np.array(read(SHOTS/X03/"car_registration.json")["matrix"])[:3,:3])
        bundle["offset_from_mouth_car_axes_m"] = (inv @ (np.array(bundle["xyz"])-mouth)).round(2).tolist()
    top = np.array(l4fits["sleeve centre"]["xyz"])
    l4fits["brace upper pin"]["offset_from_mouth_shot_m"] = (np.array(l4fits["brace upper pin"]["xyz"])-top).round(2).tolist()
    radius_estimates = []
    for f in [2246,2256]:
        rim = hero[str(f)]["lines"]["sleeve.C_rim"]["pts"]
        target = np.ptp(np.array(rim)[:,0])
        m = projection(l4[f])
        def aperture(r):
            return np.ptp([project(m,top+r[0]*np.array([np.cos(t),np.sin(t),0]))[0] for t in angles])
        radius_estimates.append(round(2*least_squares(lambda r: aperture(r)-target,[2.8]).x[0],2))
    l4fits["visible_rim_width_m_at_2246_2256"] = radius_estimates
    signs = read(SHOTS/X07/"car_lines.json")["frames"]
    # The old guide_a anchor falls on the fan. Track the dark near lip of
    # the actual sleeve independently; the steel cable enters beside it.
    seed = np.array([[[201,81]]],np.float32)
    reference_gray = cv2.imread(str(reference(X07,870)),cv2.IMREAD_GRAYSCALE)
    motion = {}
    for f in x07:
        frame = cv2.imread(str(reference(X07,f)),cv2.IMREAD_GRAYSCALE)
        pixel, ok, _ = cv2.calcOpticalFlowPyrLK(reference_gray,frame,seed,None,winSize=(21,21),maxLevel=2)
        back, ok2, _ = cv2.calcOpticalFlowPyrLK(frame,reference_gray,pixel,None,winSize=(21,21),maxLevel=2)
        if ok.item() and ok2.item() and np.linalg.norm(back-seed)<.8:
            motion[f] = pixel[0,0]
    test = fit(x07,motion)
    test["tracked_pixel_range"] = np.ptp(list(motion.values()),axis=0).astype(float).round(2).tolist()
    fan = signs["865"]["lines"]
    TRACE[X03,271].update({
        "far collar": ("silhouette",[(760,393),(760,385),(770,381),(788,381),(798,384),(800,388),(800,416)]),
        "far clamp": ("fold",[(765,408),(795,436),(811,423)]),
        "far fan guard": ("silhouette",[(814,435),(827,435),(850,440),(860,447),(856,450)])})
    for name in ("shoe.fan","shoe.fan_rim"):
        TRACE[X07,865][name] = ("silhouette",fan[name]["pts"])
    evidence = {"units":"source-frame pixels, origin upper left; x03 xyz is in scaffold units, l4 xyz in car-fit metres",
                "interpretation": {
                    "x03": "Static near pod; shaft top width 40 px in frame 271. Acquire depth with independent tracked material points. Radius uses the projected horizontal car plane and the existing approximate shot registration.",
                    "x07": "The ground scaffold excludes the moving car. A rigid solution for 67 checked socket-lip observations has negative depth. Use this view for the circular fan, square guard and open triangular brace proportions only.",
                    "l4": "SEV-01 has taller shoulders and a different fitted car transform. The visible lip spans are lower bounds on the full diameter. The top brace pin sits about 1 m below the mouth in the fitted l4 scene.",
                    "front_face": "The number and dash are paint. The large bay steps into a dark back wall. A narrow inner upright closes the bay. The smaller vertical service slot lies below the number.",
                },
                "x03":fits,"l4":l4fits,"x07_ground_static_trial":test,
                "traces":{f"{shot}:{f}":{p:{"kind":k,"points":pts} for p,(k,pts) in marks.items()}
                          for (shot,f),marks in TRACE.items()}}
    (CAR/"lines"/"pod_survey.json").write_text(json.dumps(evidence,indent=1)+"\n")
    make_sheet()


def make_sheet():
    panels = [(X03,271,(253,344,423,530)),(X03,271,(730,362,903,548)),
              (X07,870,(126,34,316,166)),(X07,865,(804,244,994,376)),
              (L4,2256,(370,138,550,264)),(L4,2300,(348,34,528,213))]
    # Pair an unobstructed film crop with its line tracing. A separate right-pod
    # crop shows the reversed radial layout and is left clean for orientation.
    sheet = Image.new("RGB",(1320,518),"#171b20")
    draw = ImageDraw.Draw(sheet)
    for i,(shot,f,box) in enumerate(panels):
        x,y=(i%3)*440,(i//3)*242
        im=Image.open(reference(shot,f)).convert("RGB")
        for col, ink in [(0,False),(1,True)]:
            part=im.crop(box)
            if ink:
                mark=ImageDraw.Draw(part)
                for typ,path in TRACE.get((shot,f),{}).values():
                    mark.line([(a-box[0],b-box[1]) for a,b in path],fill=COLOURS[typ],width=1)
            scale = min(210/part.width,195/part.height)
            part = part.resize((round(scale*part.width), round(scale*part.height)), Image.Resampling.LANCZOS)
            sheet.paste(part,(x+col*216+4,y+24))
        draw.text((x+4,y+10),f"{shot}  {f}   /   film     trace",fill="#edf1f1")
        captions = ["Near crown, latch, guard and service face", "Far front pod, reversed clamp and wheel", "Socket, open triangular stay and wheel guard",
                    "Square fan casing around the radial impeller","Raised shoulder and inclined stay overlap", "SEV-01 face, number bar and stepped bay"]
        draw.text((x+4,y+224),captions[i],fill="#d4d9d9")
    for j,(kind,c) in enumerate(COLOURS.items()):
        draw.line((16+j*188,501,40+j*188,501),fill=c,width=2)
        draw.text((44+j*188,495),kind,fill="white")
    sheet.save(CAR/"lines"/"pod_survey.jpg",quality=94)


if __name__ == "__main__":
    main()
