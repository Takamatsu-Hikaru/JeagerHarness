import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

import pytest

from mechharness.modes import ModeError, check_mates, connection_graph, validate_modes


def _scene(trailer_x=10.0):
    return {
        'definitions': [
            {'id': 'body', 'ports': {'hitch': {'position': [10, 0, 0], 'axis': [1, 0, 0]}}},
            {'id': 'trailer', 'ports': {'hitch': {'position': [0, 0, 0], 'axis': [1, 0, 0]}}},
        ],
        'instances': [
            {'id': 'body', 'definition_id': 'body', 'pose': {'position': [0, 0, 0]}},
            {'id': 'trailer', 'definition_id': 'trailer', 'pose': {'position': [trailer_x, 0, 0]}},
        ],
        'relations': [],
        'mates': [{'id': 'hitch', 'type': 'rigid', 'a': 'body.hitch', 'b': 'trailer.hitch'}],
        'modes': [{'id': 'apart', 'mates': []}, {'id': 'joined', 'mates': ['hitch']}],
        'transitions': [
            {'id': 'dock', 'from': 'apart', 'to': 'joined', 'steps': [{'engage': ['hitch']}]},
            {'id': 'undock', 'from': 'joined', 'to': 'apart', 'steps': [{'release': ['hitch']}]},
        ],
    }


def test_valid_scene_and_legacy_scene():
    info = validate_modes(_scene())
    assert set(info['modes']) == {'apart', 'joined'}
    assert set(info['transitions']) == {'dock', 'undock'}
    legacy = validate_modes({'definitions': [], 'instances': []})
    assert legacy == {'mates': {}, 'modes': {}, 'transitions': {}}


def test_connection_graph_changes_with_mode():
    scene = _scene()
    assert len(connection_graph(scene, 'apart')['components']) == 2
    joined = connection_graph(scene, 'joined')
    assert joined['components'] == [['body', 'trailer']]
    assert joined['mates'][0]['mate'] == 'hitch'


def test_check_mates_pass_when_ports_meet():
    result = check_mates(_scene(), 'joined')
    assert result['status'] == 'pass'
    assert result['mates'][0]['position_error_mm'] == pytest.approx(0.0)
    assert result['coverage']['collision'] == 'not_checked'


def test_check_mates_fail_when_ports_apart():
    result = check_mates(_scene(trailer_x=20.0), 'joined')
    assert result['status'] == 'fail'
    assert result['mates'][0]['position_error_mm'] == pytest.approx(10.0)


def _mutate(fn):
    scene = _scene()
    fn(scene)
    return scene


BAD = {
    'unknown_port': (lambda s: s['mates'][0].update(a='body.nope'), 'unknown port'),
    'self_mate': (lambda s: s['mates'][0].update(a='body.hitch', b='body.hitch'), 'itself'),
    'bad_type': (lambda s: s['mates'][0].update(type='glue'), 'unsupported type'),
    'port_conflict': (lambda s: (s['mates'].append({'id': 'dup', 'type': 'rigid', 'a': 'body.hitch', 'b': 'trailer.hitch'}), s['modes'][1].update(mates=['hitch', 'dup'])), 'port'),
    'unknown_mode_mate': (lambda s: s['modes'][1].update(mates=['ghost']), 'unknown mates'),
    'release_not_engaged': (lambda s: s['transitions'][0].update(steps=[{'release': ['hitch']}]), 'not engaged'),
    'engage_twice': (lambda s: s['transitions'][1].update(steps=[{'engage': ['hitch']}]), 'already engaged'),
    'end_mismatch': (lambda s: s['transitions'][0].update(steps=[]), 'ends with'),
    'unknown_target_mode': (lambda s: s['transitions'][0].update(to='ghost'), 'unknown mode'),
}


@pytest.mark.parametrize('name', sorted(BAD))
def test_invalid_scenes_are_rejected(name):
    mutate, message = BAD[name]
    with pytest.raises(ModeError, match=message):
        validate_modes(_mutate(mutate))


