"""Real Blender operator/modifier tests and feedback promotion guards."""
import hashlib
import asyncio
import json
import subprocess
import sys
from pathlib import Path
from datetime import timedelta
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"src"))
from mechharness.refine import refinement_action, find_blender_executable

BLENDER = str(find_blender_executable())


def run_script(folder, code, *args):
    script = folder/"probe.py"; script.write_text(code, encoding="utf-8")
    r = subprocess.run([BLENDER,"--background","--factory-startup","--python-exit-code","1","--python",str(script),"--",*[str(x) for x in args]], capture_output=True,text=True,timeout=120)
    assert r.returncode == 0, r.stdout+r.stderr
    return r.stdout


@pytest.fixture
def asset(tmp_path):
    path = tmp_path/"input.blend"
    run_script(tmp_path, '''
import bpy,sys,math
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
bpy.ops.mesh.primitive_grid_add(x_subdivisions=20,y_subdivisions=20,size=2)
o=bpy.context.object;o.name='Surface';o.rotation_euler.z=.3;o.scale=(.1,.1,.1)
g=o.vertex_groups.new(name='border')
for v in o.data.vertices:
    v.co.z=.12*math.exp(-12*(v.co.x*v.co.x+v.co.y*v.co.y))
    if max(abs(v.co.x),abs(v.co.y))>.85:g.add([v.index],1,'REPLACE')
bpy.ops.mesh.primitive_cube_add(size=.2,location=(2,0,0));bpy.context.object.name='Unchanged'
bpy.ops.object.light_add(type='SUN');bpy.context.object.rotation_euler=(.3,.2,.1)
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])
''', path)
    return path


@pytest.mark.parametrize("operation,settings", [
    ("proportional_translate", {"selection":{"nearest":[0,0,.12]},"delta":[0,0,.08],"radius":.6}),
    ("smooth_vertices", {"selection":{"bounds":[[-.5,-.5,-1],[.5,.5,1]]},"factor":.5,"iterations":6}),
    ("lattice", {"bounds":[[-1,-1,-.3],[1,1,.3]],"resolution":[3,3,3],"controls":[{"index":[1,1,1],"delta":[0,0,.2]}]}),
])
def test_native_edit_persists_evaluated_change_and_protection(asset,tmp_path,operation,settings):
    digest = hashlib.sha256(asset.read_bytes()).hexdigest()
    result = refinement_action("edit", {"blend_path":str(asset),"object_name":"Surface","operation":operation,"protect_group":"border",**settings},tmp_path/"edit")
    assert result["affected_evaluated_vertices"]>0
    assert result["protected_drift_local"]==0
    assert result["non_target_meshes_unchanged"] and result["topology_unchanged"]
    assert hashlib.sha256(asset.read_bytes()).hexdigest()==digest
    # Reopen the saved source/candidate independently: verify evaluated coords,
    # locked border, and that a lattice remains a genuine editable modifier.
    output=run_script(tmp_path, '''
import bpy,sys,json
def load(path):
    bpy.ops.wm.open_mainfile(filepath=path);o=bpy.data.objects['Surface']
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    p=[v.co.copy() for v in m.vertices];ev.to_mesh_clear()
    return p,o
a,_=load(sys.argv[-2]);b,o=load(sys.argv[-1])
delta=[(x-y).length for x,y in zip(a,b)]
assert max(delta)>1e-6
for v in o.data.vertices:
    if max(abs(v.co.x),abs(v.co.y))>.85:assert delta[v.index]<1e-7
print(json.dumps({'modifiers':[m.type for m in o.modifiers]}))
''',asset,result["candidate_path"])
    if operation=="lattice":assert 'LATTICE' in output
    if operation=='proportional_translate':
        output=run_script(tmp_path, '''
import bpy,sys
bpy.ops.wm.open_mainfile(filepath=sys.argv[-2]);a=[v.co.copy() for v in bpy.data.objects['Surface'].data.vertices]
bpy.ops.wm.open_mainfile(filepath=sys.argv[-1]);b=[v.co.copy() for v in bpy.data.objects['Surface'].data.vertices]
center=min(range(len(a)),key=lambda i:a[i].x*a[i].x+a[i].y*a[i].y)
delta=[(x-y).length for x,y in zip(a,b)]
assert abs(delta[center]-.08)<1e-5,delta[center]
assert any(1e-5<d<.075 for d in delta), 'falloff was not applied'
assert all(d<1e-6 for p,d in zip(a,delta) if (p-a[center]).length>.65), 'radius leaked'
''',asset,result['candidate_path'])


