"""Index native Blender artifacts through the mechanical Store, without a CAD claim."""
from pathlib import Path
import sys,json,hashlib,math,shutil,argparse
from mechharness.runtime import Runtime

p=argparse.ArgumentParser();p.add_argument('root',type=Path)
p.add_argument('--build-dir',type=Path);p.add_argument('--delivery-dir',type=Path)
p.add_argument('--face-detail',type=Path)
p.add_argument('--front-dir',type=Path);p.add_argument('--regions',type=Path)
p.add_argument('--door-check',type=Path);p.add_argument('--cad-door-check',type=Path)
p.add_argument('--head-dir',type=Path);p.add_argument('--head-result',type=Path);p.add_argument('--surface-check',type=Path)
p.add_argument('--message')
a=p.parse_args();root=a.root;out=a.delivery_dir or root/'delivery'
build=a.build_dir or root/'clearance-final';rt=Runtime(root);pid='red-ressha-visual'
if not any(p['id']==pid for p in rt.store.projects()):rt.store.create_project('Red Ressha native reconstruction',pid)
tree=json.loads((out/'assembly-tree.json').read_text())
definition=[];instances=[];relations=[]
for node in tree:
    name=node['name'];ident='obj-'+hashlib.sha256(name.encode()).hexdigest()[:16]
    node['id']=ident
ids={node['name']:node['id'] for node in tree}
for node in tree:
    ident=node['id'];parameters={k:v for k,v in node.items() if k not in ('id','name','parent')}
    definition.append({'id':ident,'name':node['name'],'parameters':parameters,'ports':{},
                       'geometry_hash':node.get('evaluated_geometry_sha256'),
                       'native_blend_object':node['name'],'native_blend_path':str(out/'red-ressha.blend')})
    instances.append({'id':ident,'definition_id':ident,'parent_id':ids.get(node['parent']),
                      'pose':{'position':node['location'],'rotation':node['rotation_degrees']},
                      'native_local_matrix':node['matrix_local'],'native_scale':node['scale']})
    if node['name'].startswith(('JOINT_','HEAD_door_')):
        relations.append({'id':'driver-'+ident,'type':'revolute','parent':ids[node['parent']],
                          'child':ident,'axis':[0,0,1] if node['name'].startswith('HEAD_door_') or node['name']=='JOINT_head_flip' else [0,1,0],
                          'origin':[0,0,0],'native_adapter':'native_blender_driver','reference_pose':'folded frame 200',
                          'native_pivot_in_parent':node['location'],
                          'trajectory_path':str(out/'joint-trajectory.json'),
                          'evaluation':'Blender dependency graph; generic CAD solver has not been validated against the native scales and animation'})
build_hashes=json.loads((out/'source-hashes.json').read_text())
current_hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(__file__).parent.glob('*.py')}
for name in ('geometry.py','head.py','face_features.py','face_refinement.py','head_mounting.py','train.py','partition.py','interfaces.py','build_model.py','door_mechanism.py','head_surface_details.py'):
    if current_hashes[name]!=build_hashes[name]:
        raise RuntimeError(f'Model source changed after delivery render: {name}; rebuild before indexing.')
(out/'source-hashes.json').write_text(json.dumps(current_hashes,indent=2),encoding='utf8')
source=(out/'source-hashes.json').read_bytes();source_hash=hashlib.sha256(source).hexdigest()
result=rt.store.import_scene(pid,{'definitions':definition,'instances':instances,'relations':relations,
    'states':{'folded':{'frame':200},'train':{'frame':1},'scope':{'representation':'native Blender mesh; no whole-assembly B-rep',
    'authoring_unit':'approximate mm; root and scene scale retained in native matrices'}},'drivers':{}},source_hash=source_hash,
    message=a.message or ('Conforming eye inserts, embedded helmet details and continuous cast lips; static revision' if a.surface_check else 'Video-grounded rigid door carriers and eight-region face refinement' if a.regions else 'Local nose and mouth refinement with frozen camera evidence' if a.face_detail else 'Reference-led head, common front bearing, native motion and delivery'))
revision=result['revision']
rt.store.record_check(pid,revision,'generic-cad-adapter','not_checked',
    {'scope':'Native mesh definitions and nested scales are indexed; whole-assembly B-rep and generic solver trajectory are not supplied.'},dependencies=list(ids.values()))
audit=json.loads((build/'motion-audit.json').read_text())
if 'blend_sha256' not in audit:
    p=build/'red-ressha.blend';audit.update(blend_path=str(p),blend_sha256=hashlib.sha256(p.read_bytes()).hexdigest())
audit['delivery_blend_sha256']=hashlib.sha256((out/'red-ressha.blend').read_bytes()).hexdigest()
audit['delivery_note']='Same evaluated model; delivery saves frame 200, cameras and named preview state.'
(out/'motion-audit.json').write_text(json.dumps(audit,indent=2),encoding='utf8')
rt.store.record_check(pid,revision,'native-mesh-motion','pass' if audit['failed_frames']==0 else 'fail',audit,dependencies=list(ids.values()))
head_path=a.head_result or root/'validation/head-result.json'
head=json.loads(head_path.read_text());shutil.copy2(head_path,out/'head-comparison.json')
rt.store.record_check(pid,revision,'head-outline-comparison','pass',{'scope':'measurement completed; visible outline, not overall likeness','evidence':head},dependencies=list(ids.values()))
shutil.copy2(root/'cad-interface-check.json',out/'cad-interface-check.json')
for p in (a.front_dir or root/'front-height-corrected').glob('*'):
    if p.suffix in ('.png','.json'):shutil.copy2(p,out/p.name)
