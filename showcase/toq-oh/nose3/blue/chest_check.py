"""Examine the physical blue chest against the reflected C5 tongue, D and key."""
from pathlib import Path
import json
import sys

import numpy as np

import chest

ROOT=chest.PROJECT
sys.path.insert(0,str(ROOT/'nose3/chest'))
import verify_motion as motion

OUT=ROOT/'notes/nose3/Blue/S'
C5=ROOT.parent/'toq-oh/export/scene_green_C5'


def part(name,group,solid):
    p=motion.Part(name,group,Path())
    p.__dict__['shape']=solid
    p.__dict__['bounds']=np.asarray(solid.bounding_box()).reshape(2,3)
    return p


def run():
    OUT.mkdir(parents=True,exist_ok=True)
    scratch=OUT/'inspect'
    scratch.mkdir(exist_ok=True)
    moving=[];signature=[]
    for name,solid,mat in chest.build():
        m=solid.to_mesh()
        ids=np.array(m.face_id,dtype=int)-50000
        ids=np.where((ids>=0)&(ids<len(chest.io.MATERIALS)),ids,chest.io.MATERIALS.index(mat))
        np.savez_compressed(scratch/(name+'.npz'),v=m.vert_properties[:,:3],f=m.tri_verts,mat=ids)
        moving.append(part(name,'s_nose',solid))
        signature.append(dict(name=name,status=str(solid.status()),volume_mm3=solid.volume(),bounds=solid.bounding_box()))
    wells=[]
    for u,z,_ in (chest.REAR_HOLE,chest.FRONT_HOLE):
        x=chest.X+chest.L*u
        for sign in (-1,1):
            hits=[(h.distance,n.name,h.position[1]) for n in moving for h in n.shape.ray_cast((x,sign*23,z),(x,0,z))]
            wells.append([u,sign,[(n,y) for _,n,y in sorted(hits)[:3]]])
    track=motion.tracks(motion.read(C5/'animation.json'))
    mirror=np.diag([1.,-1.,1.,1.])
    track={name:mirror@v@mirror for name,v in track.items()}
    peers=[]
    for item in motion.registry(C5):
        if item.group=='s_core' or item.name in ('d__body','d__grey','d__white','d__black','d_cap_key__body'):
            peers.append(part(item.name,item.group,item.shape.mirror((0,1,0))))
    scan=motion.contact_scan('S against D shell, stop and keyed core',moving,peers,track,.15)
    penetrations=[q for q in scan['contacts'] if q['kind']=='penetration']
    self_hits=motion.self_intersections(moving)
    key=[p for p in peers if p.name=='d_cap_key__body'][0]
    stop={}
    for phi in (0,-7,7):
        axis=np.array([369.46,0,23.664])
        overlap=[p.shape.translate(-axis).rotate((phi,0,0)).translate(axis)^key.shape for p in moving]
        stop[str(phi)]=chest.io.unite(overlap).volume()
    amber=next(s.shape for s in moving if s.name=='s_blue_lamp_starboard')
    lamp_floor=amber.min_gap(chest.front_drill(),3)
    solids={s.name.removeprefix('s_blue_'):s.shape for s in moving}
    joints={f'{a} / {b}':solids[a].min_gap(solids[b],2) for a,b in [
        ('outer_window','cab'),('inner_window','outer_window'),('underframe','cab'),
        ('lamp_port','cab'),('lamp_starboard','cab'),('nose_cap','cab'),('rear_screw','cab')]}
    report=dict(parts=signature,internals=self_hits,well_rays=wells,front_drill_to_amber_mm=lamp_floor,active_train_frames=scan['frames'],
                comparisons=scan['counts'],peers=[p.name for p in peers],penetrations=penetrations,mount_gaps_mm=joints,
                locked_roll_stop_mm3=stop,window_span_fraction=[chest.WINDOW_START,chest.WINDOW_END],inner_window_tip=.547,
                lamp_rear_tip=.657,cap_joint_midline=chest.toe_joint(0))
    (OUT/'checks.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print('checks',scan['counts'],'penetrations',len(penetrations),'self',self_hits,'anti-roll',stop)
    if penetrations:
        print([(p['part'],p['peer'],p['frames'][0],p['volume_mm3']) for p in penetrations[:12]])


if __name__=='__main__':
    run()
