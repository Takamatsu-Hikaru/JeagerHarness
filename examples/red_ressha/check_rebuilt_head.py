"""Measure rebuilt head surfaces from actual evaluated Blender geometry.

Run Blender with the candidate .blend and this script, then ``-- --out report.json``.
Coordinates are transformed to HEAD_sculpture local authoring millimetres.
This checks geometry/attachment, not photographic likeness or material quality.
"""
from pathlib import Path
import argparse
import hashlib
import json
import math
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

FACE = 'FACE_continuous_cast_sculpt'
BLUE = 'blue chin frame'
LENS = 'smoke transparent curved goggles'


def geometry(name, without_solidify=False):
    obj = bpy.data.objects.get(name)
    if obj is None or obj.type != 'MESH':
        raise ValueError(f'missing mesh: {name}')
    disabled = []
    if without_solidify:
        for mod in obj.modifiers:
            if mod.type == 'SOLIDIFY' and mod.show_viewport:
                disabled.append(mod); mod.show_viewport = False
    try:
        bpy.context.view_layer.update()
        ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
        data = ev.to_mesh(); data.calc_loop_triangles()
        mat = bpy.data.objects['HEAD_sculpture'].matrix_world.inverted() @ ev.matrix_world
        vertices = [mat @ v.co for v in data.vertices]
        polygons = [tuple(p.vertices) for p in data.polygons]
        triangles = [tuple(t.vertices) for t in data.loop_triangles]
        ev.to_mesh_clear()
    finally:
        for mod in disabled: mod.show_viewport = True
        bpy.context.view_layer.update()
    return {'vertices': vertices, 'polygons': polygons, 'triangles': triangles,
            'tree': BVHTree.FromPolygons(vertices, triangles, all_triangles=True)}


def distribution(values):
    if not values: return {'min': None, 'mean': None, 'p95': None, 'max': None}
    values = sorted(values)
    return {'min': values[0], 'mean': sum(values)/len(values),
            'p95': values[round((len(values)-1)*.95)], 'max': values[-1]}


def kd(points):
    tree = KDTree(len(points))
    for i,p in enumerate(points): tree.insert(p,i)
    tree.balance(); return tree


def symmetry(data, tolerance):
    points = data['vertices']; tree = kd(points)
    distances = [tree.find(Vector((-p.x,p.y,p.z)))[2] for p in points]
    return {'status': 'pass' if max(distances, default=math.inf) <= tolerance else 'fail',
            'method': 'nearest evaluated vertex to reflected coordinate, not vertex-index correspondence',
            'plane': 'head-local X=0', 'evaluated_vertices': len(points),
            'tolerance_mm': tolerance, 'mirror_distance_mm': distribution(distances)}


def ray(tree, x, z, reverse=False):
    return tree.ray_cast(Vector((x,100 if reverse else -100,z)),
                         Vector((0,-1 if reverse else 1,0)),200)[0]


def eye_checks(name, face, lens, max_protrusion, gap_tolerance):
    data = geometry(name); points = data['vertices']
    xmin,xmax = min(p.x for p in points),max(p.x for p in points)
    zmin,zmax = min(p.z for p in points),max(p.z for p in points)
    samples = []; missed_face = missed_lens = missed_eye_back = outside = 0
    for iz in range(17):
        z=zmin+(zmax-zmin)*(iz+.5)/17
        for ix in range(33):
            x=xmin+(xmax-xmin)*(ix+.5)/33
            eye_front=ray(data['tree'],x,z)
            if eye_front is None: outside+=1; continue
            eye_back=ray(data['tree'],x,z,True)
            face_front=ray(face['tree'],x,z)
            lens_front=ray(lens['tree'],x,z)
            lens_back=ray(lens['tree'],x,z,True)
            if eye_back is None: missed_eye_back+=1
            if face_front is None: missed_face+=1
            if lens_back is None or lens_front is None: missed_lens+=1
            sample={'x':x,'z':z,'eye_front_y':eye_front.y,
                    'eye_back_y':eye_back.y if eye_back else None,
                    'face_front_y':face_front.y if face_front else None,
                    'front_protrusion_mm':face_front.y-eye_front.y if face_front else None,
                    'back_embedded_mm':eye_back.y-face_front.y if eye_back and face_front else None,
                    'lens_rear_gap_mm':eye_front.y-lens_back.y if lens_back else None,
                    'lens_thickness_along_y_mm':lens_back.y-lens_front.y if lens_back and lens_front else None}
            samples.append(sample)
    protrusion=[s['front_protrusion_mm'] for s in samples if s['front_protrusion_mm'] is not None]
    embedding=[s['back_embedded_mm'] for s in samples if s['back_embedded_mm'] is not None]
    gaps=[s['lens_rear_gap_mm'] for s in samples if s['lens_rear_gap_mm'] is not None]
    thickness=[s['lens_thickness_along_y_mm'] for s in samples if s['lens_thickness_along_y_mm'] is not None]
    floating=[s for s in samples if s['back_embedded_mm'] is not None and s['back_embedded_mm'] < -.025]
    buried=[s for s in samples if s['front_protrusion_mm'] is not None and s['front_protrusion_mm'] < -.025]
    excessive=[s for s in samples if s['front_protrusion_mm'] is not None and s['front_protrusion_mm'] > max_protrusion]
    intersections=len(data['tree'].overlap(lens['tree']))
    support_ok=bool(samples) and not (missed_face or missed_eye_back or floating or buried or excessive)
    optical_ok=bool(gaps) and not missed_lens and min(gaps)>=gap_tolerance and intersections==0
    return {'status':'pass' if support_ok and optical_ok else 'fail',
            'support_status':'pass' if support_ok else 'fail',
            'optical_status':'pass' if optical_ok else 'fail',
            'method':'interior projected-area ray grid; eyes sampled at actual front and back surfaces',
            'samples_inside_eye':len(samples),'outside_outline_grid_points':outside,
            'missing_face_samples':missed_face,'missing_eye_back_samples':missed_eye_back,
            'missing_lens_samples':missed_lens,'floating_back_samples':len(floating),
            'buried_front_samples':len(buried),'excessive_protrusion_samples':len(excessive),
            'front_protrusion_mm':distribution(protrusion),'back_embedded_mm':distribution(embedding),
            'lens_rear_gap_mm':distribution(gaps),'lens_thickness_along_y_mm':distribution(thickness),
            'lens_intersection_triangle_pairs':intersections,
            'limits':{'support_tolerance_mm':.025,'maximum_front_protrusion_mm':max_protrusion,
                      'minimum_optical_gap_mm':gap_tolerance},
            'samples':samples}


