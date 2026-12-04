'''Modes, mates and transitions: connection-graph rewriting for transforming mechanisms.

Optional scene fields; a scene without them behaves exactly as before.
  mates:       [{id, type, a: 'inst.port', b: 'inst.port', axis_sense?: 'aligned'|'opposed' (rigid only),
                 tolerance?: {position, axis_deg, roll_deg}}]
  modes:       [{id, mates: [mate ids], drivers?: {joint: q}}]
  transitions: [{id, from, to, steps: [{release?: [ids], engage?: [ids]}]}]
Ports come from definition ports; 'inst.port' names the port on that instance.
A port is {position, axis, ref?}; the optional 'ref' is a direction in the port frame that
is not parallel to 'axis' and fixes the clocking (roll) about the axis. Rigid and prismatic
mates compare roll only when both ports declare 'ref' (the world ref directions must coincide);
otherwise roll is reported not_checked. Scenes use both conventions for rigid seats (identical
datums with aligned axes, or face normals that oppose), so a rigid mate's axis direction is
compared only when it declares axis_sense; otherwise the sign is reported not_checked.
An instance may declare 'ground': true (fixed to the world / the frame that carries the load).
The joint tree in relations is the invariant skeleton; mates are the connections
that are rewritten between modes.
'''

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

from . import kinematics as K

MATE_TYPES = ('rigid', 'revolute', 'prismatic', 'coincident')
DEFAULT_TOLERANCE = {'position': 0.5, 'axis_deg': 2.0}
AXIS_SENSES = ('aligned', 'opposed')


class ModeError(K.KinematicsError):
    '''Invalid mates, modes or transitions.'''


def _owner(ref: str) -> str:
    return ref.rsplit('.', 1)[0]


