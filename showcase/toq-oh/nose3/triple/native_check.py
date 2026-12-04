"""Verify the saved RGB .blend in a separate background Blender.

blender -b <file.blend> -t 4 --python-exit-code 1 -P native_check.py
The verifier reads Studio STL triangles and transforms directly, independently
of the authoring script and of the CAD sources. It never saves the opened file.
"""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np

ROOT=Path(__file__).resolve().parents[2]
STL=np.dtype([('normal','<f4',3),('vertices','<f4',(3,3)),('attr','<u2')])


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for buf in iter(lambda:f.read(1024*1024),b''):
            h.update(buf)
    return h.hexdigest()


def facet_digest(records):
    # Include orientation, allow face order / cyclic vertex shifts to change.
    tri=np.ascontiguousarray(np.concatenate(records,axis=0),dtype='<f4')
    tri[tri==0]=0
    first=np.lexsort((tri[:,:,2],tri[:,:,1],tri[:,:,0]),axis=1)[:,:1]
    ix=(first+np.arange(3))%3
    v=tri[np.arange(len(tri))[:,None],ix].reshape(len(tri),9).view('V36').ravel()
    v.sort()
    return hashlib.sha256(v.tobytes()).hexdigest(),len(v)


def native_faces(obj):
    mesh=obj.data
    if len(mesh.loops)!=3*len(mesh.polygons):
        raise ValueError(obj.name+' contains non-triangle faces')
    coords=np.empty((len(mesh.vertices),3),np.float32)
    faces=np.empty(3*len(mesh.polygons),np.int32)
    materials=np.empty(len(mesh.polygons),np.int32)
    mesh.vertices.foreach_get('co',coords.ravel())
    mesh.loops.foreach_get('vertex_index',faces)
    mesh.polygons.foreach_get('material_index',materials)
    tri=coords[faces.reshape(-1,3)]
    for mi in np.unique(materials):
        yield obj.material_slots[int(mi)].material.name,tri[materials==mi]


def check(scene_path,out):
    scene=bpy.context.scene
    file=Path(bpy.data.filepath)
    if not file.is_file():
        raise RuntimeError('Pass the saved .blend file to Blender before running the verifier')
    spec=read(scene_path/'scene.json')
    anim=read(scene_path/'animation.json')
    groups={p['id']:p for p in spec['parts']}
    issues=[]
    checked_meshes=0
    facet_total=0
    counts={}
    material_signatures={}
    roots={}
    corners={}
    for key,g in groups.items():
        node=scene.objects.get(key)
        if node is None or node.type!='EMPTY':
            raise ValueError('Missing joint group '+key)
        roots[key]=node
        want=defaultdict(list)
        got=defaultdict(list)
        for p in g['pieces']:
            triangles=np.memmap(scene_path/p['mesh'],mode='r',dtype=STL,offset=84)['vertices']
            want[p['material']].append(triangles)
        child=list(node.children)
        for o in child:
            if o.type!='MESH':
                issues.append('Nonmesh group child: '+o.name)
                continue
            if (len(o.modifiers) or len(o.constraints) or o.animation_data or o.hide_render or o.hide_viewport or
                not np.allclose(np.array(o.matrix_basis),np.eye(4),atol=5.e-6,rtol=0) or not np.allclose(np.array(o.matrix_parent_inverse),np.eye(4),atol=5.e-6,rtol=0)):
                issues.append('Rigid visible mesh contract differs for '+o.name)
            for mat,t in native_faces(o):
                got[mat].append(t)
        lo=np.array([np.inf]*3)
        hi=-lo
        signatures={}
        for material in sorted(want.keys()|got.keys()):
            if material not in want or material not in got:
                issues.append(key+' has a missing/extra material '+material)
                continue
            ref,n=facet_digest(want[material])
            native,count=facet_digest(got[material])
            if count!=n or ref!=native:
                issues.append(f'{key} {material}: {n} Studio triangles, {count} Blender triangles, oriented-facet hash mismatch')
            for ti in want[material]:
                lo=np.minimum(lo,ti.min(axis=(0,1)))
                hi=np.maximum(hi,ti.max(axis=(0,1)))
            facet_total+=n
            signatures[material]={'count':n,'sha256':ref,'native_sha256':native}
        material_signatures[key]=signatures
        # The nose material patches are reassembled as moulded editable pieces.
        if key not in ('g_f_nose','b_f_nose','g_s_nose','b_s_nose') and len(child)!=len(g['pieces']):
            issues.append(key+' object count differs from its STL list')
        checked_meshes+=len(child)
        counts[key]={'editable_meshes':len(child),'published_STL_pieces':len(g['pieces'])}
        corners[key]=np.array([[x,y,z,1.] for x in (lo[0],hi[0]) for y in (lo[1],hi[1]) for z in (lo[2],hi[2])])
    n=anim['frame_count']
    ref={key:np.asarray(ts).reshape(-1,4,4) for key,ts in anim['tracks'].items()}
    if set(ref)!=set(roots):
        issues.append('joint groups and tracks differ')
    if scene.frame_start!=0 or scene.frame_end!=n-1 or scene.render.fps/scene.render.fps_base!=anim['fps']:
        issues.append('timeline frame span or fps differs')
    events=sorted((e['frame'],e['name']) for e in anim['events'])
    stored=sorted((m.frame,m.name) for m in scene.timeline_markers if not m.camera)
    if events!=stored:
        issues.append('native motion markers differ')
    cameras=sorted((m.frame,m.camera.name) for m in scene.timeline_markers if m.camera)
    if not cameras or cameras[0][0]!=0:
        issues.append('first shot is not bound to frame 0')
    err=0.
    corner_err=0.
    world_worst=None
    for i in range(n):
        scene.frame_set(i)
        for key,node in roots.items():
            actual=np.asarray(node.matrix_world)
            delta=actual-ref[key][i]
            err=max(err,float(np.abs(delta).max()))
            difference=corners[key]@delta.T
            biggest=float(np.linalg.norm(difference[:,:3],axis=1).max())
            if biggest>corner_err:
                corner_err=biggest
                world_worst={'group':key,'frame':i}
    if err>=.0003 or corner_err>=.01:
        issues.append(f'native transform mismatch: maximum component {err}, bounding corner {corner_err} mm')
    report=dict(blend=str(file),blend_sha256=sha(file),scene=str(scene_path),
                scene_sha256=sha(scene_path/'scene.json'),animation_sha256=sha(scene_path/'animation.json'),
                groups=len(roots),mesh_objects=checked_meshes,published_stls=sum(len(g['pieces']) for g in groups.values()),
                oriented_triangles=facet_total,material_hashes_by_group=material_signatures,group_counts=counts,
                frames=n,group_frames_compared=n*len(roots),maximum_matrix_element_error=err,
                worst_world_corner_error_mm=corner_err,world_worst=world_worst,
                motion_markers=events,camera_cuts=cameras,issues=issues,passed=not issues)
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,ensure_ascii=False,indent=1),encoding='utf8')
    print('Native RGB check:',n,'frames;',checked_meshes,'objects;',facet_total,'triangles;',corner_err,'mm;',len(issues),'issues',flush=True)
    if issues:
        raise ValueError('\n'.join(issues))


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--scene',type=Path,default=ROOT.parent/'toq-oh/export/scene_triple_RGB')
    cli.add_argument('--report',type=Path,default=ROOT/'notes/triple/checks/final_native.json')
    parsed=cli.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    check(parsed.scene,parsed.report)

