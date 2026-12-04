"""Read selected public upstream files; records immutable revisions and hashes."""
from __future__ import annotations
import concurrent.futures
import hashlib
import json
from pathlib import Path
import subprocess
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent / 'sources'
REPOS = {
    'FreeCAD/FreeCAD': ['src/Mod/Assembly/JointObject.py', 'src/Mod/Assembly/SimulationObject.py', 'src/Mod/Assembly/CommandCreateSimulation.py', 'src/Mod/Assembly/App/AssemblyObject.cpp'],
    'neka-nat/freecad-mcp': ['README.md', 'pyproject.toml', 'src/freecad_mcp/server.py'],
    'JakobThiessen/FreeCad_MCP_Server': ['README.md', 'pyproject.toml', 'freecad_addon/freecad_ai_bridge/assembly_ops.py', 'src/freecad_mcp/server.py', 'docs/CONTRACTS.md'],
    'seansackowitz/mcp-freecad': ['README.md', 'pyproject.toml'],
    'gumyr/bd_warehouse': ['README.md', 'LICENSE', 'src/bd_warehouse/gear.py'],
    'looooo/freecad.gears': ['README.md', 'LICENSE', 'freecad/gears/connector.py'],
}

def get(url):
    for attempt in range(2):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'JaegerBench-read-only-source-survey'})
            with urllib.request.urlopen(req, timeout=25) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504) or attempt:
                raise
            time.sleep(1)

def fetch_repo(item):
    repo, paths = item
    folder = ROOT / repo.replace('/', '__')
    folder.mkdir(parents=True, exist_ok=True)
    previous = json.loads((folder / '_source.json').read_text()) if (folder / '_source.json').exists() else None
    if previous:
        sha = previous['sha']
    else:
        result = subprocess.run(['git', 'ls-remote', 'https://github.com/' + repo + '.git', 'HEAD'], capture_output=True, text=True, timeout=35, check=True)
        sha = result.stdout.split()[0]
    record = {'repo': repo, 'sha': sha, 'files': [], 'missing': []}
    for path in paths:
        try:
            target = folder / path
            data = target.read_bytes() if target.exists() else get('https://raw.githubusercontent.com/' + repo + '/' + sha + '/' + path)
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise
            record['missing'].append(path)
            continue
        target = folder / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        record['files'].append({'path': path, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
    (folder / '_source.json').write_text(json.dumps(record, indent=2), encoding='utf-8')
    return record

if __name__ == '__main__':
    records = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(fetch_repo, item): item[0] for item in REPOS.items()}
        for future in concurrent.futures.as_completed(futures):
            repo = futures[future]
            try:
                record = future.result()
                records.append(record)
                print(json.dumps({'repo': repo, 'sha': record['sha'], 'files': len(record['files']), 'missing': record['missing']}), flush=True)
            except Exception as error:
                print(json.dumps({'repo': repo, 'error': type(error).__name__, 'code': getattr(error, 'code', None)}), flush=True)
    (ROOT.parent / 'mature-source-manifest.json').write_text(json.dumps(records, indent=2), encoding='utf-8')
