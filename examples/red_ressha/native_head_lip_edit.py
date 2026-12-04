"""Native proportional edits of the semantic half-face control cage.

Run Blender with an input .blend and this script, followed by:
-- --out <directory> --operation proportional --params <JSON file>.
params contains profile=lip/nose and one edit or an operations list. Each edit
selects semantic groups plus optional indices/nearest, radius and local delta.
No reconstruction, dense bake, or automatic candidate acceptance is performed.
"""
from pathlib import Path
import argparse
import hashlib
import json
import math
import sys
import bpy
import bmesh
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).parent))
from check_rebuilt_head import geometry,boundary_loop

FACE='FACE_continuous_cast_sculpt'
LIPS=['lower_lip_return','lower_lip_turn','lower_lip_face','mouth_lower_edge',
      'mouth_seam','mouth_upper_edge','upper_lip_face','upper_lip_return']
NOSE=['nasal_foot','nose_tip_return','nose_tip','nose_front','nose_slope','bridge_upper']
EYES=['eye_plane','upper_socket','brow_boundary']


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def groups(obj,names):
    ids=[]
    for name in names:
        group=obj.vertex_groups.get(name)
        if group is None:raise ValueError(f'missing semantic group: {name}')
        ids.append(group.index)
    return {v.index for v in obj.data.vertices if any(g.group in ids and g.weight>0 for g in v.groups)}


def others_snapshot():
    result={}
    for obj in bpy.data.objects:
        if obj.name==FACE:continue
        data={'world':[tuple(r) for r in obj.matrix_world],
              'parent':obj.parent.name if obj.parent else None,'type':obj.type}
        if obj.type=='MESH':
            ev=geometry(obj.name)
            data['evaluated']=[tuple(p) for p in ev['vertices']];data['faces']=ev['polygons']
            data['raw']=[tuple(v.co) for v in obj.data.vertices]
        result[obj.name]=hashlib.sha256(repr(data).encode()).hexdigest()
    return result


def vec(value,label):
    if len(value)!=3 or any(not math.isfinite(float(x)) for x in value):
        raise ValueError(f'{label} needs three finite components')
    return Vector(value)


def snapshot(obj):
    return {'base':[v.co.copy() for v in obj.data.vertices],
            'topology':[tuple(p.vertices) for p in obj.data.polygons],
            'evaluated':geometry(FACE)['vertices'],
            'boundary':boundary_loop(geometry(FACE,True))}


def compare(before,after,protected,allowed,profile):
    if before['topology']!=after['topology'] or len(before['evaluated'])!=len(after['evaluated']):
        raise RuntimeError('native control edit changed evaluated topology')
    d=[(a-b).length for a,b in zip(before['base'],after['base'])]
    ed=[(a-b).length for a,b in zip(before['evaluated'],after['evaluated'])]
    preserve=lambda p:p.z>=8.6 if profile=='lip' else (p.z<=8.1 or p.z>=13.3)
    protected_eval=[i for i,p in enumerate(before['evaluated']) if preserve(p)]
    boundary=max(((a-b).length for a,b in zip(before['boundary'],after['boundary'])),default=0) if len(before['boundary'])==len(after['boundary']) else math.inf
    result={'protected_base_drift_mm':max((d[i] for i in protected),default=0),
            'outside_region_base_drift_mm':max((d[i] for i in set(range(len(d)))-allowed),default=0),
            'front_boundary_drift_mm':boundary,
            'protected_evaluated_drift_mm':max((ed[i] for i in protected_eval),default=0),
            'protected_evaluated_region':'z>=8.6 (nose and eyes)' if profile=='lip' else 'z<=8.1 or z>=13.3 (lips/chin and eye sockets)',
            'maximum_evaluated_displacement_mm':max(ed),'affected_evaluated_vertices':sum(x>1e-7 for x in ed)}
    result['protection_pass']=max(result[k] for k in ('protected_base_drift_mm','outside_region_base_drift_mm','front_boundary_drift_mm','protected_evaluated_drift_mm'))<1e-5
    return d,result


