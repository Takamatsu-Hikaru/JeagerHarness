"""Parallel world-space cable carriers and strands from the ring-pass camera and angular line traces."""
import json
from pathlib import Path

import numpy as np

D = Path(__file__).resolve().parent
FP = 52.331654070113345 * 1280 / 36
# A carrier section subtends its measured width at a radial distance of 600 px.
WIRE_COUNT = 55
WIRE_ORBIT = 24.0
RAIL_ORBIT = 21.0


def _poses(keys):
    matrices = []
    for key in keys:
        x, y, z = np.deg2rad(key['rot'])
        cx, cy, cz = np.cos([x, y, z])
        sx, sy, sz = np.sin([x, y, z])
        matrices.append([[cz*cy, cz*sy*sx-sz*cx, cz*sy*cx+sz*sx],
                         [sz*cy, sz*sy*sx+cz*cx, sz*sy*cx-cz*sx],
                         [-sy, cy*sx, cy*cx]])
    return np.array(matrices), np.array([key['loc'] for key in keys])


def _trace_angle(track, frames):
    keys = np.asarray(track['keys'])
    return np.interp(frames, keys[:, 0], keys[:, 1])


def _profiles(data, frames):
    rails = [t for t in data['tracks'] if t['kind'] == 'rail']
    for t in rails:
        yield _trace_angle(t, frames), RAIL_ORBIT, t['width'], 0, True
    # Short-lived highlights often split a single steel wire into several tracks.
    # Preserve their radial order through gaps rather than drawing each fragment.
    wires = [t for t in data['tracks'] if t['kind'] == 'wire']
    angles = [_trace_angle(t, frames) for t in wires]
    qs = (np.arange(WIRE_COUNT)+.5)/WIRE_COUNT
    radial = []
    for i, f in enumerate(frames):
        observed = [a[i] for t, a in zip(wires, angles) if t['keys'][0][0] <= f <= t['keys'][-1][0]]
        radial.append(np.quantile(observed, qs))
    rng = np.random.default_rng(102)
    for angle in np.array(radial).T:
        yield angle, WIRE_ORBIT*rng.uniform(.85,1.22), rng.uniform(.52,1.0), int(rng.integers(0,4)), False


def _fit_xy(heading, centres, frames, orbit):
    # Intersect the observed half-lines with trial guide radii, then measure
    # angular error as seen from each solved camera position on the shaft.
    origin = centres[frames == 2060][0]
    relative = centres-origin
    # Prioritize the uninterrupted hero pass; robust loss tolerates track gaps.
    weight = .65 + 1.4*np.exp(-.5*((frames-2060)/27.)**2)
    cross = heading[:,0]*relative[:,1]-heading[:,1]*relative[:,0]
    projection = (heading*relative).sum(axis=1)
    scores = []
    for radius in np.geomspace(12.,48.,29):
        travel = -projection + np.sqrt(np.maximum(.01,radius**2-cross**2))
        intersections = relative+travel[:,None]*heading
        average = np.average(intersections,axis=0,weights=weight)
        middle = np.arctan2(average[1],average[0])
        theta = middle+np.deg2rad(np.arange(-9,9.01,.4))
        candidates = origin+radius*np.c_[np.cos(theta),np.sin(theta)]
        ray = candidates[:,None,:]-centres
        ray /= np.linalg.norm(ray,axis=-1)[:,:,None]
        chord = np.linalg.norm(ray-heading,axis=-1)
        mismatch = np.average(np.sqrt(chord*chord+.05**2)-.05,axis=1,weights=weight)
        # Depth is weakly constrained from nearly parallel backprojections.
        loss = mismatch+.004*np.log(radius/orbit)**2
        k = np.argmin(loss)
        scores.append((loss[k],candidates[k]))
    return min(scores,key=lambda q:q[0])[1]


def _geometry():
    keys = json.loads((D/'camera_fix.json').read_text())['camera']
    data = json.loads((D/'sfm/cable_tracks.json').read_text())
    frames = np.array([k['f'] for k in keys])
    R,C = _poses(keys)
    vp = np.array([data['vp'][str(f)] for f in frames])
    axis = np.array([0,0,1.])
    for angles, orbit, width, shade, rail in _profiles(data,frames):
        theta = np.deg2rad(angles)
        radial = np.einsum('ijk,ik->ij',R,np.c_[np.cos(theta),-np.sin(theta),np.zeros(len(R))])
        # Each film line defines an interpretation plane containing +Z. Its
        # horizontal intersection points toward the strand from the camera.
        sight = np.einsum('ijk,ik->ij',R,np.c_[(vp[:,0]-640)/FP,(282-vp[:,1])/FP,-np.ones(len(R))])
        heading = np.cross(np.cross(sight,radial),axis)[:,:2]
        heading /= np.linalg.norm(heading,axis=1)[:,None]
        xy = _fit_xy(heading,C[:,:2],frames,orbit)
        # For a straight shaft, projected radial offset and projected diameter
        # both vary as 1 / view depth. Their measured ratio sets one physical gauge.
        lateral = np.c_[xy-C[:,:2],np.zeros(len(C))]
        camera = np.einsum('ijk,ij->ik',R,lateral)
        direction = R[:,2,:]
        image_offset = camera[:,:2]-camera[:,2,None]*direction[:,:2]/direction[:,2,None]
        footprint = width*np.linalg.norm(image_offset,axis=1)/np.maximum(600.,abs(vp[:,1]-282))
        gauge = .91*np.percentile(footprint,35)
        facing = np.median(C[(frames>=2040)&(frames<=2090),:2],axis=0)-xy
        facing /= np.linalg.norm(facing)
        yield xy,gauge,facing,shade,rail


def build_cables(cam):
    import bpy
    from assets.ring.cables import _material
    verts,faces,finishes = [],[],[]
    for xy,width,facing,shade,rail in _geometry():
        if rail:
            # Cross-section of a flat-faced carrier, with two rolled edge strips.
            profile = [(-.50,.03),(-.475,.105),(-.42,.105),(-.40,.09),(.40,.09),
                       (.42,.105),(.475,.105),(.50,.03),(.50,-.10),(-.50,-.10)]
            finish = [6,8,7,5,6,7,6,6,6,6]
        else:
            theta = np.arange(8)*2*np.pi/8
            profile = list(zip(.5*np.cos(theta),.5*np.sin(theta)))
            finish = [shade]*8
        across = np.array([-facing[1],facing[0]])
        outline = [xy+width*(across*s+facing*t) for s,t in profile]
        offset = len(verts)
        count = len(outline)
        for z in (-420.,8500.):
            verts.extend([(x,y,z) for x,y in outline])
        for j,idx in enumerate(finish):
            k = (j+1)%count
            faces.append((offset+j,offset+k,offset+count+k,offset+count+j))
            finishes.append(idx)
    mesh = bpy.data.meshes.new('Steel guide strands and carrier flanges')
    mesh.from_pydata(verts,[],faces)
    obj = bpy.data.objects.new('World guide cables',mesh)
    bpy.context.scene.collection.objects.link(obj)
    for i,v in enumerate([.10,.17,.235,.35,.49,.017,.009,.024,.043]):
        rgb = tuple(.82*v*c for c in ((.83,.95,1.) if i<5 else (.60,.91,.91)))
        mesh.materials.append(_material('Guide steel '+str(i),rgb,.50 if i<5 else .30,i>=5))
    mesh.polygons.foreach_set('material_index',np.array(finishes,dtype=np.int32))
    return obj