def _flip_scene(latch_pose, ports=None):
    ports = ports or {'p': {'position': [0, 0, 0], 'axis': [0, 0, 1]}}
    return {
        'definitions': [{'id': 'd', 'ports': ports}],
        'instances': [{'id': 'lid', 'definition_id': 'd'}, {'id': 'latch', 'definition_id': 'd', 'pose': latch_pose}],
        'relations': [], 'mates': [{'id': 'lock', 'type': 'rigid', 'a': 'lid.p', 'b': 'latch.p'}],
        'modes': [{'id': 'closed', 'mates': ['lock']}, {'id': 'none', 'mates': []}],
    }


def test_rigid_mate_flipped_180_degrees_fails():
    scene = _flip_scene({'rotation': [180, 0, 0]})
    scene['mates'][0]['axis_sense'] = 'aligned'
    result = check_mates(scene, 'closed')
    assert result['status'] == 'fail'
    assert result['mates'][0]['axis_error_deg'] == pytest.approx(180.0)
    assert result['coverage']['checked'] == ['port_position', 'port_axis', 'port_axis_sense']
    scene['mates'][0]['axis_sense'] = 'opposed'   # facing seats: the same pose is now the intended one
    assert check_mates(scene, 'closed')['status'] == 'pass'
    scene['instances'][1]['pose'] = {}
    assert check_mates(scene, 'closed')['status'] == 'fail'


def test_rigid_mate_without_axis_sense_lists_the_sign_as_not_checked():
    result = check_mates(_flip_scene({'rotation': [180, 0, 0]}), 'closed')
    # Both conventions occur in real scenes, so an undeclared sign is not judged, and not claimed.
    assert result['status'] == 'pass'
    assert result['mates'][0]['axis_sense'] == 'not_checked'
    assert result['coverage']['axis_sense_not_checked'] == ['lock']
    assert 'port_axis_sense' not in result['coverage']['checked']


def test_axis_sense_only_on_rigid_mates():
    scene = _flip_scene({})
    scene['mates'][0].update(type='revolute', axis_sense='aligned')
    with pytest.raises(ModeError, match='rigid mates only'):
        validate_modes(scene)


def test_revolute_mate_axis_stays_sign_insensitive():
    scene = _flip_scene({'rotation': [180, 0, 0]})
    scene['mates'][0]['type'] = 'revolute'
    result = check_mates(scene, 'closed')
    assert result['status'] == 'pass' and result['mates'][0]['roll'] == 'not_applicable'
    assert result['mates'][0]['axis_sense'] == 'not_applicable'


def test_rigid_mate_roll_is_compared_when_both_ports_declare_ref():
    ports = {'p': {'position': [0, 0, 0], 'axis': [0, 0, 1], 'ref': [1, 0, 0]}}
    clocked = check_mates(_flip_scene({'rotation': [0, 0, 90]}, ports), 'closed')
    assert clocked['status'] == 'fail'
    assert clocked['mates'][0]['roll_error_deg'] == pytest.approx(90.0)
    aligned = check_mates(_flip_scene({'rotation': [0, 0, 0.5]}, ports), 'closed')
    assert aligned['status'] == 'pass' and 'port_roll' in aligned['coverage']['checked']


def test_rigid_mate_roll_without_ref_is_listed_not_checked():
    result = check_mates(_flip_scene({'rotation': [0, 0, 90]}), 'closed')
    # Position and axis agree, so status is not flipped, but roll is not claimed as verified.
    assert result['status'] == 'pass'
    assert result['mates'][0]['roll'] == 'not_checked'
    assert result['coverage']['roll_not_checked'] == ['lock']
    assert 'port_roll' not in result['coverage']['checked']


def test_mode_without_mates_is_not_checked():
    result = check_mates(_flip_scene({}), 'none')
    assert result['status'] == 'not_checked' and result['mates'] == []


def test_ref_parallel_to_axis_is_rejected():
    ports = {'p': {'position': [0, 0, 0], 'axis': [0, 0, 1], 'ref': [0, 0, 2]}}
    with pytest.raises(ModeError, match='parallel'):
        validate_modes(_flip_scene({}, ports))
