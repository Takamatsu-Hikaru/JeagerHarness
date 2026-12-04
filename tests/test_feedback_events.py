import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from mechharness.runtime import Runtime

OBS = {'reference_comparison': 'a', 'depth_and_neighbors': 'b', 'protection': 'c', 'next_step': 'd'}


def _rt(tmp_path, monkeypatch):
    rt = Runtime(tmp_path / 'ws')
    rt.project('create', name='p', project_id='p1')
    seen = []

    def fake(module, action, spec):
        seen.append(spec)
        return {'ok': True, 'result': {'trial_id': 't1'}}

    monkeypatch.setattr(rt, '_visual_action', fake)
    return rt, seen


def _review(rt, decision, trial='t1', metrics=None):
    obs = dict(OBS, **({'metrics': metrics} if metrics else {}))
    rt.refine('feedback', {'project_id': 'p1', 'operation': 'review', 'session_path': 'S', 'trial_id': trial, 'decision': decision, 'observations': obs})


def test_trial_and_review_are_logged_and_project_id_is_stripped(tmp_path, monkeypatch):
    rt, seen = _rt(tmp_path, monkeypatch)
    rt.refine('feedback', {'project_id': 'p1', 'operation': 'trial', 'session_path': 'S', 'intent': {'target_change': 'x'}, 'edit': {'operation': 'smooth'}})
    _review(rt, 'accept')
    assert all('project_id' not in spec for spec in seen)
    kinds = [e['kind'] for e in rt.store.events('p1')]
    assert kinds == ['trial', 'review']
    review = rt.store.events('p1', kind='review')[0]
    assert review['decision'] == 'accept' and review['pair_of'] is None
    assert review['coverage']['observations'] == 'unverified_free_text'


def test_reject_pairs_with_latest_accept_and_structured_observations(tmp_path, monkeypatch):
    rt, _ = _rt(tmp_path, monkeypatch)
    _review(rt, 'accept')
    _review(rt, 'reject', trial='t2', metrics={'iou': 0.81, 'view': 'front'})
    accept, reject = rt.store.events('p1', kind='review')
    assert reject['pair_of'] == accept['id']
    assert reject['coverage']['observations'] == 'structured'


def test_without_project_id_nothing_is_logged(tmp_path, monkeypatch):
    rt, seen = _rt(tmp_path, monkeypatch)
    rt.refine('feedback', {'operation': 'review', 'session_path': 'S', 'trial_id': 't1', 'decision': 'accept', 'observations': OBS})
    assert rt.store.events('p1') == []
    assert seen[0]['operation'] == 'review'


def test_project_review_logs_recorded_override_and_failed_measurement(tmp_path, monkeypatch):
    rt, _ = _rt(tmp_path, monkeypatch)
    review = {'acceptance': 'override', 'override': {'name': 'Review lead', 'reason': 'control'},
              'measurement': {'status': 'fail', 'candidate_sha256': 'a' * 64}}
    monkeypatch.setattr(rt, '_visual_action', lambda *args: {'ok': True, 'result': {'last_review': review}})
    _review(rt, 'accept')
    event = rt.store.events('p1', kind='review')[0]
    assert event['evidence']['acceptance'] == 'override'
    assert event['evidence']['override'] == review['override']
    assert event['evidence']['measurement'] == review['measurement']
