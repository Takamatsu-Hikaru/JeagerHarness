"""Fit a stationary transfer guide in Ark metres. Run with project Python.

The curve and the distance timetable are independent data in the saved rig.
The middle window measurements in HELD_OUT never enter the solve.
"""
import json
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.optimize import least_squares

from cabin_survey import BROADSIDES, OTHER_TRACES, basis


HERE = Path(__file__).resolve().parent
SCALE = 4.25
# Approximate survey stations along the approach, deck return bend and dispatch leg.
# Coordinates refer to the centre between the two runners, at their contact height.
DATUM = np.array([
    [1420,-550,250], [1388,-315,327], [1342,-263,324], [1220,-204,295], [1000,-173,220],
    [817,-199,102], [715,-216,43], [682,-190,28], [682,-132,25],
    [738,-17,16], [903,50,-37], [1220,62,-49], [1650,80,-49],
], dtype=float)


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def pose(curve, t):
    back = -unit(curve(t, 1))
    side = unit(np.cross([0, 0, 1], back))
    up = np.cross(back, side)
    # Local contact under the two mounting shoes to the window face.
    return curve(t) + SCALE * (2.745 * up + 2.88 * back), side


def fit():
    trace = OTHER_TRACES | {int(f): (x, y) for f, x, y, _, _ in BROADSIDES}
    frames = np.array(sorted(trace))
    uv = np.array([trace[f] for f in frames])
    # At 3023 the pane is still distinct. At 3029 and 3040 the old marks
    # fall below the receding roof. Use the side of the 25 px tolerance
    # nearest the filmed cabin, retaining the original marks in the audit.
    for frame, aim in {3023:(474,278), 3029:(459,288), 3040:(435,305)}.items():
        uv[np.searchsorted(frames,frame)] = aim
    axes, origin, focal = map(np.stack, zip(*(basis(f) for f in frames)))
    # Timetable estimate in metres. This is optimized along with the fixed guide.
    knots = np.r_[0, np.cumsum(np.linalg.norm(np.diff(DATUM,axis=0),axis=1))]
    seeds = np.interp(frames, [2992,2999,3001,3005,3010,3014,3019,3029,3040,3054,3060],
                      knots[:11])
    spans = np.vstack(([[3001,995,514,670,5],[3003,811,405,411,4]], BROADSIDES))
    broad = np.searchsorted(frames, spans[:,0])

    def unpack(params):
        ctrl = params[:DATUM.size].reshape(DATUM.shape)
        return CubicSpline(knots, ctrl, bc_type='natural'), params[DATUM.size:]

    def screen(pos):
        eye = np.einsum('nij,nj->ni', axes, pos-origin)
        return [640,282] + np.c_[-eye[:,0],eye[:,1]]*(focal/eye[:,2])[:,None]

    def residual(params):
        curve, t = unpack(params)
        p, side = pose(curve,t)
        width = SCALE*5.3*side
        span = (screen(p+width)-screen(p-width))[broad]
        angle = np.deg2rad(spans[:,4])
        observed = spans[:,3,None]*np.c_[np.cos(angle),np.sin(angle)]
        eye = np.einsum('nij,nj->ni',axes,p-origin)
        depth = -eye[:,2]
        uv_error = ((np.array([640,282])-uv)*depth[:,None] +
                    np.c_[eye[:,0],-eye[:,1]]*focal[:,None]) / np.maximum(60,depth)[:,None]
        # Offscreen estimates constrain entry direction without dominating the
        # photographed front. The deck and guide endpoints fix the world scale.
        uv_error[:2] *= .5
        control = (curve(knots)-DATUM)*np.array([.14,.19,.16])
        control[[0,-2,-1]] *= 5
        return np.r_[uv_error.ravel(), .17*(span-observed).ravel(),
                     (depth[:3] - [47,79,134])*1.0,
                     control.ravel(), .09*(t-seeds),
                     (.21*np.diff(curve(knots)-DATUM,axis=0)).ravel()]

    solve = least_squares(residual,np.r_[DATUM.ravel(),seeds],ftol=1e-9)
    curve,t = unpack(solve.x)
    assert np.all(np.diff(t)>0)
    # Dense equal-distance samples give Blender a native, stationary 3D path.
    grid = np.linspace(0,knots[-1],16001)
    length = np.r_[0,np.cumsum(np.linalg.norm(np.diff(curve(grid),axis=0),axis=1))]
    dist = np.interp(t,grid,length)
    uniform = np.linspace(0,length[-1],int(length[-1]/1.5)+1)
    samples = curve(np.interp(uniform,length,grid))
    # The return rolls slowly round the deck bend, then accelerates on the
    # outboard straight. 3060 is the last supplied position. The exit
    # boundary is the first wholly clear frame, including the trailing shell.
    frames = np.r_[2985, frames[:-1], 3055, 3057, 3060, 3062, 3066, 3089]
    dist = np.r_[0,dist[:-1],dist[-2]+54,dist[-2]+93,dist[-1],
                 dist[-1]+425,length[-1],length[-1]]
    assert np.all(np.diff(dist)>=0)
    law = PchipInterpolator(frames,dist)
    data = dict(scale=SCALE, length=length[-1], samples=samples.round(5).tolist(),
                keys=list(zip(frames.tolist(),dist.round(5).tolist(),
                              law.derivative()(frames).round(5).tolist())))
    (HERE/'transfer_rail.json').write_text(json.dumps(data,separators=(',',':')))
    print('guide length',length[-1], 'm')
    print('controls',curve(knots).round(1))
    print('fit frames, position errors',np.c_[sorted(trace),screen(pose(curve,t)[0])-uv].round(2))
    print('distance keys',np.c_[frames,dist].round(1))


if __name__ == '__main__':
    fit()
