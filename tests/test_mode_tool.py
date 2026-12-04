import asyncio
import json
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

import pytest

from mechharness.runtime import Runtime

SOURCE = """
from build123d import Box

def build():
    return {
        'definitions': [
            {'id': 'body', 'shape': Box(20, 10, 10), 'ports': {'hitch': {'position': [10, 0, 0], 'axis': [1, 0, 0]}}},
            {'id': 'trailer', 'shape': Box(20, 10, 10), 'ports': {'hitch': {'position': [-10, 0, 0], 'axis': [1, 0, 0]}}},
        ],
        'instances': [
            {'id': 'body', 'definition_id': 'body', 'pose': {'position': [0, 0, 0]}},
            {'id': 'trailer', 'definition_id': 'trailer', 'pose': {'position': [20, 0, 0]}},
        ],
        'relations': [],
        'drivers': {},
        'states': {},
        'mates': [{'id': 'hitch', 'type': 'rigid', 'a': 'body.hitch', 'b': 'trailer.hitch'}],
        'modes': [{'id': 'apart', 'mates': []}, {'id': 'joined', 'mates': ['hitch']}],
        'transitions': [
            {'id': 'dock', 'from': 'apart', 'to': 'joined', 'steps': [{'engage': ['hitch']}]},
            {'id': 'undock', 'from': 'joined', 'to': 'apart', 'steps': [{'release': ['hitch']}]},
        ],
    }
"""


def _runtime(tmp_path):
    rt = Runtime(tmp_path / 'ws')
    rt.project('create', name='p', project_id='p1')
    src = tmp_path / 'scene.py'
    src.write_text(SOURCE, encoding='utf-8')
    rt.build('p1', src)
    return rt


def test_mode_list_graph_check_transition(tmp_path):
    pytest.importorskip('build123d')
    rt = _runtime(tmp_path)
    listed = rt.mode('p1', 'list')
    assert set(listed['modes']) == {'apart', 'joined'}
    assert set(listed['transitions']) == {'dock', 'undock'}
    assert len(rt.mode('p1', 'graph', mode_id='apart')['components']) == 2
    assert rt.mode('p1', 'graph', mode_id='joined')['components'] == [['body', 'trailer']]

    checked = rt.mode('p1', 'check', mode_id='joined')
    assert checked['result']['status'] == 'pass'
    assert checked['result']['coverage']['collision'] == 'not_checked'
    stored = {c['check_id']: c for c in rt.store.checks('p1')}
    assert stored['mode:joined']['status'] == 'pass'

    docked = rt.mode('p1', 'transition', transition_id='dock')
    assert docked['target_mode'] == 'joined'
    assert docked['steps'][0]['active'] == ['hitch']
    undocked = rt.mode('p1', 'transition', transition_id='undock')
    assert undocked['steps'][0]['active'] == []


def test_mode_errors(tmp_path):
    pytest.importorskip('build123d')
    rt = _runtime(tmp_path)
    with pytest.raises(ValueError):
        rt.mode('p1', 'graph')
    with pytest.raises(ValueError):
        rt.mode('p1', 'transition', transition_id='ghost')
    with pytest.raises(ValueError):
        rt.mode('p1', 'explode')


def test_trajectory_query_and_export(tmp_path):
    pytest.importorskip('build123d')
    rt = _runtime(tmp_path)
    rt.mode('p1', 'check', mode_id='joined')
    queried = rt.trajectory('p1', 'query')
    assert [e['kind'] for e in queried['events']] == ['build', 'mode']
    assert rt.trajectory('p1', 'query', kind='mode')['count'] == 1
    exported = rt.trajectory('p1', 'export')
    lines = Path(exported['path']).read_text(encoding='utf-8').splitlines()
    assert len(lines) == exported['count'] == 2
    assert json.loads(lines[1])['tool'] == 'mode'
    with pytest.raises(ValueError):
        rt.trajectory('p1', 'delete')


async def _tool_names(root):
    from mcp import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client

    params = StdioServerParameters(command=sys.executable, args=['-m', 'mechharness.mcp_server', '--root', str(root)], cwd=str(root))
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=90)) as session:
            await session.initialize()
            return {t.name for t in (await session.list_tools()).tools}


def test_mcp_exposes_new_tools_and_keeps_old_ones(tmp_path):
    pytest.importorskip('build123d')
    names = asyncio.run(_tool_names(tmp_path))
    original = {'project', 'context', 'library', 'build', 'motion', 'measure', 'observe', 'reference', 'refine', 'review_motion', 'revision', 'tasks', 'upstream'}
    assert original | {'mode', 'trajectory'} <= names
