import asyncio
import json
import sys
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

import pytest

SOURCE = """
from build123d import Box

def build():
    ports = {'p1': {'position': [0, 0, 0], 'axis': [1, 0, 0]}, 'p2': {'position': [0, 0, 0], 'axis': [1, 0, 0]}}
    return {
        'definitions': [{'id': 'd', 'shape': Box(5, 5, 5), 'ports': ports}],
        'instances': [{'id': n, 'definition_id': 'd'} for n in ('x', 'y', 'z')],
        'relations': [], 'drivers': {}, 'states': {},
        'mates': [
            {'id': 'm1', 'type': 'rigid', 'a': 'x.p1', 'b': 'y.p1'},
            {'id': 'm2', 'type': 'rigid', 'a': 'y.p2', 'b': 'z.p1'},
        ],
        'modes': [{'id': 'A', 'mates': ['m1']}, {'id': 'B', 'mates': ['m2']}],
        'transitions': [{'id': 'swap', 'from': 'A', 'to': 'B', 'steps': [{'release': ['m1'], 'engage': ['m2']}]}],
    }
"""


def _payload(result):
    for block in getattr(result, 'content', []) or []:
        if getattr(block, 'type', None) == 'text':
            return json.loads(block.text)
    return None


async def _run(root, source):
    from mcp import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client

    params = StdioServerParameters(command=sys.executable, args=['-m', 'mechharness.mcp_server', '--root', str(root)], cwd=str(root))
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=120)) as session:
            await session.initialize()
            call = lambda name, args: session.call_tool(name, args)
            out = {}
            await call('project', {'action': 'create', 'name': 'e2e', 'project_id': 'p1'})
            out['build'] = _payload(await call('build', {'project_id': 'p1', 'source_path': str(source)}))
            out['list'] = _payload(await call('mode', {'project_id': 'p1', 'action': 'list'}))
            out['graph'] = _payload(await call('mode', {'project_id': 'p1', 'action': 'graph', 'mode_id': 'A'}))
            out['transition'] = _payload(await call('mode', {'project_id': 'p1', 'action': 'transition', 'transition_id': 'swap'}))
            out['conservation'] = _payload(await call('mode', {'project_id': 'p1', 'action': 'conservation'}))
            out['bad'] = _payload(await call('mode', {'project_id': 'p1', 'action': 'explode'}))
            out['export'] = _payload(await call('trajectory', {'project_id': 'p1', 'action': 'export'}))
            return out


def test_mode_and_trajectory_end_to_end_over_stdio(tmp_path):
    pytest.importorskip('build123d')
    source = tmp_path / 'scene.py'
    source.write_text(SOURCE, encoding='utf-8')
    out = asyncio.run(_run(tmp_path, source))
    assert out['build']['ok'] is True
    assert set(out['list']['modes']) == {'A', 'B'}
    assert out['graph']['components'] == [['x', 'y'], ['z']]
    assert out['transition']['target_mode'] == 'B'
    assert out['transition']['result']['coverage']['collision'] == 'not_checked'
    assert out['conservation']['result']['status'] == 'pass'
    assert out['bad']['ok'] is False and 'explode' in out['bad']['error']['message']
    lines = Path(out['export']['path']).read_text(encoding='utf-8').splitlines()
    assert [json.loads(line)['kind'] for line in lines] == ['build', 'mode', 'mode']
