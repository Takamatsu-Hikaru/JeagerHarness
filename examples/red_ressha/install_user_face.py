"""Install an accepted user face without rebuilding it or the reviewed helmet.

Run in Blender. Native library append preserves geometry, modifiers and materials.
Generated files live under workspaces/; source assets are always read-only inputs.
"""
from pathlib import Path
import argparse
import hashlib
import json
import math
import sys

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

BASE = Path(__file__).resolve().parents[2]
OUT = BASE / 'workspaces/red-ressha-final-20261106'
ASSETS = Path('C:/Users/user/.codex/visualizations/2026/11/05/01a1abdd-2b97-79a3-9860-05c8f9061e46/red-ressha-head-assets')
HELMET = Path('D:/cadjeagerbench-runtime/red-ressha/head-rebuild/helmet-final-20261105/red-ressha-head.blend')
TRAIN = Path('D:/cadjeagerbench-runtime/red-ressha/delivery-face-refined-v6/red-ressha.blend')
FACE_FILE = ASSETS / 'face-assembly-no-helmet.blend'
NAMES = json.loads((ASSETS/'manifest.json').read_text(encoding='utf-8'))['assembly_objects']


def digest(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def mesh_state(ob):
    if ob.type != 'MESH': return None
    return digest([[list(v.co) for v in ob.data.vertices],
                   [[list(p.vertices), p.material_index, p.use_smooth] for p in ob.data.polygons]])


def evaluated(ob, root):
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = ev.to_mesh()
    mat = root.matrix_world.inverted() @ ev.matrix_world
    result = {'vertices': [list(mat@v.co) for v in mesh.vertices],
              'polygons': [list(p.vertices) for p in mesh.polygons]}
    ev.to_mesh_clear()
    return result


def state(ob):
    return {'type': ob.type, 'parent': ob.parent.name if ob.parent else None,
            'matrix': [list(r) for r in ob.matrix_local], 'raw_mesh': mesh_state(ob),
            'materials': [s.material.name if s.material else None for s in ob.material_slots],
            'modifiers': [(m.name,m.type) for m in ob.modifiers],
            'action': ob.animation_data.action.name if ob.animation_data and ob.animation_data.action else None}


def write(name, obj):
    (OUT/name).write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding='utf-8')


def inspect():
    report = {}
    for label, path in [('user', FACE_FILE), ('helmet', HELMET), ('train', TRAIN)]:
        bpy.ops.wm.open_mainfile(filepath=str(path))
        root = bpy.data.objects.get('HEAD_sculpture')
        report[label] = {'path': str(path), 'sha256': file_hash(path),
                         'frame': bpy.context.scene.frame_current,
                         'root_world': [list(r) for r in root.matrix_world] if root else None,
                         'objects': {o.name: state(o) for o in bpy.data.objects
                                     if label == 'user' or o == root or o in root.children_recursive},
                         'cameras': [o.name for o in bpy.data.objects if o.type=='CAMERA']}
    write('input-audit.json', report)
    print(json.dumps(report['user'], ensure_ascii=False))


