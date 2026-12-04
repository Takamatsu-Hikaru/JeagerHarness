"""Check this research package's local links and retained source hashes; no CAD run."""
from __future__ import annotations
import ast
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent.parent
DOCS = [PROJECT / 'README.md', PROJECT / 'VISION.md'] + [ROOT / name for name in ['REPORT.md', 'DEMO_PLAN.md', 'TOOL_WORKFLOW.md', 'WORKLOG.md']]
errors = []
local_links = 0
for path in DOCS:
    content = path.read_text(encoding='utf-8')
    if '\ufffd' in content:
        errors.append('replacement character: ' + str(path))
    for match in re.finditer(r'\[[^\]]*\]\(([^)]+)\)', content):
        destination = match.group(1).strip('<>')
        if re.match(r'^(https?|artifact|plugin|app)://', destination):
            continue
        destination = destination.split('#')[0]
        if not destination:
            continue
        target = Path(destination)
        if not target.is_absolute():
            target = path.parent / target
        local_links += 1
        if not target.exists():
            errors.append('broken local link: ' + str(path) + ' -> ' + destination)

manifest = json.loads((ROOT / 'mature-source-manifest.json').read_text(encoding='utf-8'))
source_files = 0
for repo in manifest:
    folder = ROOT / 'sources' / repo['repo'].replace('/', '__')
    for row in repo['files']:
        data = (folder / row['path']).read_bytes()
        source_files += 1
        if len(data) != row['bytes'] or hashlib.sha256(data).hexdigest() != row['sha256']:
            errors.append('source hash mismatch: ' + repo['repo'] + '/' + row['path'])

for name in ['reviewers.py', 'fetch_mature_sources.py', 'verify_artifacts.py']:
    ast.parse((ROOT / name).read_text(encoding='utf-8'), filename=name)

result = {'date': '2026-11-03', 'scope': 'research artifact integrity, not CAD/runtime/demo validation',
          'documents': len(DOCS), 'local_links_checked': local_links, 'upstream_repositories': len(manifest),
          'source_files_hash_verified': source_files, 'python_helpers_syntax_checked': 3, 'errors': errors}
(ROOT / 'verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(result, ensure_ascii=False))
raise SystemExit(bool(errors))