def edit_step(obj,spec,profile,extra_protect):
    radius=float(spec['radius']);delta=vec(spec['delta'],'delta')
    if not math.isfinite(radius) or radius<=0 or delta.length<1e-9:raise ValueError('radius/delta invalid')
    available=LIPS+['philtrum_base'] if profile=='lip' else NOSE
    region_names=spec.get('region_groups',LIPS if profile=='lip' else NOSE)
    if any(name not in available for name in region_names):raise ValueError('region_groups outside selected lip/nose profile')
    allowed=groups(obj,region_names)
    protected_names=['silhouette_and_mounts','chin_boundary']+EYES+(NOSE if profile=='lip' else LIPS+['philtrum_base'])+extra_protect+spec.get('protect_groups',[])
    protected=groups(obj,protected_names)
    if abs(delta.x)>1e-12:protected|={v.index for v in obj.data.vertices if abs(v.co.x)<1e-7}
    allowed-=protected
    selected=groups(obj,spec.get('select_groups',['lower_lip_face'] if profile=='lip' else ['nose_tip'])) & allowed
    if 'indices' in spec:
        if any(type(i) is not int or not 0<=i<len(obj.data.vertices) for i in spec['indices']):raise ValueError('invalid indices')
        selected&=set(spec['indices'])
    if 'columns' in spec:
        # Column numbers are positions sorted by X inside each semantic row.
        columns=spec['columns'];column_ids=set()
        if any(type(i) is not int or i<0 for i in columns):raise ValueError('invalid columns')
        for name in spec.get('select_groups',['lower_lip_face'] if profile=='lip' else ['nose_tip']):
            row=sorted(groups(obj,[name]),key=lambda i:obj.data.vertices[i].co.x)
            if any(i>=len(row) for i in columns):raise ValueError('column outside semantic row')
            column_ids|={row[i] for i in columns}
        selected&=column_ids
    if spec.get('nearest'):
        p=vec(spec['nearest'],'nearest')
        selected={min(selected,key=lambda i:(obj.data.vertices[i].co-p).length_squared)} if selected else set()
    if spec.get('region_bounds'):
        lo,hi=[vec(v,'region_bounds') for v in spec['region_bounds']]
        allowed={i for i in allowed if all(lo[k]<=obj.data.vertices[i].co[k]<=hi[k] for k in range(3))}
        selected&=allowed
    if not selected:raise ValueError('empty selection after semantic/protection filtering')
    before=snapshot(obj);hidden=[v.hide for v in obj.data.vertices];selection=[v.select for v in obj.data.vertices]
    for other in bpy.context.selected_objects:other.select_set(False)
    obj.hide_set(False);obj.select_set(True);bpy.context.view_layer.objects.active=obj
    scale=[obj.matrix_world.to_3x3().col[k].length for k in range(3)]
    if min(scale)<=0 or max(scale)-min(scale)>max(scale)*1e-5:raise ValueError('uniform positive world scale required')
    bpy.context.scene.tool_settings.mesh_select_mode=(True,False,False)
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        bm=bmesh.from_edit_mesh(obj.data);bm.verts.ensure_lookup_table()
        for domain in (bm.faces,bm.edges,bm.verts):
            for element in domain:element.select_set(False)
        for v in bm.verts:v.hide_set(v.index not in allowed)
        for i in selected:bm.verts[i].select_set(True)
        bmesh.update_edit_mesh(obj.data)
        result=bpy.ops.transform.translate(value=obj.matrix_world.to_3x3()@delta,orient_type='GLOBAL',
            use_proportional_edit=True,proportional_edit_falloff=spec.get('falloff','SMOOTH'),
            proportional_size=radius*scale[0],use_proportional_connected=True,use_proportional_projected=False)
        if result!={'FINISHED'}:raise RuntimeError(f'operator did not finish: {result}')
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')
        for i,v in enumerate(obj.data.vertices):v.hide=hidden[i];v.select=selection[i]
    obj.data.update();bpy.context.view_layer.update();after=snapshot(obj)
    d,checks=compare(before,after,protected,allowed,profile)
    record={'params':spec,'native_call':'bpy.ops.transform.translate(use_proportional_edit=True, use_proportional_connected=True)',
            'native_result':sorted(result),'selected_control_indices':sorted(selected),
            'selected_controls_moved':sum(d[i]>1e-7 for i in selected),
            'falloff_neighbors_moved':sum(d[i]>1e-7 for i in allowed-selected),
            'control_changes':[{'index':i,'before':list(before['base'][i]),'after':list(after['base'][i]),
                                'displacement_mm':d[i],'selected':i in selected} for i in range(len(d)) if d[i]>1e-7],
            **checks}
    return record,protected,allowed


