import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

import pytest

from mechharness.runtime import Runtime
from mechharness.store import Store, StoreError, StoreValidationError

PLATE = '''
from build123d import Box

def build():
    return {
        "definitions": [{"id": "plate", "shape": Box(80, 50, 8)}],
        "instances": [{"id": "base", "definition_id": "plate",
                       "pose": {"position": [0, 0, 0], "rotation": [0, 0, 0]}}],
        "relations": [], "drivers": {}, "states": {},
    }
'''


def _runtime(tmp_path):
    rt = Runtime(tmp_path / 'ws')
    rt.project('create', name='p', project_id='p1')
    src = tmp_path / 'plate.py'
    src.write_text(PLATE, encoding='utf-8')
    return rt, src


def _store():
    store = Store(tempfile.mkdtemp(prefix='mechharness-events-'))
    store.create_project('x', 'p1')
    return store


def test_store_events_pairing_and_filters():
    store = _store()
    accept = store.record_event('p1', 'review', 'refine', decision='accept', inputs={'trial': 1})
    reject = store.record_event('p1', 'review', 'refine', decision='reject', inputs={'trial': 2}, pair_of=accept['id'])
    store.record_event('p1', 'motion', 'motion', status='pass', coverage={'collision': 'not_checked'})
    assert [e['id'] for e in store.events('p1')] == [accept['id'], reject['id'], accept['id'] + 2]
    reviews = store.events('p1', kind='review')
    assert [e['decision'] for e in reviews] == ['accept', 'reject']
    assert reviews[1]['pair_of'] == accept['id']
    assert store.events('p1', kind='motion')[0]['coverage'] == {'collision': 'not_checked'}
    assert accept['input_hash'] != reject['input_hash']


def test_store_events_validation():
    store = _store()
    with pytest.raises(StoreValidationError):
        store.record_event('p1', '', 'build')
    with pytest.raises(StoreError):
        store.record_event('missing', 'build', 'build')
    with pytest.raises(StoreError):
        store.record_event('p1', 'build', 'build', revision=99)


def test_tools_append_events_in_order(tmp_path):
    pytest.importorskip('build123d')
    rt, src = _runtime(tmp_path)
    rt.build('p1', src)
    rt.measure('p1', {'type': 'volume'})
    rt.observe('p1', view='iso')
    events = rt.store.events('p1')
    assert [e['kind'] for e in events] == ['build', 'measure', 'observe']
    measure = events[1]
    assert measure['revision'] == 1 and measure['status'] == 'pass' and measure['input_hash']
    assert events[2]['evidence']['render_path'].endswith('.png')


def test_same_input_gives_same_input_hash(tmp_path):
    pytest.importorskip('build123d')
    rt, src = _runtime(tmp_path)
    rt.build('p1', src)
    rt.measure('p1', {'type': 'volume'})
    rt.measure('p1', {'type': 'volume'})
    rt.measure('p1', {'type': 'bounds'})
    hashes = [e['input_hash'] for e in rt.store.events('p1', kind='measure')]
    assert hashes[0] == hashes[1] != hashes[2]


def test_event_write_failure_does_not_break_tool(tmp_path, monkeypatch):
    pytest.importorskip('build123d')
    rt, src = _runtime(tmp_path)
    rt.build('p1', src)

    def boom(*args, **kwargs):
        raise RuntimeError('disk full')

    monkeypatch.setattr(rt.store, 'record_event', boom)
    result = rt.measure('p1', {'type': 'volume'})
    assert result['ok'] is True
    assert result['measurement']['volume'] == pytest.approx(80 * 50 * 8)
