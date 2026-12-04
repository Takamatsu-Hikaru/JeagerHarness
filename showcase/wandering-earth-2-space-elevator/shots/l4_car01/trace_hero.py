"""Triangulate SEV-01 features from the fixed, even-frame model-0 cameras.

Run with the project venv. The geometry builder consumes hero_fit.json; the
shot's line sheets merge the five annotated frames in hero_lines.json.
"""
import json
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

SHOT = Path(__file__).resolve().parent
KEYS = {key["f"]: key for key in json.loads((SHOT / "cameras.json").read_text())}
# Lettering follows shared car asset A(+X,+Y), B(-X,+Y), C(-X,-Y), D(+X,-Y).
OBS = {
    2224: dict(A=(1132,250), B=(411,175), C=(121,328), D=(1048,458),
               cross0=(568,91), cross1=(777,109), near0=(347,404)),
    2236: dict(A=(1219,313), B=(552,99), C=(114,246),
               cross0=(570,225), cross1=(730,283), near0=(281,356)),
    2246: dict(A=(1154,427), B=(730,103), C=(237,171),
               cross0=(588,215), cross1=(659,294), near0=(310,282)),
    2256: dict(A=(976,468), B=(897,181), C=(429,167), D=(239,461),
               cross0=(650,230), cross1=(628,290), near0=(420,258)),
    2288: dict(pod_mark=(397,288)),
    2294: dict(pod_mark=(378,165)),
    2300: dict(pod_mark=(405,77)),
}
FOLD = {
    2224: ((347,404),(660,445)), 2236: ((281,356),(545,478)),
    2246: ((310,282),(350,425)), 2256: ((420,258),(326,388)),
}
RIM = {
    2224: ((84,329),(111,337),(135,335),(158,323)),
    2236: ((80,248),(104,255),(132,251),(151,242)),
    2246: ((207,166),(222,174),(245,175),(263,168)),
    2256: ((404,166),(419,171),(440,171),(454,167)),
}
NAMES = {**{s:"sleeve."+s for s in "ABCD"}, "cross0":"coupler.a", "cross1":"coupler.b",
         "near0":"pad.corner", "pod_mark":"pod.number"}


def ray(frame,pixel):
    key=KEYS[frame]
    focal=key["lens"]*1280/36
    direction=np.array([(pixel[0]-640)/focal,(282-pixel[1])/focal,-1])
    orientation=Rotation.from_euler("xyz",key["rot"],degrees=True)
    return np.array(key["loc"]),orientation.apply(direction)/np.linalg.norm(direction)


def triangulate(name):
    terms=[]
    rhs=[]
    for frame,observations in OBS.items():
        if name not in observations:
            continue
        # The crossbar is moving vertically at 2224. Use seated observations for
        # its XY and final Z. Its earlier height is determined with that XY held.
        if name.startswith("cross") and frame==2224:
            continue
        centre,direction=ray(frame,observations[name])
        normal_plane=np.eye(3)-np.outer(direction,direction)
        terms.append(normal_plane)
        rhs.append(normal_plane@centre)
    return np.linalg.lstsq(np.vstack(terms),np.concatenate(rhs),rcond=None)[0]


def line_sheet():
    frames={}
    for frame in (2224,2236,2246,2256,2300):
        obs=OBS[frame]
        if frame==2300:
            lines={
                "pod.number_bar":{"kind":"paint","pts":[[386,52],[401,54]]},
                "pod.recess":{"kind":"step","pts":[[454,85],[450,140],[449,193],[491,202]]},
            }
        else:
            lines={
                "pad.outer_lip":{"kind":"fold","pts":FOLD[frame]},
                "sleeve.C_rim":{"kind":"silhouette","pts":RIM[frame]},
                "coupler.crown":{"kind":"step","pts":[obs["cross0"],obs["cross1"]]},
            }
        frames[str(frame)]={"anchors":{NAMES[n]:px for n,px in obs.items()},"lines":lines}
    return {
        "shot":"l4_car01","frames":frames,
        "parts":{
            "sleeve":{"shape":"Four flanged tether sleeves on the weathered 01 corner pods."},
            "coupler":{"shape":"Suspended transverse carriage with two vertical guides; seats in the open well by 2232."},
            "pad":{"shape":"Dark rectangular roof with smooth perimeter plates and four hinged leaves over the centre channel."},
            "pod":{"shape":"Paired white end housings with C-shaped recess, hydraulic rams and dark number."},
        },
        "ratios":[
            "The guide rows span 37-38 m across the car; the sleeve spacing along the car is 52 m.",
            "The crossbar attachment centres are 12.9 m apart. The carriage is 10 m above its seated height at 2224.",
        ],
    }


if __name__=="__main__":
    geometry={name:triangulate(name).tolist() for name in NAMES}
    (SHOT/"hero_fit.json").write_text(json.dumps(geometry,indent=2)+"\n")
    (SHOT/"hero_lines.json").write_text(json.dumps(line_sheet(),indent=1)+"\n")
    for name,point in geometry.items():
        print(name,np.round(point,2))
