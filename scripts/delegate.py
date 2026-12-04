"""Run scoped coding workers using the user's configured Claude Code / DeepSeek."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'archive/research-2026-11/implementation-20261104'

TASKS = {
    'store': '''Implement the Store contract in docs/IMPLEMENTATION.md. You own only src/mechharness/store.py and tests/test_store.py. Use SQLite and stdlib; no database server. All specified public methods must exist with the given signatures. Store(root) creates its own directory/database. IDs scoped by project, stable definitions/instances, parameter/port changes detected, relation references and tree cycles checked, legitimate relation cycles accepted for storage, transaction rollback on validation errors, expected_revision conflicts, snapshots/diff/restore, relation-aware invalidation and compact context. Include meaningful unit tests for tree+cross-branch relation, shared definition modification, failed transaction, restore retaining history, and persistence reopen. Do not change pyproject or any backend/CLI/MCP files. Test using D:/cadjeagerbench-runtime/venv/Scripts/python.exe (stdlib unittest acceptable while dependencies install). Do not inspect all survey outputs. Read only the implementation contract and assigned code. Do not git commit, alter global settings, call other agents/models, or install packages. Return concise implemented API/tests/issues.''',
    'backend': '''Implement the Backend and kinematic contract in docs/IMPLEMENTATION.md. You own only src/mechharness/backend.py, src/mechharness/kinematics.py, src/mechharness/render.py, tests/test_backend.py and examples/. Use real build123d/OCP geometry and STEP re-import. Implement build_scene/load_shapes/measure_scene, evaluate/sample_motion and render_scene exactly as contracted; expose evaluate/sample_motion from backend too for integration convenience. Native geometry volume/bounds/distance/intersection must come from actual shapes, not input parameters. Artifact paths must be absolute. Canonical serializable manifest keeps definitions/instances/relations/drivers/states, strips shape, and adds definition properties and step/stl paths. Render transformed real tessellation with matplotlib Agg to PNG. Include metadata for backend/version/source hashes. Implement joint FK, gear/screw/slider_crank propagation, limits and explicit unsupported/cycle/conflict errors; rotation/units consistent. Per-instance posed shapes must apply world transforms correctly. Reuse deterministic geometry artifacts where source hash and versions match; do not silently return stale files. Add generic simple plate example only, no full vise/linkage/complex task solutions. Test actual STEP roundtrip, geometry distance and motion coupling, render file is a real image, and failure cases. Use D:/cadjeagerbench-runtime/venv/Scripts/python.exe; packages are installing, so code first and check readiness before tests. Do not edit store, pyproject, CLI/MCP, runner or docs. Do not git commit, alter global settings, call other agents/models or install packages. Return concise API/tests/issues.''',
}

def run(name, timeout=1800, max_turns=None):
    folder = WORK / ('worker-' + name)
    folder.mkdir(parents=True, exist_ok=True)
    prompt_file = WORK / (name + '-task.txt')
    prompt = TASKS[name] if name in TASKS else prompt_file.read_text(encoding='utf-8')
    prompt_file.write_text(prompt, encoding='utf-8')
    empty = WORK / 'empty-mcp.json'
    empty.write_text('{"mcpServers":{}}', encoding='utf-8')
    args = [str(Path(os.environ['USERPROFILE'])/'.local/bin/claude.exe'), '-p', '--output-format', 'json',
            '--no-session-persistence', '--disable-slash-commands', '--strict-mcp-config', '--mcp-config', str(empty),
            '--tools', 'Read,Write,Edit,Glob,Grep,Bash', '--allowedTools', 'Read,Write,Edit,Glob,Grep,Bash',
            '--permission-mode', 'acceptEdits', '--add-dir', os.environ.get('CRAFT_RUNTIME', str(ROOT.parent / 'runtime')), '--setting-sources', 'user', '-']
    if max_turns is not None:
        args += ['--max-turns', str(max_turns)]
    started = time.time()
    metadata = {'worker': name, 'scope_prompt': str(prompt_file), 'status': 'running', 'started_at': started}
    meta_path = folder/'metadata.json'
    meta_path.write_text(json.dumps(metadata,indent=2),encoding='utf-8')
    with (folder/'output.json').open('w',encoding='utf-8') as out, (folder/'stderr.log').open('w',encoding='utf-8') as err:
        proc = subprocess.Popen(args,cwd=ROOT,stdin=subprocess.PIPE,stdout=out,stderr=err,text=True,encoding='utf-8',creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        metadata['pid']=proc.pid
        meta_path.write_text(json.dumps(metadata,indent=2),encoding='utf-8')
        try:
            proc.communicate(prompt,timeout=timeout)
            metadata['returncode']=proc.returncode
            if proc.returncode==0:
                result=json.loads((folder/'output.json').read_text(encoding='utf-8'))
                (folder/'result.md').write_text(result.get('result',''),encoding='utf-8')
                metadata.update({k:result.get(k) for k in ['is_error','subtype','num_turns','usage','modelUsage','permission_denials']})
                metadata['status']='failed' if result.get('is_error') else 'completed'
            else:
                metadata['status']='failed'
        except subprocess.TimeoutExpired:
            subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            metadata['status']='timeout'
        finally:
            metadata['elapsed_seconds']=round(time.time()-started,2)
            meta_path.write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'worker':name,'status':metadata['status'],'elapsed_seconds':metadata['elapsed_seconds']}),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('worker')
    parser.add_argument('--timeout', type=int, default=1800)
    parser.add_argument('--max-turns', type=int)
    options=parser.parse_args()
    run(options.worker, timeout=options.timeout, max_turns=options.max_turns)
