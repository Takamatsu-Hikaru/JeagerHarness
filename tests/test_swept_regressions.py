"""Regressions for swept_clearance driver defaults, containment and transmissions."""

import json
from pathlib import Path

import pytest
from build123d import Box, Pos

from mechharness import backend
from mechharness.swept_clearance import review_swept_clearance


CHAIN = '''
from build123d import Box, Pos

def build():
    return {
        "definitions": [{"id": "base", "shape": Box(10, 10, 10)},
                        {"id": "link", "shape": Pos(15, 0, 0) * Box(30, 4, 4)},
                        {"id": "slider", "shape": Box(6, 6, 6)},
                        {"id": "wall", "shape": Box(4, 80, 20)},
                        {"id": "wheel", "shape": Box(2, 2, 2)}],
        "instances": [{"id": "base", "definition_id": "base"},
                      {"id": "link", "definition_id": "link"},
                      {"id": "slider", "definition_id": "slider"},
                      {"id": "wall", "definition_id": "wall", "pose": {"position": [70, 0, 0]}},
                      {"id": "spinner", "definition_id": "wheel", "pose": {"position": [0, -30, 0]}},
                      {"id": "follower", "definition_id": "wheel", "pose": {"position": [0, 30, 0]}}],
        "relations": [{"id": "shoulder", "type": "revolute", "parent": "base", "child": "link", "axis": [0, 0, 1]},
                      {"id": "slide", "type": "prismatic", "parent": "link", "child": "slider",
                       "axis": [1, 0, 0], "origin": [30, 0, 0], "limits": [0, 20]},
                      {"id": "spin", "type": "revolute", "parent": "base", "child": "spinner", "axis": [0, 0, 1]},
                      {"id": "follow", "type": "revolute", "parent": "base", "child": "follower", "axis": [0, 0, 1]}
                      ] + TRANSMISSIONS,
    }
'''


def _scene(tmp_path, name, transmissions="[]"):
    source = tmp_path / f"{name}.py"
    source.write_text(CHAIN.replace("TRANSMISSIONS", transmissions), encoding="utf-8")
    return backend.build_scene(source, tmp_path / f"{name}-out")


def _keys(**fixed):
    return [{"t": 0, "drivers": {"shoulder": .9, **fixed}}, {"t": 1, "drivers": {"shoulder": -.3, **fixed}}]


def test_undriven_joint_in_chain_rests_at_zero_like_kinematics(tmp_path):
    scene = _scene(tmp_path, "chain")
    checks = [{"a": "slider", "b": "wall", "min_distance": .5}]
    # Before the fix the missing `slide` coordinate raised KeyError in _speed_bound.
    omitted = review_swept_clearance(scene, {"inputs": _keys(), "checks": checks}, tmp_path / "omitted")
    explicit = review_swept_clearance(scene, {"inputs": _keys(slide=0.), "checks": checks}, tmp_path / "explicit")
    assert omitted["status"] == explicit["status"] == "pass"
    assert omitted["summary"]["proved_intervals"] == explicit["summary"]["proved_intervals"]
    assert omitted["summary"]["min_proved_clearance_mm"] == pytest.approx(explicit["summary"]["min_proved_clearance_mm"])


def test_embedded_solid_is_a_collision_not_a_proved_clearance(tmp_path, monkeypatch):
    scene = _scene(tmp_path, "nested")
    # In-memory solids: OCCT reports the 8 mm boundary gap of an embedded box,
    # which the old distance-gated volume test certified as clearance.
    housing = Box(40, 40, 20)
    embedded = Pos(5, 0, 0) * Box(4, 4, 4)
    monkeypatch.setattr(backend, "load_shapes", lambda manifest: {"base": housing, "wheel": embedded,
                                                                  "link": Box(1, 1, 1), "slider": Box(1, 1, 1),
                                                                  "wall": Box(1, 1, 1)})
    inputs = [{"t": 0, "drivers": {"spin": -.5}}, {"t": 1, "drivers": {"spin": .5}}]
    checks = [{"a": "spinner", "b": "base", "min_distance": .1}]
    # Move the spinner instance onto the housing so the small box sits inside it.
    nested = json.loads(json.dumps(scene))
    for instance in nested["instances"]:
        if instance["id"] == "spinner":
            instance["pose"] = {"position": [0, 0, 0]}
    report = review_swept_clearance(nested, {"inputs": inputs, "checks": checks}, tmp_path / "embedded")
    assert report["status"] == "fail", report
    witness = report["summary"]["first_collision"]
    assert witness["distance_mm"] == 0
    assert witness["overlap_mm3"] == pytest.approx(64)


def test_unrelated_transmission_does_not_block_the_check_but_a_coupled_chain_does(tmp_path):
    gear = '[{"id": "gear", "type": "gear", "input": "spin", "output": "follow", "ratio": -1}]'
    scene = _scene(tmp_path, "geared", gear)
    keys = _keys(slide=0., spin=0.)
    keys[1]["drivers"]["spin"] = 1.
    unrelated = review_swept_clearance(scene, {"inputs": keys, "checks": [{"a": "slider", "b": "wall", "min_distance": .5}]},
                                       tmp_path / "unrelated")
    assert unrelated["status"] == "pass", unrelated
    assert unrelated["summary"]["proved_intervals"] > 0
    coupled = review_swept_clearance(scene, {"inputs": keys, "checks": [{"a": "follower", "b": "wall"}]},
                                     tmp_path / "coupled")
    assert coupled["status"] == "not_checked"
    assert coupled["summary"]["transmission_driven_joints"] == [
        {"a": "follower", "b": "wall", "joint": "follow", "transmission": "gear"}]