def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True)
    p.add_argument('--operation',choices=['proportional','proportional_translate'],required=True)
    p.add_argument('--params',type=Path,required=True)
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    params=json.loads(a.params.read_text(encoding='utf-8-sig'));profile=params.get('profile','lip')
    if profile not in ('lip','nose'):raise ValueError('profile must be lip or nose')
    source=Path(bpy.data.filepath);source_sha=sha(source);a.out.mkdir(parents=True,exist_ok=True)
    candidate=a.out/'candidate.blend'
    if candidate.exists() or candidate.resolve()==source.resolve():raise FileExistsError('candidate must be a new independent file')
    obj=bpy.data.objects[FACE]
    if obj.data.shape_keys or not 20<=len(obj.data.vertices)<=1000:raise ValueError('requires sparse semantic cage without shape keys')
    if not any(m.type=='MIRROR' and m.show_viewport for m in obj.modifiers):raise ValueError('retained Mirror required')
    before=snapshot(obj);other_before=others_snapshot()
    mods=[(m.name,m.type) for m in obj.modifiers];world=obj.matrix_world.copy()
    operations=params.get('operations',[params])
    if not operations:raise ValueError('operations is empty')
    steps=[];allowed_total=set();protected_total=set(range(len(obj.data.vertices)))
    report={'source':str(source),'source_sha256':source_sha,'profile':profile,'operation':a.operation,
            'native_control_vertices':len(obj.data.vertices),'steps':steps,'status':'pending',
            'acceptance':'pending original/before/after, measured checks and independent visual review'}
    def save_report():(a.out/'native-edit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    for spec in operations:
        step,protected,allowed=edit_step(obj,spec,profile,params.get('protect_groups',[]))
        steps.append(step);allowed_total|=allowed;protected_total&=protected
        if not step['protection_pass']:
            report['status']='failed';save_report();raise RuntimeError('step failed evaluated protection; see native-edit.json')
    _,checks=compare(before,snapshot(obj),protected_total,allowed_total,profile)
    checks['other_objects_unchanged']=other_before==others_snapshot()
    checks['modifiers_preserved']=mods==[(m.name,m.type) for m in obj.modifiers] and world==obj.matrix_world
    checks['retained_modifiers']=mods
    checks['protection_pass']&=checks['other_objects_unchanged'] and checks['modifiers_preserved']
    report['total']=checks;report['status']='ok' if checks['protection_pass'] and checks['maximum_evaluated_displacement_mm']>1e-7 else 'failed'
    save_report()
    if report['status']!='ok':raise RuntimeError('batch failed protection or made no evaluated change')
    bpy.ops.wm.save_as_mainfile(filepath=str(candidate))
    if sha(source)!=source_sha:raise RuntimeError('input file changed')
    report['candidate_path']=str(candidate);report['candidate_sha256']=sha(candidate);save_report()
    print(json.dumps({k:v for k,v in report.items() if k!='steps'},indent=2))


if __name__=='__main__':main()
