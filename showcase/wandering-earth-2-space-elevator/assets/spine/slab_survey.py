"""Reconstruct late structural features from manually matched frame observations."""
import json
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
SHOT = HERE.parents[1] / 'shots/l8_spine'
KEYS = {k['f']: k for k in json.loads((SHOT/'sfm/keys_0.json').read_text())}
FOCAL = KEYS[2919]['lens'] * 1280 / 36
OBSERVATIONS = {
    'sunlit angular shelf': [(2949,(228,506)),(2939,(377,268))],
    'starboard tower seam': [(2949,(655,316)),(2939,(705,135)),(2959,(630,475))],
}

def pose(frame):
    key = KEYS[frame]
    orientation = Rotation.from_euler('xyz',key['rot'],degrees=True).as_matrix()
    return np.array(key['loc']),orientation

def project(frame,point):
    center,orientation = pose(frame)
    right,up,back = (point-center) @ orientation
    return np.array([640-right*FOCAL/back,282+up*FOCAL/back])

def triangulate(observations):
    def residuals(world):
        return np.concatenate([project(f,world)-pixel for f,pixel in observations])
    f,(x,y) = observations[0]
    center,orientation = pose(f)
    ray = orientation @ [(x-640)/FOCAL,(282-y)/FOCAL,-1]
    xyz = least_squares(residuals,center+75*ray,loss='huber',f_scale=3).x
    depth = -((xyz-center) @ orientation)[2]
    errors = np.linalg.norm(residuals(xyz).reshape(-1,2),axis=1)
    return dict(observations=observations,xyz=xyz.round(4).tolist(),
                first_view_depth=round(float(depth),4),error_px=errors.round(2).tolist())

if __name__ == '__main__':
    result={name:triangulate(views) for name,views in OBSERVATIONS.items()}
    (HERE/'slab_triangulation.json').write_text(json.dumps(result,indent=2)+'\n')