front=json.loads((out/'front-bounds.json').read_text())
visibility=front['frontal_face_visibility']
rt.store.record_check(pid,revision,'front-chest-occlusion','pass' if visibility['ratio']==1 else 'fail',
    {'evidence':visibility,'path':str(out/'front-bounds.json')},dependencies=list(ids.values()))
for p in (a.head_dir or root/'head-final').glob('*.png'):shutil.copy2(p,out/p.name)
shutil.copy2((a.head_dir or root/'head-final')/'head-study.blend',out/'head-study.blend')
compare=Path(head['output_dir'])
for name in ('crop_side_by_side.png','crop_overlay.png'):shutil.copy2(compare/name,out/('head-'+name))
if a.face_detail:
    detail=json.loads((a.face_detail/'detail-metrics.json').read_text())
    preservation=json.loads((root/'face-detail/preservation.json').read_text())
    shutil.copy2(a.face_detail/'detail-metrics.json',out/'face-detail-metrics.json')
    shutil.copy2(root/'face-detail/baseline-measured/detail-metrics.json',out/'face-detail-baseline.json')
    shutil.copy2(root/'face-detail/preservation.json',out/'face-preservation.json')
    shutil.copy2(Path(__file__).with_name('face_detail_reference.json'),out/'face-detail-annotation.json')
    shutil.copy2(a.face_detail/'trial.json',out/'face-detail-trial.json')
    for item in a.face_detail.glob('*.png'):shutil.copy2(item,out/('detail-'+item.name))
    for item in (a.face_detail/'comparison').glob('*.png'):shutil.copy2(item,out/('detail-'+item.name))
    rt.store.record_check(pid,revision,'face-detail-comparison','pass',
        {'scope':'Measurement completed: manual nose relief and mouth seam masks; no global likeness threshold.',
         'evidence':detail},dependencies=[ids['FACE_continuous_cast_sculpt']])
    rt.store.record_check(pid,revision,'face-protected-boundary','pass' if preservation['pass'] else 'fail',
        preservation,dependencies=list(ids.values()))
if a.regions:
    shutil.copy2(a.regions/'head-study.blend',out/'head-study.blend')
    for item in a.regions.glob('*.png'):shutil.copy2(item,out/('region-'+item.name))
    detail=json.loads((a.regions/'metrics.json').read_text())
    shutil.copy2(a.regions/'metrics.json',out/'face-region-metrics.json')
    shutil.copy2(a.regions/'provenance.json',out/'face-region-provenance.json')
    shutil.copy2(Path(__file__).with_name('face_regions.json'),out/'face-regions.json')
    rt.store.record_check(pid,revision,'face-regions','pass',{'scope':'Measurement completed against frozen manual masks, not a 3D likeness certificate','evidence':detail},dependencies=list(ids.values()))
    if (out/'revision-scope.json').exists():
        protected=json.loads((out/'revision-scope.json').read_text())
        rt.store.record_check(pid,revision,'non-head-preservation','pass' if protected['pass'] else 'fail',protected,dependencies=list(ids.values()))
if a.door_check:
    door=json.loads(a.door_check.read_text());shutil.copy2(a.door_check,out/'door-check.json')
    passed=door['failed_samples']==0 and door['rigid_panel_carrier_max_matrix_delta']<1e-5
    rt.store.record_check(pid,revision,'head-door-reference-kinematics','pass' if passed else 'fail',
        {'reference':'c4373640ac4f229151120c7a2671eaef.mp4, 14--20 s','topology':'fixed internal pin -> black carrier -> grey panel; same rigid local transforms',
         'dimension_status':'hidden pivot dimensions inferred, not measured from disassembly','evidence':door},dependencies=list(ids.values()))
if a.cad_door_check:
    cad=json.loads(a.cad_door_check.read_text());shutil.copy2(a.cad_door_check,out/'cad-door-check.json')
    rt.store.record_check(pid,revision,'cad-door-carrier-clearance',cad['status'],cad,dependencies=list(ids.values()))
if a.surface_check:
    surface=json.loads(a.surface_check.read_text());shutil.copy2(a.surface_check,out/'surface-check.json')
    for check,status in [('eyes',surface['eyes_pass']),('attachments',surface['attachments_pass'])]:
        rt.store.record_check(pid,revision,'head-surface-'+check,'pass' if status else 'fail',surface,dependencies=list(ids.values()))
(out/'harness-index.json').write_text(json.dumps({'project_id':pid,'revision':revision,'source_hash':source_hash,
    'objects':len(tree),'relationships':len(relations),'store_root':str(root),
    'query':'python examples/red_ressha/inspect_model.py '+str(root)+' --delivery-dir '+str(out)+' --component HEAD_sculpture'},indent=2),encoding='utf8')
for p in out.iterdir():
    if p.is_file() and not p.name.startswith('query-') and p.suffix in ('.png','.blend','.mp4','.json'):
        rt.store.record_artifact(pid,revision,p.suffix[1:],str(p),{'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
print(json.dumps({'project_id':pid,'revision':revision,'objects':len(tree),'failed_frames':audit['failed_frames']}))
