import json

import pytest

from mechharness.feedback import feedback_action, lock_file


@pytest.fixture
def review_trial(tmp_path):
    source = tmp_path / "baseline.blend"
    source.write_bytes(b"baseline revision")
    candidate = tmp_path / "candidate.blend"
    candidate.write_bytes(b"candidate revision")
    base, changed = map(lock_file, (source, candidate))

    def preview(asset):
        return {"blend_path": asset["path"], "blend_sha256": asset["sha256"], "images": {}}

    state = {"revision": 1, "locks": [], "current": base, "required_metrics": ["depth.visor", "depth.guard"],
             "trials": [{"id": "local", "base": base, "decision": "pending", "comparison_locks": [],
                         "edit": {"status": "ok", "protection_pass": True, "candidate_path": changed["path"],
                                  "candidate_sha256": changed["sha256"]},
                         "before": preview(base), "after": preview(changed)}]}
    session = tmp_path / "session.json"
    session.write_text(json.dumps(state))
    request = {"operation": "review", "session_path": str(session), "expected_revision": 1,
               "trial_id": "local", "decision": "accept",
               "observations": dict.fromkeys(("reference_comparison", "depth_and_neighbors",
                                               "protection", "next_step"), "reviewed control")}
    return request, session, changed


@pytest.mark.parametrize("reason", [
    "absent", "missing_metric", "failed", "not_checked", "error", "stale", "empty_value", "changed_source",
])
def test_accept_refuses_inadequate_measurement_without_changing_baseline(review_trial, tmp_path, reason):
    request, session, candidate = review_trial
    before = session.read_bytes()
    report = {"candidate_sha256": candidate["sha256"], "metrics": {
        "depth.visor": {"status": "pass", "value": -1.7},
        "depth.guard": {"status": "pass", "value": 1.8},
    }}
    if reason == "missing_metric":
        del report["metrics"]["depth.visor"]
    if reason in {"failed", "not_checked", "error"}:
        report["metrics"]["depth.visor"]["status"] = "fail" if reason == "failed" else reason
    if reason == "stale":
        report["candidate_sha256"] = "0" * 64
    if reason == "empty_value":
        del report["metrics"]["depth.visor"]["value"]
    if reason == "changed_source":
        source = tmp_path / "contour.json"
        source.write_text("original measurement")
        report["sources"] = [lock_file(source)]
        source.write_text("changed measurement")
    if reason != "absent":
        path = tmp_path / "measurement.json"
        path.write_text(json.dumps(report))
        request["measurement_path"] = str(path)
    with pytest.raises(ValueError, match="measurement"):
        feedback_action(request, tmp_path)
    assert session.read_bytes() == before


@pytest.mark.parametrize("override", [False, True])
def test_accept_records_bound_measurement_or_named_override(review_trial, tmp_path, override):
    request, session, candidate = review_trial
    report = {"candidate_sha256": candidate["sha256"], "metrics": {
        "depth.visor": {"status": "fail" if override else "pass", "value": -.4 if override else -1.7},
        "depth.guard": {"status": "pass", "value": 1.8},
    }}
    path = tmp_path / "measurement.json"
    path.write_text(json.dumps(report))
    request["measurement_path"] = str(path)
    if override:
        with pytest.raises(ValueError, match="name and reason"):
            feedback_action({**request, "override": {"name": "reviewer"}}, tmp_path)
        request["override"] = {"name": "reviewer", "reason": "demonstrate an exception"}
    result = feedback_action(request, tmp_path)
    recorded = result["last_review"]["measurement"]
    assert result["current"] == candidate
    assert recorded["status"] == ("fail" if override else "pass")
    assert recorded["report"] == lock_file(path)
    assert recorded["candidate_sha256"] == candidate["sha256"]
    assert result["last_review"].get("override") == request.get("override")
    assert json.loads(session.read_text())["trials"][0]["review"] == result["last_review"]