def boundary_loop(data):
    counts={}
    for polygon in data['polygons']:
        for i,a in enumerate(polygon):
            b=polygon[(i+1)%len(polygon)];edge=tuple(sorted((a,b)))
            counts[edge]=counts.get(edge,0)+1
    adj={}
    for (a,b),count in counts.items():
        if count==1: adj.setdefault(a,[]).append(b);adj.setdefault(b,[]).append(a)
    if not adj or any(len(v)!=2 for v in adj.values()):
        raise ValueError('front surface boundary is absent or branches')
    start=min(adj);path=[start];prev=None;cur=start
    while True:
        nxt=next(v for v in adj[cur] if v!=prev)
        if nxt==start: break
        if nxt in path: raise ValueError('boundary traversal does not form one loop')
        path.append(nxt);prev,cur=cur,nxt
    if len(path)!=len(adj): raise ValueError('front surface has multiple boundary loops')
    return [data['vertices'][i] for i in path]


def blue_interface(tolerance):
    try:
        face=geometry(FACE,True);blue=geometry(BLUE,True)
        face_boundary=boundary_loop(face);blue_boundary=boundary_loop(blue)
        left=[i for i,p in enumerate(blue_boundary) if p.x<-.1]
        right=[i for i,p in enumerate(blue_boundary) if p.x>.1]
        if not left or not right: raise ValueError('blue boundary does not span both sides')
        a=max(left,key=lambda i:blue_boundary[i].z);b=max(right,key=lambda i:blue_boundary[i].z)
        a,b=sorted((a,b))
        paths=[blue_boundary[a:b+1],blue_boundary[b:]+blue_boundary[:a+1]]
        ftree=kd(face_boundary)
        distances=[[ftree.find(p)[2] for p in path] for path in paths]
        means=[sum(d)/len(d) for d in distances];inner=0 if means[0]<means[1] else 1
        # Infer an inner arc only when the two boundary routes are separable.
        # The more distant route is the outside edge, never the shared seam.
        if means[1-inner] < means[inner]+.20 or len(paths[inner])<5:
            raise ValueError(f'cannot reliably separate inner/outer arc (means {means})')
        detail=distances[inner]
        return {'status':'pass' if max(detail)<=tolerance else 'fail',
                'method':'front surfaces before Solidify; two blue boundary routes between highest left/right endpoints; closer route is inner seam',
                'tolerance_mm':tolerance,'inner_samples':len(detail),'inner_distance_mm':distribution(detail),
                'other_route_mean_distance_mm':means[1-inner],
                'inner_boundary_points':[list(p) for p in paths[inner]],
                'scope':'blue inner front boundary to face front boundary; not outer blue silhouette or full solid collision'}
    except ValueError as exc:
        return {'status':'unsupported','reason':str(exc),'scope':'shared front seam identification'}


