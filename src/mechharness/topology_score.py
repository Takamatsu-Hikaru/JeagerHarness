'''Topology scoring: compare the connection structure of two transforming-mechanism scenes.

Only structure is compared, never geometry: definition names, parameters and sizes cost
nothing; instance ids, definition ids, joints and mates do. Three layers, each scored 0..1 and averaged:
  parts:   multiset of (definition_id) per instance id, matched by instance id
  joints:  skeleton joints as (type, parent, child) edges
  modes:   per mode the set of active mate endpoints, plus transitions as (from, to, step count)
A layer where both scenes are empty scores 1.0. Coverage is stated in the result.
'''

from __future__ import annotations

from typing import Any, Dict, Set, Tuple

from . import kinematics as K
from .modes import _owner

LAYERS = ('parts', 'joints', 'modes')


def _parts(scene: Dict[str, Any]) -> Set[Tuple[str, str]]:
    return {(i['id'], i.get('definition_id', '')) for i in scene.get('instances') or []}


def _joints(scene: Dict[str, Any]) -> Set[Tuple[str, str, str]]:
    return {(r['type'], r['parent'], r['child']) for r in scene.get('relations') or [] if r.get('type') in K.JOINT_TYPES}


def _modes(scene: Dict[str, Any]) -> Set[Tuple]:
    mates = {m['id']: m for m in scene.get('mates') or []}
    items: Set[Tuple] = set()
    for mode in scene.get('modes') or []:
        keys = tuple(sorted(tuple(sorted((mates[i]['type'], mates[i]['a'], mates[i]['b']))) for i in mode.get('mates') or [] if i in mates))
        items.add(('mode', mode['id'], keys))
    for t in scene.get('transitions') or []:
        items.add(('transition', t['from'], t['to'], len(t.get('steps') or [])))
    return items


def _similarity(truth: Set, other: Set) -> Tuple[float, int, int]:
    if not truth and not other:
        return 1.0, 0, 0
    missing, extra = len(truth - other), len(other - truth)
    return max(0.0, 1.0 - (missing + extra) / float(len(truth) + len(other))), missing, extra


def score_topology(truth: Dict[str, Any], candidate: Dict[str, Any]) -> Dict[str, Any]:
    '''Return per-layer and overall similarity of candidate to truth (1.0 = identical structure).'''
    extract = {'parts': _parts, 'joints': _joints, 'modes': _modes}
    layers: Dict[str, Any] = {}
    for name in LAYERS:
        value, missing, extra = _similarity(extract[name](truth), extract[name](candidate))
        layers[name] = {'score': round(value, 6), 'missing': missing, 'extra': extra}
    overall = sum(layers[n]['score'] for n in LAYERS) / len(LAYERS)
    return {
        'overall': round(overall, 6),
        'layers': layers,
        'coverage': {'compared': ['part_identity', 'joint_edges', 'mode_mate_sets', 'transition_shape'], 'geometry': 'not_compared', 'transition_step_content': 'only_step_count'},
    }


__all__ = ['LAYERS', 'score_topology']