def _ports(scene: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    defs = {d['id']: d for d in scene.get('definitions') or []}
    out: Dict[str, Dict[str, Any]] = {}
    for inst in scene.get('instances') or []:
        for name, port in (defs.get(inst.get('definition_id'), {}).get('ports') or {}).items():
            out[inst['id'] + '.' + name] = port
    return out


def _vector(value: Any, where: str) -> List[float]:
    if not isinstance(value, (list, tuple)) or len(value) != 3 or not all(
            isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in value):
        raise ModeError('%s must be three finite numbers, got %r' % (where, value))
    return [float(v) for v in value]


def _port_frame(port: Dict[str, Any], where: str):
    '''Validated (axis, ref) of a port in its own frame; ref is None when not declared.'''
    axis = _vector(port.get('axis', [0, 0, 1]), where + ' axis')
    if 'ref' not in port:
        return axis, None
    ref = _vector(port['ref'], where + ' ref')
    na, nr = math.sqrt(sum(v * v for v in axis)), math.sqrt(sum(v * v for v in ref))
    if na == 0 or nr == 0:
        raise ModeError('%s axis and ref must be nonzero' % where)
    cross = [axis[1] * ref[2] - axis[2] * ref[1], axis[2] * ref[0] - axis[0] * ref[2], axis[0] * ref[1] - axis[1] * ref[0]]
    if math.sqrt(sum(v * v for v in cross)) / (na * nr) < 1e-6:
        raise ModeError('%s ref must not be parallel to its axis' % where)
    return axis, ref


def _unique_id(item: Any, seen: Dict[str, Any], kind: str) -> str:
    key = item.get('id') if isinstance(item, dict) else None
    if not isinstance(key, str) or not key or key in seen:
        raise ModeError('%s needs a unique non-empty string id, got %r' % (kind, item))
    return key


def _check_port_conflicts(mates: Dict[str, Dict[str, Any]], active, where: str) -> None:
    used: Dict[str, str] = {}
    for mid in sorted(active):
        for side in ('a', 'b'):
            ref = mates[mid][side]
            if ref in used:
                raise ModeError('%s: port %r is used by both mate %r and mate %r' % (where, ref, used[ref], mid))
            used[ref] = mid


def validate_modes(scene: Dict[str, Any]) -> Dict[str, Any]:
    '''Validate mates/modes/transitions and return index maps. Raises ModeError.'''
    ports = _ports(scene)
    mates: Dict[str, Dict[str, Any]] = {}
    for m in scene.get('mates') or []:
        mid = _unique_id(m, mates, 'mate')
        if m.get('type') not in MATE_TYPES:
            raise ModeError('mate %r has unsupported type %r; expected one of %s' % (mid, m.get('type'), MATE_TYPES))
        for side in ('a', 'b'):
            if m.get(side) not in ports:
                raise ModeError('mate %r side %s references unknown port %r' % (mid, side, m.get(side)))
        if _owner(m['a']) == _owner(m['b']):
            raise ModeError('mate %r connects instance %r to itself' % (mid, _owner(m['a'])))
        for side in ('a', 'b'):
            _port_frame(ports[m[side]], 'mate %r port %r' % (mid, m[side]))
        if 'axis_sense' in m:
            if m['type'] != 'rigid':
                raise ModeError('mate %r: axis_sense applies to rigid mates only; a %s mate constrains the axis line' % (mid, m['type']))
            if m['axis_sense'] not in AXIS_SENSES:
                raise ModeError('mate %r axis_sense must be one of %s, got %r' % (mid, AXIS_SENSES, m['axis_sense']))
        mates[mid] = m

    modes: Dict[str, Dict[str, Any]] = {}
    for mode in scene.get('modes') or []:
        mid = _unique_id(mode, modes, 'mode')
        ids = list(mode.get('mates') or [])
        unknown = [i for i in ids if i not in mates]
        if unknown:
            raise ModeError('mode %r references unknown mates %s' % (mid, unknown))
        _check_port_conflicts(mates, ids, 'mode %r' % mid)
        modes[mid] = {'mates': frozenset(ids), 'drivers': dict(mode.get('drivers') or {})}

    transitions: Dict[str, Dict[str, Any]] = {}
    for t in scene.get('transitions') or []:
        tid = _unique_id(t, transitions, 'transition')
        src, dst = t.get('from'), t.get('to')
        for end in (src, dst):
            if end not in modes:
                raise ModeError('transition %r references unknown mode %r' % (tid, end))
        active = set(modes[src]['mates'])
        for index, step in enumerate(t.get('steps') or []):
            where = 'transition %r step %d' % (tid, index)
            rel, eng = set(step.get('release') or []), set(step.get('engage') or [])
            unknown = (rel | eng) - set(mates)
            if unknown:
                raise ModeError('%s references unknown mates %s' % (where, sorted(unknown)))
            if rel - active:
                raise ModeError('%s releases mates that are not engaged: %s' % (where, sorted(rel - active)))
            if eng & (active - rel):
                raise ModeError('%s engages mates that are already engaged: %s' % (where, sorted(eng & (active - rel))))
            active = (active - rel) | eng
            _check_port_conflicts(mates, active, where)
        if active != set(modes[dst]['mates']):
            raise ModeError('transition %r ends with mates %s but mode %r requires %s' % (tid, sorted(active), dst, sorted(modes[dst]['mates'])))
        transitions[tid] = t
    return {'mates': mates, 'modes': modes, 'transitions': transitions}


def connection_graph(scene: Dict[str, Any], mode_id: str) -> Dict[str, Any]:
    '''Instance connectivity in one mode: skeleton joints plus the mode's active mates.'''
    info = validate_modes(scene)
    if mode_id not in info['modes']:
        raise ModeError('unknown mode %r' % mode_id)
    ids = [i['id'] for i in scene.get('instances') or []]
    parent = {i: i for i in ids}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    skeleton: List[List[str]] = []
    for rel in scene.get('relations') or []:
        if rel.get('type') in K.JOINT_TYPES:
            skeleton.append(sorted([rel['parent'], rel['child']]))
    mate_edges = []
    for mid in sorted(info['modes'][mode_id]['mates']):
        m = info['mates'][mid]
        mate_edges.append({'mate': mid, 'type': m['type'], 'between': sorted([_owner(m['a']), _owner(m['b'])])})
    for a, b in skeleton + [e['between'] for e in mate_edges]:
        parent[find(a)] = find(b)
    groups: Dict[str, List[str]] = {}
    for i in ids:
        groups.setdefault(find(i), []).append(i)
    return {'mode': mode_id, 'skeleton': skeleton, 'mates': mate_edges, 'components': sorted(sorted(g) for g in groups.values())}


ROLL_TYPES = ('rigid', 'prismatic')


def _unit(v: List[float]) -> Optional[List[float]]:
    n = math.sqrt(sum(x * x for x in v))
    return None if n < 1e-12 else [x / n for x in v]


def check_mates(scene: Dict[str, Any], mode_id: str, drivers: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
    '''Measure every active mate of a mode at the mode drivers using real kinematics poses.

    Axis comparison: a rigid mate fixes the full frame. With axis_sense 'aligned' or 'opposed' the
    signed axis is compared, so a part flipped 180 degrees fails; without it the line is compared
    and the sign is listed under coverage.axis_sense_not_checked (both conventions occur).
    Revolute and prismatic mates only constrain the axis line (a pin or a slide works the same in
    either direction), so their axis check is sign-insensitive by design.
    Roll about the axis: rigid and prismatic mates constrain it; it is measured only when both
    ports declare 'ref', otherwise it is listed under coverage.roll_not_checked. Revolute mates
    leave roll free by design; coincident mates constrain position only.
    A mode without mates verifies nothing and returns not_checked.
    '''
    info = validate_modes(scene)
    if mode_id not in info['modes']:
        raise ModeError('unknown mode %r' % mode_id)
    mode = info['modes'][mode_id]
    _, transforms, issues = K.solve(scene, {**mode['drivers'], **(drivers or {})})
    ports = _ports(scene)

    def rotate(m, v):
        return [sum(m[r][c] * v[c] for c in range(3)) for r in range(3)]

    def world(ref: str):
        m, p = transforms[_owner(ref)], ports[ref]
        axis, roll_ref = _port_frame(p, 'port %r' % ref)
        pos = K.apply_transform(m, p.get('position', [0, 0, 0]))
        return pos, K._normalize(rotate(m, axis), 'port axis'), None if roll_ref is None else rotate(m, roll_ref)

    results = []
    sense_not_checked = []
    roll_not_checked = []
    roll_checked = []
    for mid in sorted(mode['mates']):
        mate = info['mates'][mid]
        kind = mate['type']
        tol = {**DEFAULT_TOLERANCE, **(mate.get('tolerance') or {})}
        tol.setdefault('roll_deg', tol['axis_deg'])
        (pa, aa, ra), (pb, ab, rb) = world(mate['a']), world(mate['b'])
        d = [pb[i] - pa[i] for i in range(3)]
        if kind == 'prismatic':
            along = sum(d[i] * aa[i] for i in range(3))
            dist = math.sqrt(max(0.0, sum(x * x for x in d) - along * along))
        else:
            dist = math.sqrt(sum(x * x for x in d))
        dot = sum(aa[i] * ab[i] for i in range(3))
        sense = mate.get('axis_sense')
        if kind == 'coincident':
            axis_sense = 'not_applicable'
        elif kind != 'rigid':
            axis_sense, dot = 'not_applicable', abs(dot)
        elif sense is None:
            axis_sense, dot = 'not_checked', abs(dot)
            sense_not_checked.append(mid)
        else:
            axis_sense = sense
            dot = dot if sense == 'aligned' else -dot
        angle = 0.0 if kind == 'coincident' else math.degrees(math.acos(max(-1.0, min(1.0, dot))))
        ok = dist <= tol['position'] and angle <= tol['axis_deg']
        row = {'mate': mid, 'type': kind, 'position_error_mm': round(dist, 6), 'axis_error_deg': round(angle, 6),
               'axis_sense': axis_sense, 'tolerance': tol}
        if kind not in ROLL_TYPES:
            row['roll'] = 'not_applicable'
        elif ra is None or rb is None:
            row['roll'] = 'not_checked'
            roll_not_checked.append(mid)
        else:
            pra = _unit([ra[i] - sum(ra[j] * aa[j] for j in range(3)) * aa[i] for i in range(3)])
            prb = _unit([rb[i] - sum(rb[j] * aa[j] for j in range(3)) * aa[i] for i in range(3)])
            if pra is None or prb is None:
                roll = 180.0  # ref collapsed onto the axis: the frames are grossly misaligned
            else:
                cross = [pra[1] * prb[2] - pra[2] * prb[1], pra[2] * prb[0] - pra[0] * prb[2], pra[0] * prb[1] - pra[1] * prb[0]]
                roll = math.degrees(math.atan2(math.sqrt(sum(x * x for x in cross)), sum(pra[i] * prb[i] for i in range(3))))
            row['roll'] = 'checked'
            row['roll_error_deg'] = round(roll, 6)
            roll_checked.append(mid)
            ok = ok and roll <= tol['roll_deg']
        row['status'] = 'pass' if ok else 'fail'
        results.append(row)
    signed = [r['mate'] for r in results if r['axis_sense'] in AXIS_SENSES]
    checked = ['port_position', 'port_axis'] + (['port_axis_sense'] if signed else []) + (['port_roll'] if roll_checked else [])
    coverage = {'mode': 'pose_at_mode_drivers', 'checked': checked,
                'axis_sense_not_checked': sense_not_checked, 'roll_not_checked': roll_not_checked,
                'collision': 'not_checked', 'transition_path': 'not_checked'}
    if issues or any(r['status'] != 'pass' for r in results):
        status = 'fail'
    elif not results:
        status = 'not_checked'
        coverage['checked'] = []
    else:
        status = 'pass'
    out = {'mode': mode_id, 'status': status, 'mates': results, 'issues': issues, 'coverage': coverage}
    if not results:
        out['reason'] = 'mode has no mates; nothing to measure'
    return out


def _components(scene: Dict[str, Any], info: Dict[str, Any], active) -> List[List[str]]:
    '''Connected components of instances under skeleton joints, parent_id containment and the active mates.'''
    instances = scene.get('instances') or []
    ids = [i['id'] for i in instances]
    parent = {i: i for i in ids}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    pairs = [[r['parent'], r['child']] for r in scene.get('relations') or [] if r.get('type') in K.JOINT_TYPES]
    pairs += [[i['id'], i['parent_id']] for i in instances if i.get('parent_id') is not None]
    pairs += [[_owner(info['mates'][m]['a']), _owner(info['mates'][m]['b'])] for m in active]
    for a, b in pairs:
        parent[find(a)] = find(b)
    groups: Dict[str, List[str]] = {}
    for i in ids:
        groups.setdefault(find(i), []).append(i)
    return sorted(sorted(g) for g in groups.values())


def _ground(scene: Dict[str, Any]) -> set:
    out = set()
    for inst in scene.get('instances') or []:
        if 'ground' in inst:
            if not isinstance(inst['ground'], bool):
                raise ModeError('instance %r ground must be a boolean, got %r' % (inst.get('id'), inst['ground']))
            if inst['ground']:
                out.add(inst['id'])
    return out


def check_conservation(scene: Dict[str, Any]) -> Dict[str, Any]:
    '''Part conservation across modes and transitions (connectivity only).

    Connectivity edges are skeleton joints, parent_id containment and the active mates.

    With declared ground (instances with 'ground': true) every connected component of every mode
    must contain a ground instance, and every component of every intermediate transition step
    must contain one too, unless it wholly contains a component that is already ungrounded in
    the source or target mode (a loose subassembly may stay loose; it was reported at the mode).

    Without declared ground, which part holds the others is unknown, so each component of the
    source and target modes is assumed to be supported. An intermediate component that does not
    wholly contain any such endpoint component cannot be shown to be supported and is reported
    as floating: a fist and its adapter that leave the body together are caught, not only lone
    parts. Geometry and collisions are not_checked.
    '''
    info = validate_modes(scene)
    ground = _ground(scene)
    issues: List[Dict[str, Any]] = []
    comps_by_mode = {}
    for mode_id in sorted(info['modes']):
        comps = _components(scene, info, info['modes'][mode_id]['mates'])
        comps_by_mode[mode_id] = comps
        if ground:
            for comp in comps:
                if not ground & set(comp):
                    issues.append({'code': 'ungrounded_component', 'mode': mode_id, 'parts': comp})
    for tid in sorted(info['transitions']):
        t = info['transitions'][tid]
        held = [set(c) for c in comps_by_mode[t['from']] + comps_by_mode[t['to']] if not ground & set(c)]
        active = set(info['modes'][t['from']]['mates'])
        for index, step in enumerate(t.get('steps') or []):
            active = (active - set(step.get('release') or [])) | set(step.get('engage') or [])
            floating = [c for c in _components(scene, info, active)
                        if not ground & set(c) and not any(h <= set(c) for h in held)]
            if floating:
                issues.append({'code': 'floating_part_mid_transition', 'transition': tid, 'step': index,
                               'parts': sorted(x for c in floating for x in c), 'components': floating,
                               'ground': 'declared' if ground else 'undeclared'})
    return {
        'status': 'pass' if not issues else 'fail',
        'issues': issues,
        'modes_checked': sorted(info['modes']),
        'transitions_checked': sorted(info['transitions']),
        'ground': sorted(ground),
        'coverage': {
            'mode': 'connectivity_only',
            'connectivity_edges': ['joints', 'parent_id', 'active_mates'],
            'ground': 'declared' if ground else 'undeclared_each_endpoint_component_assumed_supported',
            'mode_grounding': 'checked' if ground else 'not_checked',
            'collision': 'not_checked', 'geometry': 'not_checked',
        },
    }


__all__ = ['MATE_TYPES', 'ModeError', 'validate_modes', 'connection_graph', 'check_mates', 'check_conservation']