def head():
    bpy.ops.wm.open_mainfile(filepath=str(FACE_FILE))
    source_root = bpy.data.objects['HEAD_sculpture']
    source = {name: evaluated(bpy.data.objects[name], source_root) for name in NAMES}
    local = {name: source_root.matrix_world.inverted() @ bpy.data.objects[name].matrix_world for name in NAMES}
    raw = {name: mesh_state(bpy.data.objects[name]) for name in NAMES}
    bpy.ops.wm.open_mainfile(filepath=str(HELMET))
    root = bpy.data.objects['HEAD_sculpture']
    protected = {o.name: state(o) for o in bpy.data.objects if o.name not in NAMES}
    old_count = 0
    for name in NAMES:
        old = bpy.data.objects.get(name)
        if old:
            bpy.data.objects.remove(old, do_unlink=True)
            old_count += 1
    with bpy.data.libraries.load(str(FACE_FILE), link=False) as (src, dst):
        assert set(NAMES).issubset(src.objects)
        dst.objects = list(NAMES)
    print('APPENDED', [(name, ob.name if ob else None) for name,ob in zip(NAMES,dst.objects)])
    for name, ob in zip(NAMES, dst.objects):
        assert ob and ob.name == name
        bpy.context.scene.collection.objects.link(ob)
        ob.parent = root
        ob.matrix_parent_inverse = Matrix.Identity(4)
        ob.matrix_basis = local[name]
    for ob in list(bpy.data.objects):
        if ob.name not in protected and ob.name not in NAMES:
            assert ob.type == 'EMPTY' and not ob.children, ob.name
            bpy.data.objects.remove(ob, do_unlink=True)
    bpy.context.view_layer.update()
    checks = {}
    for name in NAMES:
        ob = bpy.data.objects[name]
        result = evaluated(ob, root)
        assert result['polygons'] == source[name]['polygons']
        error = max((Vector(a)-Vector(b)).length for a,b in zip(result['vertices'],source[name]['vertices']))
        assert len(result['vertices']) == len(source[name]['vertices'])
        assert error < 1e-5 and mesh_state(ob) == raw[name], (name, error)
        checks[name] = {'max_head_local_displacement_mm': error,
                        'raw_mesh_unchanged': True, 'evaluated_vertices': len(result['vertices'])}
    assert protected == {o.name: state(o) for o in bpy.data.objects if o.name in protected}
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'head-installed.blend'))
    write('head-install-checks.json', {'source_face': str(FACE_FILE),'source_face_sha256': file_hash(FACE_FILE),
          'source_helmet': str(HELMET), 'source_helmet_sha256': file_hash(HELMET),
          'operation': 'Append eight user objects in head-local coordinates; no mesh or material edits',
          'old_objects_replaced': old_count, 'imported_objects': NAMES,
          'protected_helmet_and_scene_objects': len(protected), 'protection_pass': True,
          'source_geometry_checks': checks, 'decision': 'pending visual/neighbor review'})
    print('HEAD_INSTALLED', str(OUT/'head-installed.blend'))


def pose_samples(objects):
    poses = []
    for frame in range(1,201):
        bpy.context.scene.frame_set(frame)
        bpy.context.view_layer.update()
        poses.append({o.name: [list(r) for r in o.matrix_world] for o in objects})
    return poses


def train():
    installed = OUT/'head-installed.blend'
    bpy.ops.wm.open_mainfile(filepath=str(installed))
    head_root = bpy.data.objects['HEAD_sculpture']
    objects = [o for o in head_root.children_recursive if o.type=='MESH']
    names = [o.name for o in objects]
    raw = {o.name: mesh_state(o) for o in objects}
    parents = {o.name:o.parent.name for o in objects}
    local = {o.name:o.matrix_local.copy() for o in objects}
    bpy.ops.wm.open_mainfile(filepath=str(TRAIN))
    scene = bpy.context.scene
    root = bpy.data.objects['HEAD_sculpture']
    replaced = [o for o in root.children_recursive if o.type in {'MESH','CURVE'}]
    protected = {o.name:state(o) for o in bpy.data.objects if o not in replaced}
    rig = [o for o in bpy.data.objects if o.type=='EMPTY']
    poses_before = pose_samples(rig)
    scene.frame_set(200)
    for ob in replaced: bpy.data.objects.remove(ob,do_unlink=True)
    with bpy.data.libraries.load(str(installed),link=False) as (src,dst):
        dst.objects = list(names)
    for name,ob in zip(names,dst.objects):
        assert ob.name == name
        scene.collection.objects.link(ob)
        ob.parent = bpy.data.objects[parents[name]]
        ob.matrix_parent_inverse = Matrix.Identity(4)
        ob.matrix_basis = local[name]
    bpy.context.view_layer.update()
    for ob in list(bpy.data.objects):
        if ob.name not in protected and ob.name not in names:
            assert ob.type=='EMPTY' and not ob.children, ob.name
            bpy.data.objects.remove(ob,do_unlink=True)
    assert all(mesh_state(bpy.data.objects[n])==raw[n] for n in names)
    poses_after = pose_samples(rig)
    error = max(abs(a[n][i][j]-b[n][i][j]) for a,b in zip(poses_before,poses_after)
                for n in a for i in range(4) for j in range(4))
    assert error==0, error
    scene.frame_set(200)
    assert protected == {o.name:state(o) for o in bpy.data.objects if o.name in protected}
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'red-ressha-final.blend'))
    write('train-install-checks.json',{'source_train':str(TRAIN),'source_train_sha256':file_hash(TRAIN),
          'source_head':str(installed),'source_head_sha256':file_hash(installed),
          'replaced_old_head_meshes':len(replaced),'installed_head_meshes':len(names),
          'source_head_raw_meshes_unchanged':True,'protected_non_head_objects':len(protected),
          'all_joint_nodes_unchanged':True,'original_head_scale':list(root.scale),
          'pose_samples':200,'pose_range':[1,200],'max_joint_world_matrix_delta':error,
          'scope':'Exact source mesh and rig preservation; not a full-train continuous collision certificate.'})
    print('TRAIN_INSTALLED',str(OUT/'red-ressha-final.blend'))


