"""Unit tests for the mechanical harness Store contract.

Run with stdlib unittest, e.g.::

    PYTHONPATH=src python -m unittest tests.test_store -v
"""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mechharness.store import Store, StoreConflictError, StoreError, StoreValidationError


def _scene(definitions, instances, relations=None, states=None, drivers=None):
    return {
        "definitions": definitions,
        "instances": instances,
        "relations": relations or [],
        "states": states or {},
        "drivers": drivers or {},
    }


class StoreTest(unittest.TestCase):
    def make_store(self):
        root = tempfile.mkdtemp(prefix="mechharness-store-")
        return Store(root), root

    def test_tree_and_cross_branch_relation_with_relation_cycle(self):
        store, _ = self.make_store()
        store.create_project("vise", "p1")
        scene = _scene(
            definitions=[
                {"id": "plate", "name": "plate", "parameters": {"width": 80}},
                {"id": "arm", "name": "arm"},
                {"id": "jaw", "name": "jaw"},
            ],
            instances=[
                {"id": "base", "definition_id": "plate"},
                {"id": "arm_i", "definition_id": "arm", "parent_id": "base"},
                {"id": "gripper", "definition_id": "jaw", "parent_id": "arm_i"},
                {"id": "jaw_i", "definition_id": "jaw", "parent_id": "base"},
            ],
            relations=[
                {"id": "j1", "type": "revolute", "parent": "base", "child": "arm_i", "axis": [0, 0, 1]},
                {"id": "j2", "type": "revolute", "parent": "base", "child": "jaw_i", "axis": [0, 0, 1]},
                {"id": "pinch", "type": "revolute", "parent": "jaw_i", "child": "gripper", "axis": [1, 0, 0]},
                {"id": "g1", "type": "gear", "input": "j1", "output": "j2", "ratio": -0.5, "phase": 0},
                {"id": "g2", "type": "gear", "input": "j2", "output": "j1", "ratio": -2.0, "phase": 0},
            ],
        )

        result = store.import_scene("p1", scene)
        self.assertEqual(result["revision"], 1)

        snapshot = store.scene("p1")
        self.assertEqual(snapshot["kind"], "import")
        self.assertEqual({r["id"] for r in snapshot["scene"]["relations"]},
                         {"j1", "j2", "pinch", "g1", "g2"})

        # depth 1 from base excludes gripper (depth 2) and shows the
        # cross-branch joint as a boundary relation.
        context = store.context("p1", scope_id="base", depth=1)
        self.assertEqual([i["id"] for i in context["tree"]], ["base", "arm_i", "jaw_i"])
        self.assertEqual([r["id"] for r in context["boundary_relations"]], ["pinch"])

    def test_shared_definition_modification_invalidates_dependent_checks(self):
        store, _ = self.make_store()
        store.create_project("pins", "p1")
        definition = {
            "id": "pin",
            "name": "pin",
            "parameters": {"length": 10},
            "ports": {"end": {"position": [0, 0, 0], "axis": [0, 0, 1]}},
        }
        instances = [
            {"id": "pin_a", "definition_id": "pin"},
            {"id": "pin_b", "definition_id": "pin"},
        ]
        store.import_scene("p1", _scene([definition], instances))

        rev1 = store.get_project("p1")["current_revision"]
        store.record_check("p1", rev1, "dim", "pass", {"length": 10}, dependencies=["pin"])
        store.record_check("p1", rev1, "pos_a", "pass", {}, dependencies=["pin_a"])

        changed_definition = dict(definition)
        changed_definition["parameters"] = {"length": 12}
        result = store.import_scene("p1", _scene([changed_definition], instances))

        self.assertEqual(result["revision"], 2)
        self.assertIn({"kind": "definition", "id": "pin", "change": "modified"}, result["changed"])
        # Instance ids stay stable; no instance itself changed.
        self.assertEqual({i["id"] for i in store.scene("p1")["scene"]["instances"]},
                         {"pin_a", "pin_b"})
        self.assertFalse(any(c["kind"] == "instance" for c in result["changed"]))

        invalidated = {entry["check_id"] for entry in result["invalidated"]}
        self.assertEqual(invalidated, {"dim", "pos_a"})

        checks = {c["check_id"]: c for c in store.checks("p1", revision=rev1)}
        self.assertTrue(checks["dim"]["invalidated"])
        self.assertTrue(checks["pos_a"]["invalidated"])

    def test_nested_geometry_hash_change_invalidates_shared_definition(self):
        store, _ = self.make_store()
        store.create_project("pins", "p1")
        definition = {
            "id": "pin",
            "name": "pin",
            "parameters": {"length": 10},
            "properties": {
                "volume": 100.0,
                "bounds": [[0, 0, 0], [10, 10, 10]],
                "geometry_hash": "hash-a",
            },
            "step": "definitions/pin.step",
            "stl": "definitions/pin.stl",
        }
        instances = [
            {"id": "pin_a", "definition_id": "pin"},
            {"id": "pin_b", "definition_id": "pin"},
        ]
        store.import_scene("p1", _scene([definition], instances))

        rev1 = store.get_project("p1")["current_revision"]
        store.record_check("p1", rev1, "geom", "pass", {"hash": "hash-a"}, dependencies=["pin"])
        store.record_check("p1", rev1, "pos_a", "pass", {}, dependencies=["pin_a"])

        # Same parameters, but the actual geometry hash changed.
        changed_definition = dict(definition)
        changed_definition["properties"] = dict(definition["properties"], geometry_hash="hash-b")
        result = store.import_scene("p1", _scene([changed_definition], instances))

        self.assertEqual(result["revision"], 2)
        self.assertIn({"kind": "definition", "id": "pin", "change": "modified"}, result["changed"])
        self.assertEqual({c["check_id"] for c in result["invalidated"]}, {"geom", "pos_a"})

    def test_same_nested_geometry_hash_new_path_does_not_invalidate(self):
        store, _ = self.make_store()
        store.create_project("p", "p1")
        definition = {
            "id": "pin",
            "name": "pin",
            "properties": {
                "volume": 100.0,
                "bounds": [[0, 0, 0], [10, 10, 10]],
                "geometry_hash": "hash-a",
            },
            "step": "definitions/pin.step",
            "stl": "definitions/pin.stl",
        }
        instances = [{"id": "pin_a", "definition_id": "pin"}]
        store.import_scene("p1", _scene([definition], instances))

        rev1 = store.get_project("p1")["current_revision"]
        store.record_check("p1", rev1, "geom", "pass", {"hash": "hash-a"}, dependencies=["pin"])

        moved_definition = dict(definition)
        moved_definition["step"] = "definitions/renamed/pin.step"
        moved_definition["stl"] = "definitions/renamed/pin.stl"
        result = store.import_scene("p1", _scene([moved_definition], instances))

        self.assertFalse(any(c["kind"] == "definition" for c in result["changed"]))
        self.assertEqual(result["invalidated"], [])

    def test_metadata_schema_and_dependencies_survive_import_reopen_restore(self):
        store, root = self.make_store()
        store.create_project("p", "p1")
        scene = _scene(
            [{"id": "pin", "parameters": {"length": 10}}],
            [{"id": "base", "definition_id": "pin"}],
        )
        scene["schema"] = "mechharness.manifest/v1"
        scene["metadata"] = {
            "backend": "build123d",
            "version": {"build123d": "0.9.0"},
            "source": {"path": "definitions/pin.py", "hash": "abc123"},
        }
        scene["dependencies"] = ["pin.py"]

        store.import_scene("p1", scene)
        rev1 = store.get_project("p1")["current_revision"]
        snapshot = store.scene("p1")["scene"]
        self.assertEqual(snapshot["schema"], "mechharness.manifest/v1")
        self.assertEqual(snapshot["metadata"]["backend"], "build123d")
        self.assertEqual(snapshot["metadata"]["source"]["path"], "definitions/pin.py")
        self.assertEqual(snapshot["dependencies"], ["pin.py"])

        del store
        reopened = Store(root)
        reopened_scene = reopened.scene("p1")["scene"]
        self.assertEqual(reopened_scene["schema"], "mechharness.manifest/v1")
        self.assertEqual(reopened_scene["metadata"]["source"]["hash"], "abc123")
        self.assertEqual(reopened_scene["dependencies"], ["pin.py"])

        scene_v2 = dict(scene)
        scene_v2["definitions"] = [{"id": "pin", "parameters": {"length": 20}}]
        reopened.import_scene("p1", scene_v2, expected_revision=rev1)

        result = reopened.restore("p1", rev1, expected_revision=2)
        self.assertEqual(result["restored_from"], rev1)
        restored_scene = reopened.scene("p1")["scene"]
        self.assertEqual(restored_scene["schema"], "mechharness.manifest/v1")
        self.assertEqual(restored_scene["metadata"]["source"]["hash"], "abc123")
        self.assertEqual(restored_scene["dependencies"], ["pin.py"])
        self.assertEqual(restored_scene["definitions"][0]["parameters"]["length"], 10)

    def test_failed_transaction_rolls_back_and_expected_revision_conflict(self):
        store, _ = self.make_store()
        store.create_project("vise", "p1")
        good = _scene(
            [{"id": "plate"}],
            [{"id": "base", "definition_id": "plate"}],
        )
        store.import_scene("p1", good)
        self.assertEqual(store.get_project("p1")["current_revision"], 1)

        cycle = _scene(
            [{"id": "plate"}],
            [
                {"id": "a", "definition_id": "plate", "parent_id": "b"},
                {"id": "b", "definition_id": "plate", "parent_id": "a"},
            ],
        )
        with self.assertRaises(StoreValidationError):
            store.import_scene("p1", cycle)

        unknown_definition = _scene(
            [{"id": "plate"}],
            [{"id": "x", "definition_id": "missing"}],
        )
        with self.assertRaises(StoreValidationError):
            store.import_scene("p1", unknown_definition)

        with self.assertRaises(StoreConflictError):
            store.import_scene("p1", good, expected_revision=99)

        # Nothing persisted from the failed imports.
        self.assertEqual(store.get_project("p1")["current_revision"], 1)
        self.assertEqual(store.scene("p1")["revision"], 1)
        with self.assertRaises(StoreError):
            store.scene("p1", 2)

    def test_restore_creates_revision_and_retains_history(self):
        store, _ = self.make_store()
        store.create_project("pins", "p1")
        scene_v1 = _scene(
            [{"id": "pin", "parameters": {"length": 10}}],
            [{"id": "base", "definition_id": "pin"}],
        )
        scene_v2 = _scene(
            [{"id": "pin", "parameters": {"length": 20}}],
            [{"id": "base", "definition_id": "pin"}],
        )
        store.import_scene("p1", scene_v1)
        store.import_scene("p1", scene_v2, expected_revision=1)

        result = store.restore("p1", 1, expected_revision=2)
        self.assertEqual(result["restored_from"], 1)
        self.assertEqual(result["revision"], 3)

        self.assertEqual(store.scene("p1")["scene"]["definitions"][0]["parameters"]["length"], 10)
        self.assertEqual(store.scene("p1")["kind"], "restore")
        self.assertEqual(store.scene("p1")["parent_revision"], 2)

        # History is retained and diff between restored and original is empty.
        self.assertEqual(store.scene("p1", 1)["revision"], 1)
        self.assertEqual(store.scene("p1", 2)["revision"], 2)
        self.assertEqual(store.diff("p1", 1, 3)["definitions"]["modified"], [])

        with self.assertRaises(StoreConflictError):
            store.restore("p1", 1, expected_revision=1)

    def test_persistence_reopen(self):
        store, root = self.make_store()
        store.create_project("persist", "p1")
        store.import_scene(
            "p1",
            _scene([{"id": "plate", "parameters": {"width": 80}}], [{"id": "base", "definition_id": "plate"}]),
        )
        rev = store.get_project("p1")["current_revision"]
        store.record_check("p1", rev, "dim", "pass", {"width": 80}, dependencies=["plate"])
        store.record_state("p1", rev, "pose", {"position": [0, 0, 0]})
        store.put_task("p1", "t1", {"module": "backend", "scope": "plate"})

        del store
        reopened = Store(root)
        self.assertEqual(reopened.projects()[0]["current_revision"], rev)
        self.assertEqual(reopened.scene("p1")["revision"], rev)
        self.assertEqual(reopened.checks("p1")[0]["check_id"], "dim")
        self.assertEqual(reopened.states("p1")[0]["name"], "pose")
        self.assertEqual(reopened.tasks("p1")[0]["task_id"], "t1")

    def test_diff_reports_object_and_relation_changes(self):
        store, _ = self.make_store()
        store.create_project("p", "p1")
        store.import_scene(
            "p1",
            _scene(
                [{"id": "plate", "parameters": {"width": 10}}],
                [{"id": "base", "definition_id": "plate"}],
                [{"id": "hinge", "type": "revolute", "parent": "base", "child": "base", "axis": [0, 0, 1]}],
            ),
        )
        store.import_scene(
            "p1",
            _scene(
                [{"id": "plate", "parameters": {"width": 12}}, {"id": "pin"}],
                [{"id": "base", "definition_id": "plate"}],
                [{"id": "hinge", "type": "prismatic", "parent": "base", "child": "base", "axis": [1, 0, 0]}],
            ),
        )

        diff = store.diff("p1", 1, 2)
        self.assertEqual(diff["definitions"]["added"], ["pin"])
        self.assertEqual(diff["definitions"]["modified"][0]["id"], "plate")
        self.assertEqual(diff["relations"]["modified"][0]["changes"]["type"],
                         {"before": "revolute", "after": "prismatic"})

    def test_ids_are_scoped_by_project_and_library_spans_projects(self):
        store, _ = self.make_store()
        store.create_project("alpha", "alpha")
        store.create_project("beta", "beta")
        scene = _scene(
            [{"id": "plate", "name": "shared plate", "version": "v1", "source": {"path": "plate.py"}}],
            [{"id": "base", "definition_id": "plate"}],
        )
        store.import_scene("alpha", scene)
        store.import_scene("beta", scene)

        library = store.library()
        self.assertEqual({entry["project_id"] for entry in library}, {"alpha", "beta"})
        self.assertEqual({entry["definition_id"] for entry in library}, {"plate"})
        self.assertEqual(library[0]["version"], "v1")

        filtered = store.library(query="shared")
        self.assertEqual(len(filtered), 2)

    def test_context_truncates_compact_view(self):
        store, _ = self.make_store()
        store.create_project("p", "p1")
        instances = [{"id": "base", "definition_id": "plate"}]
        for index in range(5):
            instances.append({"id": f"child{index}", "definition_id": "plate", "parent_id": "base"})
        store.import_scene("p1", _scene([{"id": "plate"}], instances))

        context = store.context("p1", limit=3)
        self.assertEqual(len(context["tree"]), 3)
        self.assertTrue(context["truncated"])
        self.assertEqual(context["counts"]["tree"], 6)


if __name__ == "__main__":
    unittest.main()
