"""Rigid tether spans at the car, guide cage and two station collars.

A line in the image is a plane through the solved camera. Successive views
constrain the position and depth of the same steel strand in world space.
"""
from pathlib import Path
import json
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector
from assets.ring.cables import _material

SFM = Path(__file__).resolve().parent / "sfm"
FOCAL = 84.06806303604806 * 1280 / 36
# Each section uses the best-observed central profile between guide stages.
# Width (last entry) is the number of frames over which their glints overlap.
SECTIONS = [(1765,1758,1786,14), (1800,1772,1822,16), (1830,1806,1841,12),
            (1844,1829,1856,12), (1857,1844,1869,12), (1871,1857,1883,12),
            (1885,1871,1899,12), (1900,1887,1914,12), (1918,1902,1931,12),
            (1933,1919,1946,12), (1948,1934,1960,12), (1961,1948,1974,12),
            (1977,1962,1979,12)]
POSES = {}


def sample_camera(cam, frames):
    scene = bpy.context.scene
    original = scene.frame_current
    for f in frames:
        if f not in POSES:
            scene.frame_set(f)
            m = np.array(cam.matrix_world)
            POSES[f] = (m[:3,3].copy(), m[:3,:3].copy())
    scene.frame_set(original)


def ray(f, uv):
    coords = np.array([(uv[0]-640)/FOCAL, (282-uv[1])/FOCAL, -1.])
    return POSES[f][1] @ coords


def fit_point(samples):
    planes, rhs = [], []
    for f, uv in samples:
        r = ray(f, uv)
        m = np.eye(3) - np.outer(r,r)/np.dot(r,r)
        planes.append(m)
        rhs.append(m @ POSES[f][0])
    return np.linalg.lstsq(np.vstack(planes), np.concatenate(rhs), rcond=None)[0]


def _glints(obj, first, last, overlap):
    keys = [(first,0.), (first+overlap,1.), (last-overlap,1.), (last,0.)]
    if first == 1758:
        keys = [(1758,1.), *keys[2:]]
    if last == 1979:
        keys = [*keys[:2], (last,1.)]
    for frame,alpha in keys:
        obj.color = (1.,1.,1.,alpha)
        obj.keyframe_insert('color', index=3, frame=frame)


def _steel():
    materials = []
    for k, value in enumerate((.100,.17,.235,.35,.49,.017,.009,.024,.043)):
        rgb = tuple(value*v for v in ((.46,.52,.52) if k<5 else (.50,.76,.76)))
        mat = _material(f'World tether finish {k}', rgb, .25 if k<5 else .3, k>=5)
        tree = mat.node_tree
        if k<5:
            bsdf=tree.nodes.get('Principled BSDF')
            bsdf.inputs['Specular IOR Level'].default_value=.2
        output = next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL')
        original = output.inputs[0].links[0].from_socket
        mix = tree.nodes.new('ShaderNodeMixShader')
        tree.links.new(tree.nodes.new('ShaderNodeObjectInfo').outputs['Alpha'],mix.inputs[0])
        tree.links.new(tree.nodes.new('ShaderNodeBsdfTransparent').outputs[0],mix.inputs[1])
        tree.links.new(original,mix.inputs[2])
        tree.links.new(mix.outputs[0],output.inputs[0])
        materials.append(mat)
    return materials


def _strand(f, track, data, angles, low, high, star_center):
    keys = np.array(track['keys'])
    vp = data[f]
    theta = math.radians(angles)
    along = np.array([math.cos(theta),math.sin(theta)])
    radial = max(620., abs(vp[1]-282))
    near_uv = vp + radial*along
    cam_pos, rotation = POSES[f]
    far_depth = 0.
    # Rays to the common cable convergence locate the station axis. Near the
    # entry the vanishing point is at infinity and the strands are parallel.
    late = f>=1930
    if late:
        far_depth = -(star_center-cam_pos)@rotation[:,2]
    elif f>=1835:
        sample = [(j,data[j]) for j in range(max(low,f-12),min(high,f+13),3)]
        apex = fit_point(sample)
        far_depth = -np.dot(apex-cam_pos,rotation[:,2])
    if far_depth<20:
        far_depth = 1200.
    # The far-stage cables land behind its forward ignition flange. The
    # foreground fire expands across those fittings at the cut to l3.
    base = cam_pos + ray(f,vp)*far_depth*(1.32 if late else 1.)
    line_of_sight = ray(f,near_uv)
    # The near endpoint lies on its chosen screen ray. Estimate its remaining
    # depth from the planes of all other matched line observations.
    numbers, denoms = [], []
    for j,angle in keys:
        j=int(j)
        if j==f or not low<=j<=high or j not in data:
            continue
        aj=math.radians(angle)
        n=np.cross(ray(j,data[j]), ray(j,data[j]+600*np.array([math.cos(aj),math.sin(aj)])))
        n/=np.linalg.norm(n)
        denoms.append(n@line_of_sight)
        numbers.append(n@(POSES[j][0]-cam_pos))
    preferred = min(far_depth*.58, 65. if f<1820 else 80.)
    # Very short tracks carry angle but insufficient parallax. Their depth
    # comes from their guide section, keeping the inferred cable in front.
    denoms, numbers = np.array(denoms), np.array(numbers)
    weight = .012*max(1,len(denoms))
    depth = np.clip((denoms@numbers+weight*preferred)/(denoms@denoms+weight),preferred*.45,
                    min(far_depth*.94,preferred*1.85))
    if late:
        depth=max(depth,far_depth*.88)
    near = cam_pos + line_of_sight*depth
    direction = near-base
    side = rotation @ np.array([-along[1],-along[0],0.])
    side -= direction * (side@direction)/(direction@direction)
    side /= np.linalg.norm(side)
    normal = np.cross(direction/np.linalg.norm(direction), side)
    # Cylindrical wire/conduit retains its physical section throughout the span.
    width = track['width']*depth/FOCAL
    if track['kind']=='wire':
        width*=.66 if late else .83
    elif late:
        width*=.86
    # The passing rail broadens away from the collar. Size the socket by
    # the measured radial screen distance and continue the spar past view.
    foot_radial=48. if late else 10.
    frac=foot_radial/radial
    base_depth=-(base-cam_pos)@rotation[:,2]
    foot=frac*base_depth/(depth+frac*(base_depth-depth))
    return base, direction, foot, side*width, normal*width


