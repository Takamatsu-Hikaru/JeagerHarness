import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

import pytest

from mechharness.runtime import Runtime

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
        'transitions': [{'id': 'swap', 'from': 'A', 'to': 'B', 'steps': __STEPS__}],
    }
"""


def _runtime(tmp_path, steps):
    rt = Runtime(tmp_path / 'ws')
    rt.project('create', name='p', project_id='p1')
    src = tmp_path / 'scene.py'
    src.write_text(SOURCE.replace('__STEPS__', repr(steps)), encoding='utf-8')
    rt.build('p1', src)
    return rt


def test_conservation_pass_is_recorded(tmp_path):
    pytest.importorskip('build123d')
    rt = _runtime(tmp_path, [{'release': ['m1'], 'engage': ['m2']}])
    result = rt.mode('p1', 'conservation')
    assert result['result']['status'] == 'pass'
    stored = {c['check_id']: c for c in rt.store.checks('p1')}
    assert stored['mode:conservation']['status'] == 'pass'
    assert rt.store.events('p1', kind='mode')[-1]['coverage']['collision'] == 'not_checked'


def test_conservation_reports_floating_part(tmp_path):
    pytest.importorskip('build123d')
    rt = _runtime(tmp_path, [{'release': ['m1']}, {'engage': ['m2']}])
    result = rt.mode('p1', 'conservation')
    assert result['result']['status'] == 'fail'
    assert result['result']['issues'][0]['parts'] == ['y']
    assert {c['check_id']: c for c in rt.store.checks('p1')}['mode:conservation']['status'] == 'fail'