def previews():
    sys.path.insert(0,str(Path(__file__).parent))
    from build_model import studio_camera,render
    bpy.ops.wm.open_mainfile(filepath=str(OUT/'head-installed.blend'))
    scene=bpy.context.scene
    scene.cycles.use_denoising=True
    scene.render.use_persistent_data=True
    try:
        pref=bpy.context.preferences.addons['cycles'].preferences
        pref.compute_device_type='OPTIX';pref.get_devices()
        for device in pref.devices:device.use=device.type!='CPU'
        scene.cycles.device='GPU'
    except Exception:pass
    render(scene,bpy.data.objects['Camera.regions.photo11'],OUT/'head-front.png',(1024,1366),96)
    camera=studio_camera('Camera.install.oblique',(.62,-1.50,.45),(0,-.06,.17),88)
    render(scene,camera,OUT/'head-oblique.png',(1000,1000),96)
    bpy.ops.wm.open_mainfile(filepath=str(OUT/'red-ressha-final.blend'))
    scene=bpy.context.scene
    scene.cycles.use_denoising=True
    scene.render.use_persistent_data=True
    try:scene.cycles.device='GPU'
    except Exception:pass
    scene.frame_set(200)
    render(scene,bpy.data.objects['Camera.folded.hero'],OUT/'installed-on-train.png',(1000,1200),64)
    root=bpy.data.objects['HEAD_sculpture'];matrix=root.matrix_world.copy()
    camera=studio_camera('Camera.installed.head',matrix@Vector((58,-125,36)),matrix@Vector((0,-4,13)),75)
    render(scene,camera,OUT/'installed-head-closeup.png',(1000,1000),64)
    # Static endpoints and intermediate views document fit; no movie generation.
    for frame in (1,153,174,190):
        scene.frame_set(frame)
        matrix=root.matrix_world.copy()
        camera.location=matrix@Vector((65,-150,55))
        target=matrix@Vector((0,0,11))
        camera.rotation_euler=(target-camera.location).to_track_quat('-Z','Y').to_euler()
        render(scene,camera,OUT/f'head-pose-{frame:03d}.png',(720,720),24)
    print('PREVIEWS_SAVED',str(OUT))


def fit():
    bpy.ops.wm.open_mainfile(filepath=str(OUT/'head-installed.blend'))
    root=bpy.data.objects['HEAD_sculpture']
    def tree(ob):
        data=evaluated(ob,root)
        return BVHTree.FromPolygons(data['vertices'],data['polygons'])
    incoming={name:tree(bpy.data.objects[name]) for name in NAMES}
    optics={name:len(incoming[name].overlap(incoming['smoke transparent curved goggles']))
            for name in ['FACE_continuous_cast_sculpt','gold eye window -1','gold eye window 1']}
    doors=[bpy.data.objects['HEAD_door_'+side] for side in ['L','R']]
    cases=[(i,i) for i in range(0,101,2)]+[(l,r) for l in range(0,101,20) for r in range(0,101,20) if l!=r]
    hits=[]
    for left,right in cases:
        doors[0].rotation_euler.z=math.radians(left)
        doors[1].rotation_euler.z=-math.radians(right)
        bpy.context.view_layer.update()
        crossed=[]
        for door in doors:
            for ob in door.children_recursive:
                if ob.type!='MESH':continue
                door_tree=tree(ob)
                for name,static_tree in incoming.items():
                    count=len(static_tree.overlap(door_tree))
                    if count:crossed.append({'face_object':name,'door_object':ob.name,'triangle_pairs':count})
        if crossed:hits.append({'left_degrees':left,'right_degrees':right,'crossings':crossed})
    report={'lens_surface_crossings':optics,'door_pose_count':len(cases),
            'synchronous_step_degrees':2,'asymmetric_step_degrees':20,'range_degrees':[0,100],
            'failed_door_samples':len(hits),'door_crossings':hits,
            'scope':'Evaluated incoming eight objects versus moving doors/carriers; face/eyes versus lens surface triangles. Discrete checks, not a continuous or whole-train collision test.'}
    write('fit-and-door-checks.json',report)
    print(json.dumps(report))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['inspect','head','train','previews','fit'])
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    OUT.mkdir(parents=True, exist_ok=True)
    {'inspect':inspect, 'head':head, 'train':train, 'previews':previews,'fit':fit}[args.action]()


if __name__ == '__main__': main()
