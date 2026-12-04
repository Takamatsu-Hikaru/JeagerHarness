"""Compare delivered native trees, protecting every object outside the head."""
from pathlib import Path
import argparse,json,hashlib
p=argparse.ArgumentParser();p.add_argument('before',type=Path);p.add_argument('after',type=Path);a=p.parse_args()
old=json.loads((a.before/'assembly-tree.json').read_text());new=json.loads((a.after/'assembly-tree.json').read_text())
def head_names(tree):
    names={'HEAD_sculpture'}
    while True:
        expanded=names|{n['name'] for n in tree if n.get('parent') in names}
        if expanded==names:return names
        names=expanded
protected={n['name']:n for n in old if n['name'] not in head_names(old)}
current={n['name']:n for n in new};changes=[]
for name,b in protected.items():
    c=current.get(name)
    if c is None:changes.append({'object':name,'reason':'missing'});continue
    for key in ('parent','evaluated_geometry_sha256','materials'):
        if b.get(key)!=c.get(key):changes.append({'object':name,'field':key})
    error=max(abs(x-y) for rowa,rowb in zip(b['matrix_local'],c['matrix_local']) for x,y in zip(rowa,rowb))
    if error>1e-5:changes.append({'object':name,'field':'matrix_local','maximum_error':error})
result={'pass':not changes,'protected_object_count':len(protected),'changes_outside_head':changes,
        'head_objects_before':len(head_names(old)),'head_objects_after':len(head_names(new)),
        'before_tree_sha256':hashlib.sha256((a.before/'assembly-tree.json').read_bytes()).hexdigest(),
        'after_tree_sha256':hashlib.sha256((a.after/'assembly-tree.json').read_bytes()).hexdigest()}
(a.after/'revision-scope.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
