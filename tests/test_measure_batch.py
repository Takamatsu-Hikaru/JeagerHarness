import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

import pytest

from mechharness.runtime import Runtime

SRC = '''
from build123d import Box

def build():
    return {
        'definitions': [{'id': 'b', 'shape': Box(10, 10, 10)}],
        'instances': [
            {'id': 'a', 'definition_id': 'b', 'pose': {'position': [0, 0, 0]}},
            {'id': 'c', 'definition_id': 'b', 'pose': {'position': [30, 0, 0]}},
        ],
        'relations': [], 'drivers': {}, 'states': {},
    }
'''

QUERIES = [
    {'type': 'distance', 'a': 'a', 'b': 'c'},
    {'type': 'interference', 'a': 'a', 'b': 'c'},
    {'type': 'volume', 'part': 'a'},
    {'type': 'volume', 'part': 'ghost'},
]


def _rt(tmp_path):
    rt = Runtime(tmp_path / 'ws')
    rt.project('create', name='p', project_id='p1')
    src = tmp_path / 'scene.py'
    src.write_text(SRC, encoding='utf-8')
    rt.build('p1', src)
    return rt


def test_batch_logs_one_event_but_records_every_check(tmp_path):
    pytest.importorskip('build123d')
    rt = _rt(tmp_path)
    result = rt.measure_batch('p1', QUERIES, purpose='clearance sweep')
    assert result['counts'] == {'pass': 3, 'error': 1}
    assert result['status'] == 'error'
    assert result['worst']['min_distance'] == pytest.approx(20.0)
    assert result['worst']['max_intersection_volume'] == pytest.approx(0.0)
    assert rt.store.events('p1', kind='measure') == []
    batch = rt.store.events('p1', kind='measure_batch')
    assert len(batch) == 1
    assert batch[0]['evidence']['purpose'] == 'clearance sweep'
    assert batch[0]['evidence']['query_count'] == 4
    check_ids = {c['check_id'] for c in rt.store.checks('p1')}
    assert {'measure:distance:a:c', 'measure:interference:a:c', 'measure:volume:a'} <= check_ids
    assert 'measure:volume:ghost' in check_ids


def test_single_measure_still_logs_its_own_event(tmp_path):
    pytest.importorskip('build123d')
    rt = _rt(tmp_path)
    rt.measure('p1', {'type': 'volume'})
    assert len(rt.store.events('p1', kind='measure')) == 1


def test_batch_rejects_empty_or_non_list(tmp_path):
    pytest.importorskip('build123d')
    rt = _rt(tmp_path)
    with pytest.raises(ValueError):
        rt.measure_batch('p1', [])
    with pytest.raises(ValueError):
        rt.measure_batch('p1', {'type': 'volume'})
