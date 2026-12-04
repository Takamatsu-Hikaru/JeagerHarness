"""Check the Blue foot against the reflected C5 train on its 392 motion frames."""
from functools import cached_property
from pathlib import Path
import argparse
import json
import sys
import numpy as np
import foot

sys.path.insert(0,str(foot.HERE.parent/'chest'))
import verify_motion as motion
LIVE=foot.ROOT.parent/'toq-oh/export/scene_green_C5'
MIRROR=np.diag([1.,-1.,1.,1.])

class Reflected(motion.Part):
    @cached_property
    def shape(self):return super().shape.mirror((0,1,0))
    @cached_property
    def bounds(self):
        old=super().bounds.copy();old[:,1]=-old[::-1,1].copy()
        return old

def check(directory, published=None):
    manifest=json.loads((directory/'closed_solids.json').read_text(encoding='utf8'))
    candidate=[motion.Part(r['name'],'f_nose',directory/'solids'/(r['name']+'.npz')) for r in manifest['parts']]
    old=[Reflected(r['name'],'f_nose',foot.R9/'solids'/(r['name']+'.npz')) for r in motion.read(foot.R9/'solids/parts.json')]
    if published:
        current=motion.registry(published)
        facets=[]
        for p in candidate:
            with np.load(p.path) as d:facets.append(d['v'][d['f']])
        signature=motion.triangle_digest(facets)
        shipped=motion.triangle_digest([motion.triangles(p.path) for p in current if p.group=='f_nose'])
        if shipped!=signature:
            raise ValueError("Packaged F triangles differ from this frozen local model")
        peers=[p for p in current if p.group!='f_nose']
        track=motion.tracks(motion.read(published/'animation.json'))
    else:
        peers=[Reflected(p.name,p.group,p.path) for p in motion.registry(LIVE) if p.group!='f_nose']
        track={g:MIRROR@m@MIRROR for g,m in motion.tracks(motion.read(LIVE/'animation.json')).items()}
    pose=np.linalg.inv(track['lower'])@track['f_nose']
    pole=np.array([foot.PIN_X,0.,foot.PIN_Z,1.]);angles=np.degrees(np.arctan2(pose[:,0,2],pose[:,0,0]))
    assert np.max(np.linalg.norm(pose@pole-pole,axis=1))<1.e-4
    result=motion.contact_scan('Blue F vs '+(str(published) if published else 'mirrored C5 assembly'),candidate,peers,track,gap=.23)
    def intersect(shell,peer,i):
        rel=(np.linalg.inv(track[peer.group][i])@track['f_nose'][i])[:3]
        aa=[]
        for p in shell:
            if motion.boxes_close(motion.poses_of_box(p.corners,rel[None]),peer.bounds,0)[0]:
                h=p.shape.transform(rel)^peer.shape
                if h.volume()>0:aa.append(h)
        return foot.union(aa)
    pairs={p.name:p for p in peers}; additions=[]
    flags={(r['peer'],r['frames'][0]) for r in result['contacts'] if r['kind']=='penetration'}
    for name,i in flags:
        v=intersect(candidate,pairs[name],i);b=intersect(old,pairs[name],i)
        d=v-b
        if d.volume()>1.e-5:additions.append(dict(peer=name,frame=i,volume_mm3=d.volume(),bounds=d.bounding_box()))
    result.update(new_intersections=additions,angle_degrees=[angles.min(),angles.max()],
                  internal_intersections=manifest['overlap'])
    if published:
        result.update(published_scene=str(published),published_sha256=motion.digest(published/'scene.json'),
                      f_triangles_sha256=signature,animation_sha256=motion.digest(published/'animation.json'))
    path=directory/('published_rotation_check.json' if published else 'rotation_check.json')
    path.write_text(json.dumps(result,indent=1),encoding='utf8')
    print('frames',result['frames'],'angle',result['angle_degrees'],'hits',len(flags),'new',additions[:6],flush=True)
    print(result['closest_by_peer'],flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('folder');parser.add_argument('--scene',type=Path);a=parser.parse_args()
    check(foot.ROOT/'notes/nose3/Blue/F'/a.folder,a.scene)
