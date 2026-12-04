import concurrent.futures
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent / 'sources'

def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'CADHarness-source-reading'})
    with urllib.request.urlopen(req, timeout=30) as response:
        return response.read()

def inventory(repo):
    root = ROOT / repo.split('/')[-1]
    root.mkdir(parents=True, exist_ok=True)
    data = json.loads(get('https://api.github.com/repos/' + repo + '/git/trees/HEAD?recursive=1'))
    (root / '_tree.json').write_text(json.dumps(data), encoding='utf-8')
    (root / '_source.json').write_text(json.dumps({'repo': repo, 'sha': data['sha']}), encoding='utf-8')
    readme = get('https://raw.githubusercontent.com/' + repo + '/' + data['sha'] + '/README.md')
    (root / 'README.md').write_bytes(readme)
    paths = [x['path'] for x in data['tree'] if x['type'] == 'blob' and not any(s in x['path'] for s in ('node_modules/', 'package-lock', 'assets/', '.svg', '.png', '.lock', 'fixtures/'))]
    return {'repo': repo, 'sha': data['sha'], 'paths': paths}

def files(repo, paths):
    root = ROOT / repo.split('/')[-1]
    sha = json.loads((root / '_source.json').read_text())['sha']
    def fetch(path):
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        content = get('https://raw.githubusercontent.com/' + repo + '/' + sha + '/' + path)
        target.write_bytes(content)
        return {'path': path, 'bytes': len(content)}
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        return list(pool.map(fetch, paths))

if __name__ == '__main__':
    import sys
    if sys.argv[1] == 'inventory':
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            for result in pool.map(inventory, sys.argv[2:]):
                print(json.dumps(result), flush=True)
    else:
        print(json.dumps(files(sys.argv[2], sys.argv[3:])))
