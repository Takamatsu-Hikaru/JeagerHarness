import json
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
LOCAL = {
    "car.near_left_outlet": (-36.95,-11.4,-5.7), "car.near_right_outlet": (36.95,-11.4,-5.7),
    "car.far_left_outlet": (-36.95,11.4,-5.7), "car.far_right_outlet": (36.95,11.4,-5.7),
    "car.near_left_sleeve": (-27.2,-10.8,20.55), "car.near_right_sleeve": (27.2,-10.8,20.55),
}

# Near/far pod double-nozzle centres followed by the two forward sleeve crowns.
# The far right pod is behind the gate in the first three traces.
OBSERVATIONS = {
    660: ((560,138),(744,102),(630,191),None,(583,70),(725,39)),
    680: ((560,137),(744,100),(630,191),None,(583,68),(725,38)),
    700: ((560,139),(744,100),(630,191),None,(583,71),(725,39)),
    720: ((560,132),(744,96),(630,185),(790,139),(583,64),(725,34)),
    732: ((564,154),(738,111),(631,201),(785,162),(588,96),(720,57)),
    740: ((573,151),(723,96),(632,207),(767,155),(593,108),(707,60)),
    746: ((576,148),(715,87),(633,204),(754,157),(600,108),(700,62)),
}
STEPS = {"car.forward_pod_base": (0,1), "car.rear_pod_base": (2,3)}
SPANS = {"car.forward_roof": (4,5)}
# Offsets from the nozzle to the end of the visible orange-white spindle; cooler
# exhaust continues down through the atmospheric bank, outside this measurement.
FIRE = {660:(26,31),680:(29,34),700:(27,32),720:(32,36),732:(27,32),740:(20,27),746:(19,24)}

def projection(point, camera):
    rc = Rotation.from_euler('xyz',camera['rot'],degrees=True).as_matrix()
    p = (point - camera['loc']) @ rc
    return np.array([640,282]) + camera['lens']*1280/36 * p[...,:2]*[1,-1]/-p[...,2,None]

def basis(values):
    return values[:3], values[3:].reshape(3,3)

def fit():
    cameras = {k['f']:k for k in json.loads((HERE/'sfm/dense_1.json').read_text())}
    local_points = np.array(list(LOCAL.values()))
    def residual(values):
        center, axes = basis(values)
        positions = local_points@axes.T + center
        result = []
        for f, measurements in OBSERVATIONS.items():
            projected = projection(positions,cameras[f])
            result.extend((q-p).tolist() for p,q in zip(measurements,projected) if p is not None)
        return np.array(result).ravel()
    guess = [0,0,0, .3,.15,0, -.15,.45,0, 0,-.12,.3]
    fitted = least_squares(residual,guess,loss='soft_l1',f_scale=2).x
    center, axes = basis(fitted)
    errors = np.linalg.norm(residual(fitted).reshape(-1,2),axis=1)
    fit_data = {"origin":center.tolist(),"basis":axes.tolist(),"local_anchors":LOCAL,
                "median_error":float(np.median(errors)),"max_error":float(np.max(errors))}
    lines = {"shot":"x06_liftoff","frames":{},"parts":{
        "car":{"shape":"SEV-02 shared mesh, four twin-nozzle pods and guides",
               "notes":"Front pod-to-pod chord and sleeve crowns register the forward face. The rear pod chord sets belly depth."}},
             "ratios":["The two forward nozzles span 0.144 of the film width at 660 and 0.109 at 746."]}
    for f,points in OBSERVATIONS.items():
        anchors={k:p for k,p in zip(LOCAL,points) if p is not None}
        features={}
        for spans,kind in ((STEPS,"step"),(SPANS,"silhouette")):
            for name,(a,b) in spans.items():
                if points[a] and points[b]:
                    features[name]={"kind":kind,"pts":[points[a],points[b]]}
        for i,side in enumerate(('left','right')):
            x,y=points[i]
            features[f"car.{side}_flame"]={"kind":"paint","pts":[(x,y),(x-1,y+FIRE[f][i])]}
        lines["frames"][str(f)]={"anchors":anchors,"lines":features}
    (HERE/'car_lines.json').write_text(json.dumps(lines,indent=2)+'\n')
    (HERE/'car_fit.json').write_text(json.dumps(fit_data,indent=2)+'\n')
    print('Seven-frame fit: median %.2f px, max %.2f px' % (np.median(errors),np.max(errors)))

if __name__=='__main__':
    fit()
