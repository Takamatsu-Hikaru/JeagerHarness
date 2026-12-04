import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from mechharness.modes import check_conservation


def _scene(steps):
    return {
        'definitions': [{'id': 'd', 'ports': {'p1': {'position': [0, 0, 0], 'axis': [1, 0, 0]}, 'p2': {'position': [0, 0, 0], 'axis': [1, 0, 0]}}}],
        'instances': [{'id': n, 'definition_id': 'd'} for n in ('x', 'y', 'z')],
        'relations': [],
        'mates': [
            {'id': 'm1', 'type': 'rigid', 'a': 'x.p1', 'b': 'y.p1'},
            {'id': 'm2', 'type': 'rigid', 'a': 'y.p2', 'b': 'z.p1'},
        ],
        'modes': [{'id': 'A', 'mates': ['m1']}, {'id': 'B', 'mates': ['m2']}],
        'transitions': [{'id': 'swap', 'from': 'A', 'to': 'B', 'steps': steps}],
    }


def test_handover_in_one_step_conserves_parts():
    result = check_conservation(_scene([{'release': ['m1'], 'engage': ['m2']}]))
    assert result['status'] == 'pass'
    assert result['issues'] == []
    assert result['coverage']['collision'] == 'not_checked'


def test_release_before_engage_leaves_a_part_floating():
    result = check_conservation(_scene([{'release': ['m1']}, {'engage': ['m2']}]))
    assert result['status'] == 'fail'
    issue = result['issues'][0]
    assert issue['code'] == 'floating_part_mid_transition'
    assert issue['parts'] == ['y'] and issue['step'] == 0


def test_legacy_scene_without_modes_passes():
    result = check_conservation({'definitions': [], 'instances': []})
    assert result['status'] == 'pass' and result['modes_checked'] == []


P2 = {'p': {'position': [0, 0, 0], 'axis': [0, 0, 1]}, 'q': {'position': [0, 0, 0], 'axis': [0, 0, 1]}}


def _fist_scene(torso_ground=False):
    '''A fist and its clipped adapter leave the body together before the adapter is stowed.'''
    return {
        'definitions': [{'id': 'd', 'ports': P2}],
        'instances': [{'id': n, 'definition_id': 'd', **({'ground': True} if n == 'torso' and torso_ground else {})}
                      for n in ('torso', 'body', 'fist', 'adapter')],
        'relations': [{'id': 'waist', 'type': 'revolute', 'parent': 'torso', 'child': 'body'}],
        'mates': [{'id': 'hold', 'type': 'rigid', 'a': 'body.p', 'b': 'fist.p'},
                  {'id': 'clip', 'type': 'rigid', 'a': 'fist.q', 'b': 'adapter.p'},
                  {'id': 'stow', 'type': 'rigid', 'a': 'body.q', 'b': 'adapter.q'}],
        'modes': [{'id': 'arm', 'mates': ['hold', 'clip']}, {'id': 'car', 'mates': ['stow', 'clip']}],
        'transitions': [{'id': 't', 'from': 'arm', 'to': 'car', 'steps': [{'release': ['hold']}, {'engage': ['stow']}]}],
    }


def test_multi_part_subassembly_dropping_off_is_floating():
    result = check_conservation(_fist_scene())
    assert result['status'] == 'fail'
    issue = result['issues'][0]
    assert issue['code'] == 'floating_part_mid_transition' and issue['step'] == 0
    assert ['adapter', 'fist'] in issue['components'] and issue['ground'] == 'undeclared'


def test_declared_ground_attributes_the_dropped_subassembly_exactly():
    result = check_conservation(_fist_scene(torso_ground=True))
    assert result['status'] == 'fail'
    assert result['issues'] == [{'code': 'floating_part_mid_transition', 'transition': 't', 'step': 0,
                                 'parts': ['adapter', 'fist'], 'components': [['adapter', 'fist']], 'ground': 'declared'}]
    assert result['coverage']['mode_grounding'] == 'checked'


def test_make_before_break_handover_passes():
    scene = _fist_scene(torso_ground=True)
    scene['transitions'][0]['steps'] = [{'engage': ['stow']}, {'release': ['hold']}]
    assert check_conservation(scene)['status'] == 'pass'
    scene = _scene([{'engage': ['m2']}, {'release': ['m1']}])
    assert check_conservation(scene)['status'] == 'pass'


def test_declared_ground_rejects_a_mode_with_a_loose_part():
    scene = _fist_scene(torso_ground=True)
    scene['modes'][1]['mates'] = ['clip']
    scene['transitions'][0]['steps'] = [{'release': ['hold']}]
    result = check_conservation(scene)
    assert result['status'] == 'fail'
    assert {'code': 'ungrounded_component', 'mode': 'car', 'parts': ['adapter', 'fist']} in result['issues']


def test_parent_id_containment_connects_parts():
    scene = _fist_scene(torso_ground=True)
    scene['instances'][3]['parent_id'] = 'body'   # adapter is carried by the body through containment
    scene['instances'][2]['parent_id'] = 'adapter'
    assert check_conservation(scene)['status'] == 'pass'
