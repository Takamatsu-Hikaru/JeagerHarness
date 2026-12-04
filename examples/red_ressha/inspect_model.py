"""Compact task query over the existing mechanical Runtime and native object tree."""
import argparse,hashlib,json
from pathlib import Path
from mechharness.runtime import Runtime

p=argparse.ArgumentParser()
p.add_argument('root',type=Path)
p.add_argument('--component',default='RED_RESSHA')
p.add_argument('--depth',type=int,default=1)
p.add_argument('--limit',type=int,default=12)
p.add_argument('--delivery-dir',type=Path)
a=p.parse_args();out=a.delivery_dir or a.root/'delivery'
tree=json.loads((out/'assembly-tree.json').read_text())
names={'obj-'+hashlib.sha256(n['name'].encode()).hexdigest()[:16]:n['name'] for n in tree}
scope=next((i for i,name in names.items() if name==a.component),None)
if scope is None:raise SystemExit('Unknown component: '+a.component)
result=Runtime(a.root).context('red-ressha-visual',scope_id=scope,depth=a.depth,limit=a.limit)
raw=out/('query-'+scope+'.json');raw.write_text(json.dumps(result,indent=2),encoding='utf8')
summary={k:v for k,v in result.items() if k not in ('tree','definitions','checks','boundary_relations')}
summary['component']=a.component
summary['tree']=[{'id':n['id'],'name':names[n['id']],'parent':names.get(n.get('parent_id'))} for n in result['tree']]
summary['relations']=[{'id':r['id'],'type':r['type'],'parent':names[r['parent']],'child':names[r['child']],
    'axis':r.get('axis'),'trajectory':r.get('trajectory_path')} for r in result['boundary_relations']]
summary['checks']=[{'id':c['check_id'],'status':c['status'],'invalidated':c['invalidated']} for c in result['checks']]
summary['full_context_path']=str(raw)
print(json.dumps(summary,ensure_ascii=False,indent=2))
