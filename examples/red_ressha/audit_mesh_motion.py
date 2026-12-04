"""Sample actual evaluated Blender surfaces, retaining named collision witnesses.

BVH intersection is a surface crossing test, not a solid-volume proof or CCD.
Closed head containment in its cavity is also checked by vertex extrema.
"""
from pathlib import Path
import bpy,sys,json,hashlib
from mathutils import Vector
from mathutils.bvhtree import BVHTree

def descendants(o):
    yield o
    for child in o.children:yield from descendants(child)

def combined(objects,frame):
    deps=bpy.context.evaluated_depsgraph_get();v=[];f=[];owners=[]
    inv=bpy.data.objects['RED_RESSHA'].matrix_world.inverted()
    for obj in objects:
        if obj.type not in ('MESH','CURVE'):continue
        ev=obj.evaluated_get(deps);m=ev.to_mesh();mat=inv @ obj.matrix_world
        offset=len(v);v.extend(mat @ q.co for q in m.vertices)
        m.calc_loop_triangles()
        f.extend(tuple(offset+i for i in p.vertices) for p in m.loop_triangles)
        owners.extend([obj.name]*len(m.loop_triangles))
        ev.to_mesh_clear()
    if not v:return None
    return BVHTree.FromPolygons(v,f,all_triangles=True,epsilon=0.000001),v,[(min(p[i] for p in v),max(p[i] for p in v)) for i in range(3)],owners

def main():
    out=Path(sys.argv[sys.argv.index('--')+1]);out.parent.mkdir(parents=True,exist_ok=True)
    moving_front=set(descendants(bpy.data.objects['JOINT_front_fold']))
    groups={
      'head':list(descendants(bpy.data.objects['JOINT_head_flip'])),
      'rear_shell':[o for o in bpy.data.objects if o.name.startswith(('E hollow shell wall','E hollow end web','E cavity floor'))],
      'mid_shell':[o for o in bpy.data.objects if o not in moving_front and o.name.startswith(('MID red side wall','MID underbody closing','MID continuous roof','MID stepped roof','MID rear crown','MID end cap','MID front bearing web'))],
      'front_section':[o for o in moving_front if o.get('rigid_component')=='front middle subsection'],
      'tender_shell':[o for o in bpy.data.objects if o.name.startswith(('B structural side wall','B structural end wall','B underbody closing','B continuous roof'))],
      'loco_core':[o for o in bpy.data.objects if o.name.startswith(('A continuous red boiler','A rear grey machinery body'))],
      'loco_surfaces':list(descendants(bpy.data.objects['LOCOMOTIVE_car'])),
      'shared_tongue':[o for o in bpy.data.objects if o.name.startswith('B shared front bearing tongue')],
      'carrier':[bpy.data.objects['E moving roof carrier']],
      'door_L':list(descendants(bpy.data.objects['HEAD_door_L'])),
      'door_R':list(descendants(bpy.data.objects['HEAD_door_R'])),
    }
    pairs=[('head','rear_shell'),('head','mid_shell'),('head','carrier'),('carrier','mid_shell'),
           ('tender_shell','mid_shell'),('front_section','mid_shell'),('loco_surfaces','mid_shell'),('loco_surfaces','tender_shell'),('loco_surfaces','shared_tongue'),('rear_shell','mid_shell'),('door_L','door_R')]
    frames=list(range(1,201))
    results=[]
    for frame in frames:
        bpy.context.scene.frame_set(frame);bpy.context.view_layer.update()
        data={k:combined(o,frame) for k,o in groups.items()};crossings=[]
        for a,b in pairs:
            da,db=data[a],data[b]
            if any(da[2][i][1]<db[2][i][0] or db[2][i][1]<da[2][i][0] for i in range(3)):continue
            overlap=da[0].overlap(db[0])
            if overlap:crossings.append({'a':a,'b':b,'triangle_pairs':len(overlap),'objects':sorted(set((da[3][i],db[3][j]) for i,j in overlap))})
        results.append({'frame':frame,'crossings':crossings})
        if crossings:print(frame,crossings,flush=True)
    bpy.context.scene.frame_set(1);bpy.context.view_layer.update()
    # Transform all actual head surfaces into the rear car's local frame.
    bvh,verts,bounds,owners=combined(groups['head'],1)
    to_rear=bpy.data.objects['REAR_car'].matrix_world.inverted() @ bpy.data.objects['RED_RESSHA'].matrix_world
    verts=[to_rear @ v for v in verts]
    extents=[(min(v[i] for v in verts),max(v[i] for v in verts)) for i in range(3)]
    report={'method':'evaluated mesh BVH surface intersection, discrete frames; no continuous or elastic-latch claim',
       'blend_path':bpy.data.filepath,'blend_sha256':hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),
       'frames':results,'head_stored_bounds_in_rear_mm':extents,'pairs':pairs,
       'failed_frames':sum(bool(x['crossings']) for x in results),'frame_count':len(frames)}
    out.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('frames','pairs')}),flush=True)

if __name__=='__main__':main()