def build_world_fan(cam):
    raw = json.loads((SFM/'cable_tracks.json').read_text())
    data={int(k):np.array(v) for k,v in raw['vp'].items()}
    sample_camera(cam, sorted(data))
    steel = _steel()
    star_center=np.array(bpy.data.objects['station.star'].matrix_world.translation)
    result = []
    for f, low, high, overlap in SECTIONS:
        v, faces, indexes = [], [], []
        candidates = []
        for t in raw['tracks']:
            k=np.array(t['keys'])
            if not k[0,0]<=f<=k[-1,0]:
                continue
            angle=float(np.interp(f,k[:,0],k[:,1]))
            candidates.append((t,angle))
        accepted=[]
        for t,angle in sorted(candidates,key=lambda p: p[0]['width'],reverse=True):
            if t['kind']=='wire':
                if any(abs(((angle-a+180)%360)-180)<.37 for a in accepted):
                    continue
                accepted.append(angle)
            a,axis,foot,s,n=_strand(f,t,data,angle,low,high,star_center)
            if t['kind']=='rail':
                cross=[(-.5,-.065),(-.5,.025),(-.46,.075),(-.335,.075),
                       (-.335,.025),(.395,.025),(.395,.08),(.465,.08),(.5,.025),(.5,-.065)]
                ids=[6,8,6,7,5,7,6,8,6,6]
            else:
                cross=[(.56*math.cos(j*math.tau/6),.56*math.sin(j*math.tau/6)) for j in range(6)]
                ids=[t['shade']]*len(cross)
            off=len(v); count=len(cross)
            # Collar end, shoulder and full rolled section. The narrow socket
            # lets the distant hardware and discharge read through the fan.
            profiles=[(foot,.04),(.35,.30),(1.,1.),(7.,1.20)]
            if t['kind']=='wire':
                profiles=[(foot,.15),(.45,.53),(1.,1.),(7.,1.)]
            for u,radius in profiles:
                v.extend(a+u*axis+(x*s+y*n)*radius for x,y in cross)
            for band in range(len(profiles)-1):
                ring=off+band*count
                for j in range(count):
                    k=(j+1)%count
                    faces.append((ring+j,ring+k,ring+k+count,ring+j+count))
                indexes.extend(ids)
        mesh=bpy.data.meshes.new(f'Rolled tether section {f}')
        mesh.from_pydata(v,[],faces)
        item=bpy.data.objects.new(f'World tether span {f}',mesh)
        bpy.context.scene.collection.objects.link(item)
        for mat in steel: mesh.materials.append(mat)
        for face,idx in zip(mesh.polygons,indexes): face.material_index=idx
        item.visible_shadow=False
        _glints(item,low,high,overlap)
        result.append(item)
    return result


def place_platform(cam, group, side):
    """Opening docking shoes withdraw at a uniform world-space velocity."""
    sample_camera(cam,(1758,1761))
    x,y=((57,173),(1160,282))[side]
    sign=1 if side else -1
    p0=POSES[1758][0]+84*ray(1758,(x,y))
    p1=POSES[1761][0]+84*ray(1761,(x+220*sign,y+95))
    group.rotation_euler=(Matrix(POSES[1758][1].tolist()).to_quaternion()
                          @ group.rotation_euler.to_quaternion()).to_euler()
    for f in (1758,1788):
        group.location=p0+(p1-p0)*(f-1758)/3
        group.keyframe_insert('location',frame=f)
    for fc in group.animation_data.action.fcurves:
        for key in fc.keyframe_points:
            key.interpolation='LINEAR'
