"""Register the star-station SfM component to the clamp-station coordinate frame.

The original velocity join made the camera fly back across the first rim. Its
1995--2025 saddle rays define the first camera and station only up to similarity.
The upper rim leaving the lens at 2038--2044 constrains that free transform.
A smoothstep joins the two overlapping camera trajectories. Nothing on either
station moves, before the cable-axis alignment.
"""
import json
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

D = Path(__file__).resolve().parent
TRANSLATION = np.array([.0012, 4.1848, -9.5713])
ROTATION_VECTOR = np.array([.0406, .0305, -.0074])
SCALE = 1.0438
JOIN = (2028, 2046)


def register():
    keys = json.loads((D / 'layout_r2.json').read_text())['camera']
    pivot = np.asarray(next(k['loc'] for k in keys if k['f'] == 2036))
    basis = Rotation.from_rotvec(ROTATION_VECTOR).as_matrix() * SCALE
    similarity = np.eye(4)
    similarity[:3, :3] = basis
    similarity[:3, 3] = pivot + TRANSLATION - basis @ pivot
    for k in keys:
        u = np.clip((k['f'] - JOIN[0]) / (JOIN[1] - JOIN[0]), 0, 1)
        w = 1 - u*u*(3 - 2*u)
        if w == 0:
            continue
        turn = Rotation.from_rotvec(w * ROTATION_VECTOR)
        shift = np.asarray(k['loc']) - pivot
        k['loc'] = (pivot + w*TRANSLATION + turn.apply(shift)*(1+w*(SCALE-1))).tolist()
        k['rot'] = (turn * Rotation.from_euler('xyz', k['rot'], degrees=True)).as_euler('xyz', degrees=True).tolist()
    stabilize_axis(keys, similarity)


def stabilize_axis(keys, early):
    """Use cable convergence to resolve the pitch ambiguity in the ring solve."""
    layout = json.loads((D / 'layout_r2.json').read_text())
    observations = json.loads((D / 'sfm/cable_tracks.json').read_text())
    frames = np.array([k['f'] for k in keys])
    centres = np.array([k['loc'] for k in keys])
    rotations = Rotation.from_euler('xyz', [k['rot'] for k in keys], degrees=True).as_matrix()
    focal = 52.331654070113345*1280/36
    vp = gaussian_filter1d(np.array([observations['vp'][str(f)] for f in frames]), 1.6, axis=0, mode='nearest')
    sight = np.c_[(vp[:,0]-640)/focal, (282-vp[:,1])/focal, -np.ones(len(vp))]
    axis = (rotations @ sight[:,:,None])[:,:,0]
    axis /= np.linalg.norm(axis, axis=1, keepdims=True)
    z_axis = np.array([0,0,1])
    turns = np.cross(axis, z_axis)
    sine = np.linalg.norm(turns, axis=1)
    turns *= (np.arctan2(sine,axis[:,2])/sine)[:,None]
    alignment = Rotation.from_rotvec(turns).as_matrix()
    corrected = alignment @ rotations

    def about(rotation, original, destination):
        transform = np.eye(4)
        transform[:3,:3] = rotation
        transform[:3,3] = destination - rotation @ original
        return transform

    def project(points, centre, rotation):
        local = (points-centre) @ rotation
        return np.stack((640-focal*local[...,0]/local[...,2],282+focal*local[...,1]/local[...,2]),axis=-1)

    def weight(t):
        t = np.clip(t,0,1)
        return t*t*(3-2*t)

    star = (early @ np.array(layout['star']))[:3,3]
    clamp = np.array(layout['clamp'])[:3,3]
    at = lambda f: int(f-frames[0])
    star_fixed = clamp + alignment[at(2044)] @ (star-clamp)
    star_transform = about(alignment[at(2005)], star, star_fixed)
    clamp_transform = about(alignment[at(2085)], clamp, clamp)
    near = star_fixed + (alignment @ (centres-star)[:,:,None])[:,:,0]
    far = clamp + (alignment @ (centres-clamp)[:,:,None])[:,:,0]
    mix = weight((frames-2029)/15)[:,None]
    position = near*(1-mix)+far*mix
    names = ('lower_lip','corner','rail','toe','side','right_jaw')
    marks = np.array([layout['points']['clamp.'+n] for n in names])
    hardware = (marks-clamp) @ clamp_transform[:3,:3].T + clamp
    yaw = 0.
    for i, f in enumerate(frames):
        if not 2045 <= f <= 2115:
            continue
        observed = project(marks, centres[i], rotations[i])
        centre_px = project(clamp, centres[i], rotations[i])
        weights = np.array([1,1,1,1,1,1.2 if f>=2107 else .01])
        def residual(v):
            c = position[i]+v[:3]
            # Rotation about the shaft preserves its vanishing point.
            r = Rotation.from_rotvec(z_axis*v[3]).as_matrix() @ corrected[i]
            joints = (project(hardware,c,r)-observed)*weights[:,None]
            return np.r_[joints.ravel(),(project(clamp,c,r)-centre_px)*.45,v[:3]*.10,v[3]*35]
        adjust = least_squares(residual,[0,0,0,0],loss='soft_l1',f_scale=3).x*weight((f-2045)/17)
        position[i] += adjust[:3]
        yaw = adjust[3]
        corrected[i] = Rotation.from_rotvec(z_axis*yaw).as_matrix() @ corrected[i]

    last = at(2115)
    velocity = (position[last]-position[last-4])/4
    for i in range(last+1,len(frames)):
        t = i-last
        position[i] = position[last]+t*velocity
        position[i,2] += .5*.115*t*t
        corrected[i] = Rotation.from_rotvec(z_axis*yaw).as_matrix() @ corrected[i]
    for k,c,r in zip(keys,position,corrected):
        k['loc'] = c.tolist()
        k['rot'] = Rotation.from_matrix(r).as_euler('xyz',degrees=True).tolist()
    first = layout['camera'][0]
    base = Rotation.from_euler('xyz',first['rot'],degrees=True).as_matrix()
    flash = about(corrected[0] @ base.T * SCALE,np.asarray(first['loc']),position[0])
    doc = {'camera': keys, 'early_matrix': (star_transform @ early).tolist(),
           'clamp_matrix': clamp_transform.tolist(), 'fx_matrix': flash.tolist()}
    (D/'camera_fix.json').write_text(json.dumps(doc,separators=(',',':')))


if __name__ == '__main__':
    register()
