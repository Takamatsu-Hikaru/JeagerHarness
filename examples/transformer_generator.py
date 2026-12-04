'''Seeded generator of small transforming mechanisms with ground-truth topology.

generate(seed) returns a pure-data scene (no shapes): a torso, 2-4 limbs of 1-2 segments,
revolute skeleton joints and one rigid dock mate per limb. Mode 'vehicle' has every dock
mated, mode 'robot' has none; the unfold/fold transitions release or engage the docks in a
seeded order (all at once, or one limb per step). The scene itself is the ground truth that a
reconstruction is scored against with mechharness.topology_score.score_topology.

rewire_joints and drop_mates make controlled corruptions for scoring tests; their output is
meant for scoring only and may not pass validate_modes.
'''

import copy
import random


def generate(seed, limbs=None):
    rng = random.Random(seed)
    count = limbs if limbs is not None else rng.randint(2, 4)
    defs = {'torso': {'id': 'torso', 'name': 'torso', 'ports': {}}}
    instances = [{'id': 'torso', 'definition_id': 'torso', 'parent_id': None}]
    relations, mates = [], []
    for i in range(count):
        kind = rng.choice(['arm', 'leg'])
        def_id = kind + '_seg'
        defs.setdefault(def_id, {'id': def_id, 'name': kind + ' segment', 'ports': {'tip': {'position': [0, 0, 0], 'axis': [0, 0, 1]}}})
        defs['torso']['ports']['dock%d' % i] = {'position': [0, 0, 0], 'axis': [0, 0, 1]}
        parent = 'torso'
        for s in range(rng.randint(1, 2)):
            inst = '%s%d_%d' % (kind, i, s)
            instances.append({'id': inst, 'definition_id': def_id, 'parent_id': parent})
            relations.append({'id': 'j_' + inst, 'type': 'revolute', 'parent': parent, 'child': inst, 'origin': [0, 0, 0], 'axis': [0, 1, 0]})
            parent = inst
        mates.append({'id': 'dock%d' % i, 'type': 'rigid', 'a': 'torso.dock%d' % i, 'b': parent + '.tip'})
    ids = [m['id'] for m in mates]
    order = ids[:]
    rng.shuffle(order)
    if rng.random() < 0.5:
        unfold, fold = [{'release': ids}], [{'engage': ids}]
    else:
        unfold = [{'release': [m]} for m in order]
        fold = [{'engage': [m]} for m in reversed(order)]
    return {
        'definitions': list(defs.values()),
        'instances': instances,
        'relations': relations,
        'drivers': {},
        'states': {},
        'mates': mates,
        'modes': [{'id': 'vehicle', 'mates': ids}, {'id': 'robot', 'mates': []}],
        'transitions': [
            {'id': 'unfold', 'from': 'vehicle', 'to': 'robot', 'steps': unfold},
            {'id': 'fold', 'from': 'robot', 'to': 'vehicle', 'steps': fold},
        ],
    }


def rewire_joints(scene, k):
    '''Reattach the first k limb roots to the next limb instead of the torso (k < limb count).'''
    out = copy.deepcopy(scene)
    roots = [r for r in out['relations'] if r['parent'] == 'torso']
    if not 0 <= k < len(roots):
        raise ValueError('k must be in 0..%d' % (len(roots) - 1))
    for i in range(k):
        roots[i]['parent'] = roots[i + 1]['child']
    return out


def drop_mates(scene, k):
    '''Remove the first k mates from the vehicle mode.'''
    out = copy.deepcopy(scene)
    mode = next(m for m in out['modes'] if m['id'] == 'vehicle')
    if not 0 <= k <= len(mode['mates']):
        raise ValueError('k out of range')
    mode['mates'] = mode['mates'][k:]
    return out
