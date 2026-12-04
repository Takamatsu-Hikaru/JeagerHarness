import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'examples'))

import pytest

from mechharness.modes import check_conservation, validate_modes
from mechharness.topology_score import score_topology
from transformer_generator import drop_mates, generate, rewire_joints


@pytest.mark.parametrize('seed', range(10))
def test_generated_scenes_are_valid_and_conserve_parts(seed):
    scene = generate(seed)
    info = validate_modes(scene)
    assert set(info['modes']) == {'vehicle', 'robot'}
    assert check_conservation(scene)['status'] == 'pass'


def test_same_seed_same_scene_and_seeds_vary():
    assert generate(3) == generate(3)
    assert len({json.dumps(generate(s), sort_keys=True) for s in range(10)}) > 1


def test_truth_scores_one_against_itself():
    for seed in range(10):
        scene = generate(seed)
        result = score_topology(scene, copy.deepcopy(scene))
        assert result['overall'] == 1.0
        assert all(layer['score'] == 1.0 for layer in result['layers'].values())


def test_geometry_only_changes_cost_nothing():
    truth = generate(1)
    changed = copy.deepcopy(truth)
    for d in changed['definitions']:
        d['name'] = 'renamed ' + d['id']
        d['parameters'] = {'length': 123.4}
    result = score_topology(truth, changed)
    assert result['overall'] == 1.0
    assert result['coverage']['geometry'] == 'not_compared'


def test_rewiring_lowers_score_strictly_and_only_in_joints():
    truth = generate(5, limbs=4)
    scores = []
    for k in range(4):
        result = score_topology(truth, rewire_joints(truth, k))
        scores.append(result['overall'])
        assert result['layers']['parts']['score'] == 1.0
        assert result['layers']['modes']['score'] == 1.0
        assert result['layers']['joints']['missing'] == k
    assert scores[0] == 1.0
    assert all(a > b for a, b in zip(scores, scores[1:]))


def test_dropping_a_mate_only_hits_the_modes_layer():
    truth = generate(2)
    result = score_topology(truth, drop_mates(truth, 1))
    assert result['layers']['modes']['score'] < 1.0
    assert result['layers']['parts']['score'] == 1.0
    assert result['layers']['joints']['score'] == 1.0
    assert result['overall'] < 1.0


def test_missing_instance_hits_the_parts_layer():
    truth = generate(4)
    candidate = copy.deepcopy(truth)
    candidate['instances'].pop()
    result = score_topology(truth, candidate)
    assert result['layers']['parts']['missing'] == 1
    assert result['layers']['parts']['score'] < 1.0


def test_empty_scenes_score_one_and_invalid_k_is_rejected():
    assert score_topology({}, {})['overall'] == 1.0
    with pytest.raises(ValueError):
        rewire_joints(generate(0, limbs=2), 2)
    with pytest.raises(ValueError):
        drop_mates(generate(0, limbs=2), 3)
