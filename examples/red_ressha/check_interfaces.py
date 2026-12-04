from pathlib import Path
import sys,json,math
from mechharness.runtime import Runtime
from interfaces import HINGES
root=Path(sys.argv[1]);rt=Runtime(root)
pid='red-ressha-interfaces'
if not any(p['id']==pid for p in rt.store.projects()):rt.store.create_project('Red Ressha pin interfaces',pid)
build=rt.build(pid,Path(__file__).with_name('cad_interfaces.py'))
names=[*HINGES,'head']
samples=[{'t':i/18,'drivers':{name+'.rotation':-math.pi+i*2*math.pi/18 for name in names}} for i in range(19)]
checks=[{'a':name+'.support','b':name+'.knuckle','min_distance':.049,'max_intersection_volume':1e-7} for name in names]
result=rt.review_motion(pid,samples,checks)
(root/'cad-interface-check.json').write_text(json.dumps({'build':build,'motion':result},indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))
