"""Locate the service-pier heads from the rolling views, in station metres."""
import json
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
keys = {k['f']: k for k in json.loads((HERE/'camera_keys.json').read_text())}
def locate(obs):
    systems, offsets = [], []
    for f, x, y in obs:
        key = keys[f]
        direction = Rotation.from_euler('xyz', key['rot'],degrees=True).apply(
            [(x-640)*36/(1280*key['lens']), (282-y)*36/(1280*key['lens']), -1])
        direction /= np.linalg.norm(direction)
        projector = np.eye(3)-np.outer(direction,direction)
        systems.append(projector)
        offsets.append(projector @ key['loc'])
    return np.linalg.lstsq(np.vstack(systems), np.hstack(offsets),rcond=None)[0]
if __name__=='__main__':
    for name,obs in {
      'left fork tip': [(2991,311,119),(2995,254,173),(3001,198,216),(3005,181,232),(3015,175,203)],
      'left of fascia': [(2985,728,83),(2991,306,389),(2995,123,465)],
      'gangway joint': [(2991,702,154),(2995,594,220),(3001,469,321),(3005,400,351),(3015,309,355)],
    }.items():
        p=locate(obs)
        print(name, p.round(1), 'r,az',np.hypot(*p[:2]).round(),np.rad2deg(np.arctan2(p[1],p[0])).round(1))
