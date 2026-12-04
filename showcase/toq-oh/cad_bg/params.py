import json
from pathlib import Path
import numpy as np
from cad.materials import MATERIALS

SIDE_SCALE = 1.16   # roof of cars A-D (X 34.3 .. 308) is 8.12 body widths long on bg_x3; see notes/blue_green/ANALYSIS.md
A = np.diag([SIDE_SCALE, 1., SIDE_SCALE])
A_INV = np.linalg.inv(A)
A4 = np.eye(4)
A4[:3, :3] = A
A4_INV = np.linalg.inv(A4)


def final_point(p):
    return A @ np.asarray(p)


def survey_point(p):
    return A_INV @ np.asarray(p)


def final_matrix(m):
    return A4 @ m @ A4_INV


def survey_matrix(m):
    return A4_INV @ m @ A4

DATA=json.loads(Path(__file__).with_name('features.json').read_text(encoding='utf-8'))
CARS, LEVELS, HALF_WIDTH=(DATA[k] for k in ('cars','levels','half_width'))
FEATURES=DATA['features']
PREVIEW_MIRROR=DATA['mirror']
BY_ID={f['id']:f for f in FEATURES}
APPLIED={}


def applied(feature, operation, shape):
    """Keep build witnesses for the feature-coverage check."""
    if shape is not None and shape.solids():
        key=feature if isinstance(feature,str) else feature['id']
        APPLIED.setdefault(key,set()).add(operation)


# The mould survey is frozen separately from the articulated mechanism.
from design.features_bg import mechanism_joints
MECHANISM_JOINTS = mechanism_joints(final_point)
DATA['joints']=MECHANISM_JOINTS
JOINTS={j['id']:j for j in MECHANISM_JOINTS}
INTERFACES=DATA['interfaces']
PREVIEW_MATERIALS={**MATERIALS,'body':dict(color=(.103,.53,.035),metallic=0,roughness=.32),
                   'red_panel':dict(color=(.59062,.00212,.01229),metallic=0,roughness=.22),
                   'black':{**MATERIALS['black'],'flat':True},
                   'copper':dict(color=(.49,.23,.10),metallic=.65,roughness=.31)}


def features(car):
    return (f for f in FEATURES if f['car']==car)