def cut_segments(data,axis,offset,z_range=(2,16.5)):
    segments={};coplanar=0
    for triangle in data['triangles']:
        pts=[data['vertices'][i] for i in triangle]
        ds=[p[axis]-offset for p in pts]
        if max(abs(d) for d in ds)<1e-7:coplanar+=1;continue
        hits=[]
        for i,p in enumerate(pts):
            q=pts[(i+1)%3];d,e=ds[i],ds[(i+1)%3]
            if abs(d)<1e-7:hits.append(p.copy())
            if d*e<0:hits.append(p.lerp(q,d/(d-e)))
        unique={tuple(round(c,7) for c in p):p for p in hits}
        if len(unique)!=2:continue
        a,b=list(unique.values())
        if max(a.z,b.z)<z_range[0] or min(a.z,b.z)>z_range[1]:continue
        if (a-b).length<1e-7:continue
        key=tuple(sorted(tuple(round(v,6) for v in p) for p in (a,b)))
        segments[key]=[list(a),list(b)]
    return {'axis':'XYZ'[axis],'offset_mm':offset,'segments':list(segments.values()),
            'coplanar_triangles_omitted':coplanar}


def section_svg(path,sections):
    # A diagram of measured cuts only; it does not synthesize a target profile.
    cells=[];w=260;h=300
    for index,(label,section) in enumerate(sections.items()):
        axis=section['axis'];horiz=1 if axis=='X' else 0
        points=[p for line in section['segments'] for p in line]
        if not points:continue
        lo=min(p[horiz] for p in points);hi=max(p[horiz] for p in points)
        zl=min(p[2] for p in points);zh=max(p[2] for p in points)
        scale=min((w-40)/max(hi-lo,.01),(h-50)/max(zh-zl,.01))
        lines=[]
        for a,b in section['segments']:
            x1=20+(a[horiz]-lo)*scale;y1=h-20-(a[2]-zl)*scale
            x2=20+(b[horiz]-lo)*scale;y2=h-20-(b[2]-zl)*scale
            lines.append(f'<line x1="{x1:.3f}" y1="{y1:.3f}" x2="{x2:.3f}" y2="{y2:.3f}" stroke="#238eae" stroke-width="1"/>')
        cells.append(f'<g transform="translate({(index%4)*w},{(index//4)*h})"><text x="12" y="18" fill="#e6edf4" font-size="14">{label} (mm)</text>'+''.join(lines)+'</g>')
    path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{4*w}" height="{math.ceil(len(sections)/4)*h}" viewBox="0 0 {4*w} {math.ceil(len(sections)/4)*h}"><rect width="100%" height="100%" fill="#18202b"/>'+''.join(cells)+'</svg>',encoding='utf-8')


def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True)
    p.add_argument('--symmetry-tolerance',type=float,default=.001)
    p.add_argument('--interface-tolerance',type=float,default=.03)
    p.add_argument('--minimum-lens-gap',type=float,default=.05)
    p.add_argument('--eye-max-protrusion',type=float,default=.25)
    p.add_argument('--render-levels',action='store_true',help='evaluate Subdivision modifiers at their saved render level')
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);a.out.parent.mkdir(parents=True,exist_ok=True)
    if a.render_levels:
        for obj in bpy.data.objects:
            for mod in obj.modifiers:
                if mod.type=='SUBSURF':mod.levels=mod.render_levels
        bpy.context.view_layer.update()
    face=geometry(FACE);lens=geometry(LENS)
    eyes={str(sign):eye_checks(f'gold eye window {sign}',face,lens,a.eye_max_protrusion,a.minimum_lens_gap) for sign in (-1,1)}
    sections={f'YZ x={x}':cut_segments(face,0,x) for x in (0,1.5,3,5)}
    sections.update({f'XZ y={y}':cut_segments(face,1,y) for y in (-12.4,-12,-11.5,-11)})
    section_path=a.out.with_name(a.out.stem+'-sections.json')
    section_path.write_text(json.dumps({'units':'head-local mm','source':'actual evaluated triangle-plane intersections','sections':sections},indent=2),encoding='utf-8')
    svg_path=a.out.with_name(a.out.stem+'-sections.svg');section_svg(svg_path,sections)
    report={'blend':bpy.data.filepath,'blend_sha256':hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),
            'units':'head-local authoring mm','geometry_evaluation':'saved render subdivision levels' if a.render_levels else 'viewport modifier levels in saved candidate',
            'face_symmetry':symmetry(face,a.symmetry_tolerance),'eyes':eyes,
            'blue_interface':blue_interface(a.interface_tolerance),
            'sections_json':str(section_path),'sections_svg':str(svg_path),
            'scope':'symmetry, sampled surface support and optical ordering, shared seam, actual sections; not likeness or full motion collision'}
    checks=[report['face_symmetry']['status'],report['blue_interface']['status']]+[x['status'] for x in eyes.values()]
    report['status']='pass' if all(x=='pass' for x in checks) else 'fail' if 'fail' in checks else 'incomplete'
    a.out.write_text(json.dumps(report,indent=2),encoding='utf-8')
    compact={k:v for k,v in report.items() if k!='eyes'}
    compact['eyes']={k:{f:v for f,v in eye.items() if f!='samples'} for k,eye in eyes.items()}
    compact['blue_interface']={k:v for k,v in report['blue_interface'].items() if k!='inner_boundary_points'}
    print(json.dumps(compact,indent=2))


if __name__=='__main__':main()
