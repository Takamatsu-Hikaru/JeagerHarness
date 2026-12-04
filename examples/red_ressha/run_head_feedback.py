"""Compact local entry to the same MCP feedback implementation."""
from pathlib import Path
import sys,json,uuid,os
# These limits belong to this short-lived worker, not the user's environment.
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='4'
os.environ['MKL_NUM_THREADS']='1'
from mechharness.refine import refinement_action

specpath=Path(sys.argv[1]);spec=json.loads(specpath.read_text(encoding='utf-8'))
out=Path('D:/cadjeagerbench-runtime/red-ressha/.mechanical/visual')/('feedback-'+uuid.uuid4().hex)
result=refinement_action('feedback',spec,out)
report=specpath.with_name(specpath.stem+'-result.json');report.write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps({'report':str(report),'revision':result['revision'],'trial_id':result.get('trial_id'),
    'current':result['current'],'pending':result.get('pending',[])},ensure_ascii=False))