@pytest.mark.parametrize('decision', ['accept', 'reject'])
def test_feedback_requires_review_and_locked_evidence(asset,tmp_path,decision):
    camera=tmp_path/"camera.json"
    camera.write_text(json.dumps({"kind":"pinhole","width":96,"height":96,"focal_px":90,"principal_px":[48,48],"world_to_camera_R":[[1,0,0],[0,-1,0],[0,0,-1]],"world_to_camera_t":[0,0,1]}))
    ref=tmp_path/"reference.png";Image.new('RGB',(96,96),'white').save(ref)
    begin=refinement_action('feedback',{'operation':'begin','blend_path':str(asset),'reference_path':str(ref),'camera_path':str(camera),'preview':{'samples':1,'clay':True},'required_metrics':['moved_vertices']},tmp_path/'session')
    common={'session_path':begin['session_path']}
    trial_spec={**common,'operation':'trial','expected_revision':0,
        'intent':dict(reference_observation='central bump too low',target_change='raise center',protect='border',acceptance='check original and side depth'),
        'edit':{'object_name':'Surface','operation':'proportional_translate','selection':{'nearest':[0,0,.12]},'protect_group':'border','radius':.5,'delta':[0,0,.05]}}
    if decision=='accept':
        from mcp import ClientSession
        from mcp.client.stdio import StdioServerParameters,stdio_client
        async def call():
            params=StdioServerParameters(command=sys.executable,args=['-m','mechharness.mcp_server','--root',str(tmp_path)])
            async with stdio_client(params) as (read,write):
                async with ClientSession(read,write,read_timeout_seconds=timedelta(seconds=120)) as session:
                    await session.initialize()
                    result=await session.call_tool('refine',{'action':'feedback','spec':trial_spec})
                    assert len([b for b in result.content if b.type=='image'])==2
                    data=next(json.loads(b.text) for b in result.content if b.type=='text')
                    assert data['ok']
                    return data['result']
        trial=asyncio.run(call())
    else:
        trial=refinement_action('feedback',trial_spec,tmp_path/'trial')
    assert trial['current']==begin['current'] and len(trial['pending'])==1
    review={**common,'operation':'review','expected_revision':1,'trial_id':trial['trial_id'],'decision':decision}
    with pytest.raises(ValueError,match='observations'):
        refinement_action('feedback',review,tmp_path/'bad-review')
    if decision == 'accept':
        path = tmp_path / 'measurement.json'
        path.write_text(json.dumps({'candidate_sha256': trial['edit']['candidate_sha256'],
            'metrics': {'moved_vertices': {'status': 'pass', 'value': trial['edit']['affected_evaluated_vertices']}}}))
        review['measurement_path'] = str(path)
    result=refinement_action('feedback',{**review,'observations':dict(reference_comparison='fixture only, no likeness acceptance',depth_and_neighbors='shape moved',protection='border unchanged',next_step='retain baseline')},tmp_path/'review')
    assert result['pending']==[]
    if decision=='reject': assert result['current']==begin['current']
    else: assert result['current']['path']==trial['edit']['candidate_path']
    with pytest.raises(ValueError,match='stale'):
        refinement_action('feedback',{**review,'expected_revision':0},tmp_path/'stale')
    camera.write_text(camera.read_text()+' ')
    with pytest.raises(ValueError,match='locked artifact'):
        refinement_action('feedback',{**common,'operation':'status'},tmp_path/'tamper')
