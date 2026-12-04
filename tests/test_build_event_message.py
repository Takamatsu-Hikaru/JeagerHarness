import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

import pytest

from mechharness.runtime import Runtime

PLATE = '''
from build123d import Box

def build():
    return {'definitions': [{'id': 'plate', 'shape': Box(10, 10, 2)}], 'instances': [{'id': 'base', 'definition_id': 'plate', 'pose': {'position': [0, 0, 0], 'rotation': [0, 0, 0]}}], 'relations': [], 'drivers': {}, 'states': {}}
'''


def test_build_event_carries_the_revision_message(tmp_path):
    pytest.importorskip('build123d')
    rt = Runtime(tmp_path / 'ws')
    rt.project('create', name='p', project_id='p1')
    src = tmp_path / 'plate.py'
    src.write_text(PLATE, encoding='utf-8')
    rt.build('p1', src, message='first cut')
    rt.build('p1', src)
    events = rt.store.events('p1', kind='build')
    assert [e['evidence']['message'] for e in events] == ['first cut', 'build plate.py']
