import json
import math
from pathlib import Path

import pytest

from mechharness import backend
from mechharness.swept_clearance import plan_clearance, review_swept_clearance


@pytest.fixture(scope="module")
def swing(tmp_path_factory):
    source = Path(__file__).resolve().parents[1] / "examples/transformation_motion/swing_arm.py"
    return backend.build_scene(source, tmp_path_factory.mktemp("continuous-swing"))


def route(end):
    return [{"t": 0, "drivers": {"swing": -math.pi / 2}},
            {"t": 1, "drivers": {"swing": end}}]


def test_continuous_separation_and_collision_do_not_have_the_same_verdict(swing, tmp_path):
    checks = [{"a": "arm", "b": "blocker", "min_distance": .1}]
    good = review_swept_clearance(swing, {"inputs": route(-1.5 * math.pi), "checks": checks}, tmp_path / "good")
    assert good["status"] == "pass"
    data = json.loads(Path(good["report_path"]).read_text(encoding="utf-8"))
    assert good["summary"]["min_proved_clearance_mm"] > .1
    intervals = sorted(item["interval_s"] for item in data["proved"])
    assert intervals[0][0] == 0 and intervals[-1][-1] == 1
    assert all(a[1] == b[0] for a, b in zip(intervals, intervals[1:]))
    bad = review_swept_clearance(swing, {"inputs": route(.5 * math.pi), "checks": checks}, tmp_path / "bad")
    assert bad["status"] == "fail"
    assert bad["summary"]["first_collision"]["midpoint_s"] == pytest.approx(.5)
    assert bad["summary"]["first_collision"]["overlap_mm3"] == pytest.approx(12.)


def test_touch_and_insufficient_budget_do_not_get_certified(swing, tmp_path):
    trial = {"inputs": route(-1.5 * math.pi), "checks": [{"a": "arm", "b": "dock"}], "max_intervals": 12}
    report = review_swept_clearance(swing, trial, tmp_path)
    assert report["status"] == "not_checked"
    assert report["summary"]["unresolved_count"] > 0


def test_route_search_rejects_first_blocked_rotation_and_returns_a_certified_alternative(swing, tmp_path):
    spec = {"joint": "swing", "start_rad": -math.pi / 2, "target_rad": math.pi / 2,
            "checks": [{"a": "arm", "b": "blocker", "min_distance": .1}]}
    short = plan_clearance(swing, {**spec, "max_routes": 1}, tmp_path / "partial")
    assert short["status"] == "not_checked"
    assert short["summary"]["route_verdicts"][0]["status"] == "fail"
    complete = plan_clearance(swing, spec, tmp_path / "complete")
    assert complete["status"] == "pass"
    assert [r["status"] for r in complete["summary"]["route_verdicts"]] == ["fail", "pass"]
    assert complete["summary"]["selected_route"][-1]["drivers"]["swing"] == pytest.approx(-1.5 * math.pi)


def test_route_search_fails_only_after_every_legal_route_is_refuted(swing, tmp_path):
    # Both equivalent endpoints of +pi/2 are refuted: the short turn hits the
    # blocker and the long turn ends touching the dock face.
    spec = {"joint": "swing", "start_rad": -math.pi / 2, "target_rad": math.pi / 2,
            "checks": [{"a": "arm", "b": "blocker", "min_distance": .1}, {"a": "arm", "b": "dock", "min_distance": .1}]}
    partial = plan_clearance(swing, {**spec, "max_routes": 1}, tmp_path / "partial")
    exhausted = plan_clearance(swing, spec, tmp_path / "exhausted")
    assert exhausted["summary"]["legal_equivalent_endpoints"] == 2
    assert [r["status"] for r in exhausted["summary"]["route_verdicts"]] == ["fail", "fail"]
    assert exhausted["status"] == "fail"
    assert exhausted["summary"]["all_legal_routes_tested"] is True
    assert partial["status"] == "not_checked"
    assert partial["summary"]["all_legal_routes_tested"] is False
