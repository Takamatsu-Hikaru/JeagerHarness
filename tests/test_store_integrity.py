"""Store integrity regressions: atomic revision guard, concurrent init,
complete change detection and two-way containment invalidation."""

import copy
import sqlite3
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pytest

import mechharness.store as store_module
from mechharness.store import MIGRATIONS, Store, StoreConflictError


def _scene(definitions, instances, relations=None, drivers=None, **extra):
    scene = {"definitions": definitions, "instances": instances, "relations": relations or [],
             "states": {}, "drivers": drivers or {}}
    scene.update(extra)
    return scene


def _store():
    store = Store(tempfile.mkdtemp(prefix="mechharness-integrity-"))
    store.create_project("p", "p")
    return store


# ---------------------------------------------------------------------------
# Concurrency
# ---------------------------------------------------------------------------


def test_expected_revision_guard_is_atomic_under_concurrent_writers(monkeypatch):
    store = _store()
    store.import_scene("p", _scene([{"id": "d"}], [{"id": "a", "definition_id": "d"}]))

    original = store_module._validate_scene

    def slow_validate(scene):
        result = original(scene)
        time.sleep(0.4)  # widen the check-then-write window
        return result

    monkeypatch.setattr(store_module, "_validate_scene", slow_validate)
    outcomes = []
    barrier = threading.Barrier(2)

    def writer(tag):
        barrier.wait()
        try:
            scene = _scene([{"id": "d", "parameters": {"t": tag}}], [{"id": "a", "definition_id": "d"}])
            outcomes.append(("ok", store.import_scene("p", scene, expected_revision=1)["revision"]))
        except StoreConflictError:
            outcomes.append(("conflict", None))

    threads = [threading.Thread(target=writer, args=(i,)) for i in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(kind for kind, _ in outcomes) == ["conflict", "ok"], outcomes
    conn = sqlite3.connect(store.db_path)
    try:
        rows = conn.execute("SELECT id, parent_revision FROM revisions ORDER BY id").fetchall()
    finally:
        conn.close()
    assert rows == [(1, None), (2, 1)]


def test_concurrent_fresh_store_initialisation_is_idempotent():
    failures = []
    for _ in range(10):
        root = tempfile.mkdtemp(prefix="mechharness-init-")
        barrier = threading.Barrier(3)

        def opener():
            barrier.wait()
            try:
                Store(root)
            except Exception as exc:  # noqa: BLE001 - collected and asserted below
                failures.append(f"{type(exc).__name__}: {exc}")

        threads = [threading.Thread(target=opener) for _ in range(3)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        conn = sqlite3.connect(Path(root) / "store.sqlite3")
        try:
            assert conn.execute("PRAGMA user_version").fetchone()[0] == len(MIGRATIONS)
        finally:
            conn.close()
    assert failures == []


def test_partially_applied_legacy_migration_recovers(tmp_path):
    # A pre-fix non-transactional migration could leave tables created but
    # user_version not bumped; reopening must not crash.
    root = tmp_path / "legacy"
    Store(root)
    conn = sqlite3.connect(root / "store.sqlite3")
    conn.execute("PRAGMA user_version = 1")
    conn.commit()
    conn.close()
    reopened = Store(root)
    reopened.create_project("p", "p")
    conn = sqlite3.connect(root / "store.sqlite3")
    try:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == len(MIGRATIONS)
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Change detection / invalidation
# ---------------------------------------------------------------------------


def test_child_change_invalidates_check_on_parent_assembly_only():
    store = _store()
    s1 = _scene([{"id": "asm"}, {"id": "leaf", "parameters": {"w": 1}}, {"id": "other"}],
                [{"id": "arm", "definition_id": "asm"},
                 {"id": "finger", "definition_id": "leaf", "parent_id": "arm"},
                 {"id": "thumb", "definition_id": "other", "parent_id": "arm"}])
    rev = store.import_scene("p", s1)["revision"]
    store.record_check("p", rev, "arm_reach", "pass", {}, ["arm"])
    store.record_check("p", rev, "thumb_only", "pass", {}, ["thumb"])
    s2 = copy.deepcopy(s1)
    s2["definitions"][1]["parameters"]["w"] = 2
    result = store.import_scene("p", s2)
    invalidated = {entry["check_id"] for entry in result["invalidated"]}
    assert "arm_reach" in invalidated
    # Upward propagation must not fan back down to unrelated siblings.
    assert "thumb_only" not in invalidated


def test_scene_default_driver_change_invalidates_posed_checks():
    store = _store()
    s1 = _scene([{"id": "d"}],
                [{"id": "base", "definition_id": "d"}, {"id": "door", "definition_id": "d"},
                 {"id": "wall", "definition_id": "d"}],
                [{"id": "hinge", "type": "revolute", "parent": "base", "child": "door", "axis": [0, 0, 1]}],
                drivers={"hinge": 0.0})
    rev = store.import_scene("p", s1)["revision"]
    store.record_check("p", rev, "measure:interference:door:wall", "pass", {}, ["door", "wall"])
    s2 = copy.deepcopy(s1)
    s2["drivers"]["hinge"] = 1.2
    result = store.import_scene("p", s2)
    assert {"kind": "driver", "id": "hinge", "change": "modified"} in result["changed"]
    assert {entry["check_id"] for entry in result["invalidated"]} == {"measure:interference:door:wall"}


def test_mate_mode_and_transition_edits_are_changes():
    store = _store()
    s1 = _scene([{"id": "d"}], [{"id": "a", "definition_id": "d"}, {"id": "b", "definition_id": "d"}],
                mates=[{"id": "m1", "a": "a.p", "b": "b.p", "tol": 0.1},
                       {"id": "m2", "a": "a.q", "b": "b.q", "tol": 0.1}],
                modes=[{"id": "x", "mates": ["m1"]}, {"id": "y", "mates": ["m2"]}],
                transitions=[{"id": "t", "from": "x", "to": "y", "steps": []}])
    rev = store.import_scene("p", s1)["revision"]
    # Dependencies as recorded by Runtime.mode: owners + mate ids.
    store.record_check("p", rev, "mode:x", "pass", {}, ["a", "b", "m1"])
    store.record_check("p", rev, "mode:y", "pass", {}, ["a", "b", "m2"])

    s2 = copy.deepcopy(s1)
    s2["mates"][0]["tol"] = 50
    result = store.import_scene("p", s2)
    assert {"kind": "mate", "id": "m1", "change": "modified"} in result["changed"]
    assert {entry["check_id"] for entry in result["invalidated"]} == {"mode:x"}
    assert store.diff("p", 1, 2)["mates"]["modified"][0]["id"] == "m1"

    rev = result["revision"]
    store.record_check("p", rev, "mode:y", "pass", {}, ["a", "b", "m2"])
    s3 = copy.deepcopy(s2)
    s3["modes"][1]["drivers"] = {"j": 1.0}  # mode y edited, no mate edited
    result = store.import_scene("p", s3)
    assert {"kind": "mode", "id": "y", "change": "modified"} in result["changed"]
    assert {entry["check_id"] for entry in result["invalidated"]} == {"mode:y"}

    rev = result["revision"]
    store.record_check("p", rev, "mode:y", "pass", {}, ["a", "b", "m2"])
    s4 = copy.deepcopy(s3)
    s4["transitions"][0]["steps"] = [{"release": ["m1"], "engage": ["m2"]}]
    result = store.import_scene("p", s4)
    assert {"kind": "transition", "id": "t", "change": "modified"} in result["changed"]
    assert "mode:y" in {entry["check_id"] for entry in result["invalidated"]}


def test_non_shape_definition_and_instance_fields_are_changes():
    store = _store()
    s1 = _scene([{"id": "d", "mass": 1.0}], [{"id": "a", "definition_id": "d", "ports_override": 1}])
    rev = store.import_scene("p", s1)["revision"]
    store.record_check("p", rev, "static", "pass", {}, ["d"])
    s2 = copy.deepcopy(s1)
    s2["definitions"][0]["mass"] = 9.0
    result = store.import_scene("p", s2)
    assert {"kind": "definition", "id": "d", "change": "modified"} in result["changed"]
    assert {entry["check_id"] for entry in result["invalidated"]} == {"static"}

    rev = result["revision"]
    store.record_check("p", rev, "inst", "pass", {}, ["a"])
    s3 = copy.deepcopy(s2)
    s3["instances"][0]["ports_override"] = 2
    result = store.import_scene("p", s3)
    assert {"kind": "instance", "id": "a", "change": "modified"} in result["changed"]
    assert {entry["check_id"] for entry in result["invalidated"]} == {"inst"}


def test_rebuild_artifacts_with_same_geometry_hash_are_not_changes():
    # Native manifests carry per-build file paths and STEP/STL digests; those
    # must stay excluded so an identical rebuild invalidates nothing.
    store = _store()
    definition = {"id": "d", "properties": {"volume": 1.0, "bounds": [0, 1], "geometry_hash": "h"},
                  "step": "/b1/d.step", "stl": "/b1/d.stl", "step_sha256": "s1", "stl_sha256": "t1"}
    rev = store.import_scene("p", _scene([definition], [{"id": "a", "definition_id": "d"}]))["revision"]
    store.record_check("p", rev, "geom", "pass", {}, ["d"])
    moved = dict(definition, step="/b2/d.step", stl="/b2/d.stl", step_sha256="s2", stl_sha256="t2")
    result = store.import_scene("p", _scene([moved], [{"id": "a", "definition_id": "d"}]))
    assert result["changed"] == []
    assert result["invalidated"] == []
