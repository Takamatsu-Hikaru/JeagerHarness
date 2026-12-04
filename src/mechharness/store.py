"""Versioned project store for mechanical scenes, relations, states and evidence.

The store keeps a single SQLite database under ``Store(root)``.  Revisions are
immutable JSON snapshots of a scene manifest; objects (definitions, instances,
relations) keep stable ids inside a project and are diffed object-by-object on
every import.  Checks bound to a revision are invalidated when a later import
changes a dependency through the containment tree, mechanical relations or a
shared definition.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

#: Mechanical relation types understood by the store.
JOINT_RELATION_TYPES = ("fixed", "revolute", "prismatic")
TRANSMISSION_RELATION_TYPES = ("gear", "screw", "slider_crank")
ALLOWED_RELATION_TYPES = JOINT_RELATION_TYPES + TRANSMISSION_RELATION_TYPES

#: Geometry-ish definition fields whose change invalidates dependent evidence.
#: Native backend manifests store measurements and the stable geometry hash
#: under ``definition["properties"]`` and STEP/STL files under ``step``/``stl``;
#: older manifests may use flat measurement keys or ``step_path``/``stl_path``.
GEOMETRY_KEYS = (
    "volume",
    "bounds",
    "geometry_hash",
    "shape_hash",
    "step_path",
    "stl_path",
    "step",
    "stl",
)

CHECK_STATUSES = ("pass", "fail", "error", "not_checked")

_DB_NAME = "store.sqlite3"
_BUSY_TIMEOUT_S = 30.0

#: Build-product state/artifact rows a restore revision inherits from the
#: revision it restores (the snapshot is identical, so is its geometry).
RESTORE_CARRIED_STATES = ("build",)
RESTORE_CARRIED_ARTIFACT_KINDS = ("build", "manifest", "assembly", "step", "stl")


class StoreError(ValueError):
    """Base error for store validation and consistency failures."""


class StoreValidationError(StoreError):
    """The supplied scene or arguments failed validation."""


class StoreConflictError(StoreError):
    """``expected_revision`` did not match the project's current revision."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _json_loads(text: str | None, default: Any) -> Any:
    if text is None:
        return default
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return default


def _json_dumps(value: Any) -> str:
    try:
        return json.dumps(value, sort_keys=True, allow_nan=False)
    except (TypeError, ValueError) as exc:  # non-serializable native shape etc.
        raise StoreValidationError(f"value is not JSON-serializable: {exc}") from exc


def _empty_scene() -> dict[str, Any]:
    return {
        "definitions": [],
        "instances": [],
        "relations": [],
        "states": {},
        "drivers": {},
    }


def _require_dict(value: Any, where: str) -> dict:
    if not isinstance(value, dict):
        raise StoreValidationError(f"{where} must be a dict, got {type(value).__name__}")
    return value


def _require_id(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value:
        raise StoreValidationError(f"{where} must be a non-empty string, got {value!r}")
    return value


def _validate_vector(value: Any, where: str, size: int) -> list:
    if not isinstance(value, (list, tuple)) or len(value) != size:
        raise StoreValidationError(f"{where} must be a list of {size} numbers")
    for item in value:
        if not _is_number(item):
            raise StoreValidationError(f"{where} must contain only numbers, got {value!r}")
    return list(value)


def _detect_instance_cycle(parent: dict[str, str | None]) -> list[str] | None:
    """Return a cycle path in the instance containment tree, or None."""
    color: dict[str, int] = {}

    def visit(node: str, stack: list[str]) -> list[str] | None:
        color[node] = 1
        stack.append(node)
        parent_id = parent.get(node)
        if parent_id is not None:
            state = color.get(parent_id, 0)
            if state == 1:
                return stack[stack.index(parent_id):] + [parent_id]
            if state == 0:
                found = visit(parent_id, stack)
                if found is not None:
                    return found
        stack.pop()
        color[node] = 2
        return None

    for node in parent:
        if color.get(node, 0) == 0:
            found = visit(node, [])
            if found is not None:
                return found
    return None


def _validate_scene(scene: Any) -> dict[str, Any]:
    """Validate and normalise a JSON scene manifest.

    ``scene`` must already be a Python object (the JSON-serialisable manifest,
    with native shapes removed).  Unknown top-level keys are ignored so the
    store stays forward-compatible with richer manifests.
    """
    if not isinstance(scene, dict):
        raise StoreValidationError("scene must be a dict")

    definitions = scene.get("definitions") or []
    instances = scene.get("instances") or []
    relations = scene.get("relations") or []
    states = scene.get("states") or {}
    drivers = scene.get("drivers") or {}

    if not isinstance(definitions, list):
        raise StoreValidationError("scene.definitions must be a list")
    if not isinstance(instances, list):
        raise StoreValidationError("scene.instances must be a list")
    if not isinstance(relations, list):
        raise StoreValidationError("scene.relations must be a list")
    states = _require_dict(states, "scene.states")
    drivers = _require_dict(drivers, "scene.drivers")

    definition_ids: set[str] = set()
    normalised_definitions: list[dict[str, Any]] = []
    for index, definition in enumerate(definitions):
        where = f"scene.definitions[{index}]"
        _require_dict(definition, where)
        definition_id = _require_id(definition.get("id"), f"{where}.id")
        if definition_id in definition_ids:
            raise StoreValidationError(f"duplicate definition id {definition_id!r}")
        definition_ids.add(definition_id)

        name = definition.get("name", definition_id)
        if not isinstance(name, str):
            raise StoreValidationError(f"{where}.name must be a string")
        parameters = definition.get("parameters") or {}
        _require_dict(parameters, f"{where}.parameters")
        ports = definition.get("ports") or {}
        _require_dict(ports, f"{where}.ports")

        normalised = dict(definition)
        normalised["id"] = definition_id
        normalised["name"] = name
        normalised["parameters"] = parameters
        normalised["ports"] = ports
        normalised_definitions.append(normalised)

    instance_ids: set[str] = set()
    raw_instances: list[tuple[int, dict]] = []
    for index, instance in enumerate(instances):
        where = f"scene.instances[{index}]"
        _require_dict(instance, where)
        instance_id = _require_id(instance.get("id"), f"{where}.id")
        if instance_id in instance_ids:
            raise StoreValidationError(f"duplicate instance id {instance_id!r}")
        instance_ids.add(instance_id)
        raw_instances.append((index, instance))

    normalised_instances: list[dict[str, Any]] = []
    parent_map: dict[str, str | None] = {}
    for index, instance in raw_instances:
        where = f"scene.instances[{index}]"
        instance_id = instance["id"]
        definition_id = instance.get("definition_id")
        if not isinstance(definition_id, str) or definition_id not in definition_ids:
            raise StoreValidationError(
                f"instance {instance_id!r} references unknown definition {definition_id!r}"
            )
        parent_id = instance.get("parent_id")
        if parent_id is not None:
            if not isinstance(parent_id, str) or parent_id not in instance_ids:
                raise StoreValidationError(
                    f"instance {instance_id!r} references unknown parent {parent_id!r}"
                )
        parent_map[instance_id] = parent_id

        pose = instance.get("pose")
        if pose is not None:
            _require_dict(pose, f"{where}.pose")
            for key in ("position", "rotation"):
                if key in pose:
                    _validate_vector(pose[key], f"{where}.pose.{key}", 3)

        normalised = dict(instance)
        normalised["id"] = instance_id
        normalised["definition_id"] = definition_id
        if pose is not None:
            normalised["pose"] = pose
        normalised_instances.append(normalised)

    cycle = _detect_instance_cycle(parent_map)
    if cycle is not None:
        raise StoreValidationError(f"instance containment cycle: {' -> '.join(cycle)}")

    relation_ids: set[str] = set()
    raw_relations: list[tuple[int, dict]] = []
    for index, relation in enumerate(relations):
        where = f"scene.relations[{index}]"
        _require_dict(relation, where)
        relation_id = _require_id(relation.get("id"), f"{where}.id")
        if relation_id in relation_ids:
            raise StoreValidationError(f"duplicate relation id {relation_id!r}")
        relation_ids.add(relation_id)
        raw_relations.append((index, relation))

    normalised_relations: list[dict[str, Any]] = []
    for index, relation in raw_relations:
        where = f"scene.relations[{index}]"
        relation_id = relation["id"]
        relation_type = relation.get("type")
        if relation_type not in ALLOWED_RELATION_TYPES:
            raise StoreValidationError(
                f"unsupported relation type {relation_type!r} for relation {relation_id!r}"
            )
        normalised = dict(relation)
        normalised["id"] = relation_id
        normalised["type"] = relation_type

        if relation_type in JOINT_RELATION_TYPES:
            for key in ("parent", "child"):
                ref = relation.get(key)
                if not isinstance(ref, str) or ref not in instance_ids:
                    raise StoreValidationError(
                        f"relation {relation_id!r} {key} references unknown instance {ref!r}"
                    )
            if relation.get("origin") is not None:
                _validate_vector(relation["origin"], f"{where}.origin", 3)
            if relation.get("axis") is not None:
                _validate_vector(relation["axis"], f"{where}.axis", 3)
            if relation.get("limits") is not None:
                _validate_vector(relation["limits"], f"{where}.limits", 2)
        else:
            for key in ("input", "output"):
                ref = relation.get(key)
                if not isinstance(ref, str) or ref not in relation_ids:
                    raise StoreValidationError(
                        f"relation {relation_id!r} {key} references unknown relation {ref!r}"
                    )
            if relation_type == "screw":
                if not _is_number(relation.get("lead")):
                    raise StoreValidationError(f"{where}.lead must be a number")
            elif relation_type == "slider_crank":
                if not _is_number(relation.get("radius")):
                    raise StoreValidationError(f"{where}.radius must be a number")
                if not _is_number(relation.get("rod_length")):
                    raise StoreValidationError(f"{where}.rod_length must be a number")
            if relation_type == "gear":
                for key in ("ratio", "phase"):
                    if relation.get(key) is not None and not _is_number(relation[key]):
                        raise StoreValidationError(f"{where}.{key} must be a number")

        normalised_relations.append(normalised)

    normalised: dict[str, Any] = {
        "definitions": normalised_definitions,
        "instances": normalised_instances,
        "relations": normalised_relations,
        "states": states,
        "drivers": drivers,
    }

    # Preserve top-level provenance carried by native backend manifests:
    # schema, metadata (backend/source etc.) and any declared dependencies.
    # These become part of the immutable revision snapshot.
    metadata = scene.get("metadata")
    if metadata is not None:
        normalised["metadata"] = _require_dict(metadata, "scene.metadata")

    schema = scene.get("schema")
    if schema is not None:
        if not isinstance(schema, str) or not schema:
            raise StoreValidationError("scene.schema must be a non-empty string")
        normalised["schema"] = schema

    dependencies = scene.get("dependencies")
    if dependencies is not None:
        if not isinstance(dependencies, list):
            raise StoreValidationError("scene.dependencies must be a list")
        normalised["dependencies"] = dependencies

    for key in ("mates", "modes", "transitions"):
        value = scene.get(key)
        if value is not None:
            if not isinstance(value, list):
                raise StoreValidationError(f"scene.{key} must be a list")
            normalised[key] = value

    return normalised


def _geometry_field(definition: dict, key: str) -> Any:
    """Resolve a geometry field, preferring native nested ``properties``.

    ``volume``/``bounds``/``geometry_hash`` live under ``definition["properties"]``
    in native backend manifests; STEP/STL files live under ``step``/``stl``.
    Older manifests may carry flat measurement keys or ``step_path``/``stl_path``.
    """
    properties = definition.get("properties")
    if isinstance(properties, dict) and key in properties:
        return properties[key]
    if key in ("step", "stl"):
        return definition.get(key, definition.get(f"{key}_path"))
    return definition.get(key)


def _geometry_hash(definition: dict) -> Any:
    value = _geometry_field(definition, "geometry_hash")
    if value is None:
        value = _geometry_field(definition, "shape_hash")
    return value


def _geometry_changed(before: dict, after: dict) -> bool:
    """Whether the actual geometry changed, ignoring relocated identical files.

    A stable geometry hash is authoritative when both sides carry one: a moved
    ``step``/``stl`` path alone is not a geometry change if the hash is
    unchanged.  Without a hash, fall back to actual measurements and then file
    paths.
    """
    before_hash = _geometry_hash(before)
    after_hash = _geometry_hash(after)
    if before_hash is not None and after_hash is not None:
        return before_hash != after_hash

    for key in ("volume", "bounds"):
        if _geometry_field(before, key) != _geometry_field(after, key):
            return True
    for key in ("step", "stl"):
        if _geometry_field(before, key) != _geometry_field(after, key):
            return True
    return False


#: Definition keys judged only through :func:`_geometry_changed`: measurements,
#: geometry hashes and per-build file paths/digests (a rebuild of identical
#: geometry rewrites these without changing the part).
_GEOMETRY_ARTIFACT_KEYS = frozenset(GEOMETRY_KEYS) | {"properties", "step_sha256", "stl_sha256"}
_GEOMETRY_PROPERTY_KEYS = ("volume", "bounds", "geometry_hash", "shape_hash")


def _non_geometry_properties(definition: dict) -> Any:
    properties = definition.get("properties")
    if not isinstance(properties, dict):
        return properties
    return {key: value for key, value in properties.items() if key not in _GEOMETRY_PROPERTY_KEYS}


def _definition_changed(before: dict, after: dict) -> bool:
    """Any authored field (parameters, ports, mass, material, ...) or the geometry."""
    keys = (set(before) | set(after)) - _GEOMETRY_ARTIFACT_KEYS - {"id"}
    if any(before.get(key) != after.get(key) for key in keys):
        return True
    if _non_geometry_properties(before) != _non_geometry_properties(after):
        return True
    return _geometry_changed(before, after)


def _instance_changed(before: dict, after: dict) -> bool:
    keys = (set(before) | set(after)) - {"id"}
    return any(before.get(key) != after.get(key) for key in keys)


#: Optional id-keyed scene collections (transforming mechanisms).
MODE_COLLECTIONS = ("mates", "modes", "transitions")


def _id_map(items: Any) -> dict[str, dict]:
    return {
        item["id"]: item
        for item in (items or [])
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }


def _relation_changed(before: dict, after: dict) -> bool:
    keys = set(before) | set(after)
    keys.discard("id")
    return any(before.get(key) != after.get(key) for key in keys)


def _object_changed(kind: str, before: dict, after: dict) -> bool:
    if kind == "definitions":
        return _definition_changed(before, after)
    if kind == "instances":
        return _instance_changed(before, after)
    if kind == "relations":
        return _relation_changed(before, after)
    return before != after


def _compute_changes(old_scene: dict, new_scene: dict) -> list[dict]:
    """Return object-level changes between two normalised scenes."""
    changed: list[dict] = []
    for kind in ("definitions", "instances", "relations"):
        singular = kind[:-1]
        old_map = {obj["id"]: obj for obj in old_scene[kind]}
        new_map = {obj["id"]: obj for obj in new_scene[kind]}
        for obj_id in sorted(set(old_map) - set(new_map)):
            changed.append({"kind": singular, "id": obj_id, "change": "removed"})
        for obj_id in sorted(set(new_map) - set(old_map)):
            changed.append({"kind": singular, "id": obj_id, "change": "added"})
        for obj_id in sorted(set(old_map) & set(new_map)):
            if _object_changed(kind, old_map[obj_id], new_map[obj_id]):
                changed.append({"kind": singular, "id": obj_id, "change": "modified"})

    for kind in MODE_COLLECTIONS:
        singular = kind[:-1]
        old_map = _id_map(old_scene.get(kind))
        new_map = _id_map(new_scene.get(kind))
        for obj_id in sorted(set(old_map) - set(new_map)):
            changed.append({"kind": singular, "id": obj_id, "change": "removed"})
        for obj_id in sorted(set(new_map) - set(old_map)):
            changed.append({"kind": singular, "id": obj_id, "change": "added"})
        for obj_id in sorted(set(old_map) & set(new_map)):
            if old_map[obj_id] != new_map[obj_id]:
                changed.append({"kind": singular, "id": obj_id, "change": "modified"})

    for kind in ("states", "drivers"):
        old_map = old_scene.get(kind, {})
        new_map = new_scene.get(kind, {})
        for name in sorted(set(old_map) | set(new_map)):
            if name not in old_map:
                changed.append({"kind": kind[:-1], "id": name, "change": "added"})
            elif name not in new_map:
                changed.append({"kind": kind[:-1], "id": name, "change": "removed"})
            elif old_map[name] != new_map[name]:
                changed.append({"kind": kind[:-1], "id": name, "change": "modified"})
    return changed


def _relation_instance_sets(relations: dict[str, dict]) -> dict[str, set[str]]:
    """Map each relation id to the instance ids it ultimately connects."""
    memo: dict[str, set[str]] = {}

    def resolve(relation_id: str, seen: set[str]) -> set[str]:
        if relation_id in memo:
            return memo[relation_id]
        relation = relations.get(relation_id)
        if relation is None or relation_id in seen:
            memo[relation_id] = set()
            return memo[relation_id]
        if relation["type"] in JOINT_RELATION_TYPES:
            result = {relation["parent"], relation["child"]}
        else:
            result: set[str] = set()
            for ref in (relation["input"], relation["output"]):
                result |= resolve(ref, seen | {relation_id})
        memo[relation_id] = result
        return result

    return {relation_id: resolve(relation_id, set()) for relation_id in relations}


def _affected_closure(
    new_scene: dict, changed: list[dict], old_scene: dict | None = None
) -> set[tuple[str, str]]:
    """Find the object ids affected by ``changed`` along all dependency edges.

    Edges follow the instance containment tree (parent -> child), mechanical
    relations (undirected between relations and their instances/references),
    shared definitions (definition -> every instance using it), scene default
    drivers (driver -> its joint relation) and mode wiring (transition -> its
    modes, mode -> its mates; old and new wiring both count).  Finally every
    ancestor assembly of an affected instance is marked affected too (a child
    edit changes the assembly), without fanning back down to its siblings.
    """
    old_scene = old_scene or {}
    mode_maps = [_id_map(scene.get("modes")) for scene in (new_scene, old_scene)]
    transition_maps = [_id_map(scene.get("transitions")) for scene in (new_scene, old_scene)]
    instances = {obj["id"]: obj for obj in new_scene["instances"]}
    relations = {obj["id"]: obj for obj in new_scene["relations"]}

    children: dict[str | None, list[str]] = {}
    for instance_id, instance in instances.items():
        children.setdefault(instance.get("parent_id"), []).append(instance_id)

    def_instances: dict[str, list[str]] = {}
    for instance_id, instance in instances.items():
        def_instances.setdefault(instance["definition_id"], []).append(instance_id)

    rel_instances: dict[str, set[str]] = {}
    rel_relations: dict[str, set[str]] = {}
    for relation_id, relation in relations.items():
        if relation["type"] in JOINT_RELATION_TYPES:
            rel_instances[relation_id] = {relation["parent"], relation["child"]}
            rel_relations[relation_id] = set()
        else:
            rel_instances[relation_id] = set()
            rel_relations[relation_id] = {relation["input"], relation["output"]}

    inst_relations: dict[str, set[str]] = {}
    for relation_id, ids in rel_instances.items():
        for instance_id in ids:
            inst_relations.setdefault(instance_id, set()).add(relation_id)

    relation_consumers: dict[str, set[str]] = {}
    for relation_id, refs in rel_relations.items():
        for ref in refs:
            relation_consumers.setdefault(ref, set()).add(relation_id)

    affected: set[tuple[str, str]] = set()
    queue: list[tuple[str, str]] = []

    def add(kind: str, obj_id: str) -> None:
        key = (kind, obj_id)
        if key not in affected:
            affected.add(key)
            queue.append(key)

    for change in changed:
        add(change["kind"], change["id"])

    while queue:
        kind, obj_id = queue.pop(0)
        if kind == "driver":
            if obj_id in relations:
                add("relation", obj_id)
        elif kind == "mode":
            for modes in mode_maps:
                for mate_id in (modes.get(obj_id) or {}).get("mates") or []:
                    if isinstance(mate_id, str):
                        add("mate", mate_id)
        elif kind == "transition":
            for transitions in transition_maps:
                transition = transitions.get(obj_id) or {}
                for key in ("from", "to"):
                    if isinstance(transition.get(key), str):
                        add("mode", transition[key])
                for step in transition.get("steps") or []:
                    if isinstance(step, dict):
                        for key in ("release", "engage"):
                            for mate_id in step.get(key) or []:
                                if isinstance(mate_id, str):
                                    add("mate", mate_id)
        elif kind == "definition":
            for instance_id in def_instances.get(obj_id, []):
                add("instance", instance_id)
        elif kind == "instance":
            for child_id in children.get(obj_id, []):
                add("instance", child_id)
            for relation_id in inst_relations.get(obj_id, []):
                add("relation", relation_id)
        elif kind == "relation":
            for instance_id in rel_instances.get(obj_id, []):
                add("instance", instance_id)
            for ref in rel_relations.get(obj_id, []):
                add("relation", ref)
            for consumer in relation_consumers.get(obj_id, []):
                add("relation", consumer)

    ancestors: set[tuple[str, str]] = set()
    for kind, obj_id in list(affected):
        if kind != "instance":
            continue
        seen: set[str] = set()
        parent_id = (instances.get(obj_id) or {}).get("parent_id")
        while isinstance(parent_id, str) and parent_id not in seen:
            seen.add(parent_id)
            ancestors.add(("instance", parent_id))
            parent_id = (instances.get(parent_id) or {}).get("parent_id")
    return affected | ancestors


def _diff_scenes(before_scene: dict, after_scene: dict) -> dict:
    """Object and relation level diff between two normalised scenes."""
    result: dict[str, Any] = {}
    for kind in ("definitions", "instances", "relations") + MODE_COLLECTIONS:
        old_map = _id_map(before_scene.get(kind))
        new_map = _id_map(after_scene.get(kind))
        modified = []
        for obj_id in sorted(set(old_map) & set(new_map)):
            keys = set(old_map[obj_id]) | set(new_map[obj_id])
            keys.discard("id")
            changes = {}
            for key in sorted(keys):
                if old_map[obj_id].get(key) != new_map[obj_id].get(key):
                    changes[key] = {"before": old_map[obj_id].get(key), "after": new_map[obj_id].get(key)}
            if changes:
                modified.append({"id": obj_id, "changes": changes})
        result[kind] = {
            "added": sorted(set(new_map) - set(old_map)),
            "removed": sorted(set(old_map) - set(new_map)),
            "modified": modified,
        }

    for kind in ("states", "drivers"):
        old_map = before_scene.get(kind, {})
        new_map = after_scene.get(kind, {})
        modified = []
        for name in sorted(set(old_map) & set(new_map)):
            if old_map[name] != new_map[name]:
                modified.append({"id": name, "changes": {"value": {"before": old_map[name], "after": new_map[name]}}})
        result[kind] = {
            "added": sorted(set(new_map) - set(old_map)),
            "removed": sorted(set(old_map) - set(new_map)),
            "modified": modified,
        }
    return result


MIGRATIONS: list[list[str]] = [
    [
        "CREATE TABLE IF NOT EXISTS projects ("
        " id TEXT PRIMARY KEY,"
        " name TEXT NOT NULL,"
        " current_revision INTEGER"
        ")",
        "CREATE TABLE IF NOT EXISTS revisions ("
        " id INTEGER PRIMARY KEY AUTOINCREMENT,"
        " project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,"
        " parent_revision INTEGER,"
        " kind TEXT NOT NULL,"
        " message TEXT NOT NULL DEFAULT '',"
        " source_hash TEXT NOT NULL DEFAULT '',"
        " created_at TEXT NOT NULL,"
        " snapshot TEXT NOT NULL"
        ")",
        "CREATE INDEX IF NOT EXISTS idx_revisions_project ON revisions(project_id, id)",
        "CREATE TABLE IF NOT EXISTS artifacts ("
        " id INTEGER PRIMARY KEY AUTOINCREMENT,"
        " project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,"
        " revision INTEGER NOT NULL REFERENCES revisions(id) ON DELETE CASCADE,"
        " kind TEXT NOT NULL,"
        " path TEXT NOT NULL,"
        " metadata TEXT NOT NULL DEFAULT '{}',"
        " created_at TEXT NOT NULL"
        ")",
        "CREATE TABLE IF NOT EXISTS checks ("
        " id INTEGER PRIMARY KEY AUTOINCREMENT,"
        " project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,"
        " revision INTEGER NOT NULL REFERENCES revisions(id) ON DELETE CASCADE,"
        " check_id TEXT NOT NULL,"
        " status TEXT NOT NULL,"
        " result TEXT NOT NULL,"
        " dependencies TEXT NOT NULL DEFAULT '[]',"
        " invalidated INTEGER NOT NULL DEFAULT 0,"
        " created_at TEXT NOT NULL,"
        " updated_at TEXT NOT NULL,"
        " UNIQUE(project_id, revision, check_id)"
        ")",
        "CREATE TABLE IF NOT EXISTS states ("
        " id INTEGER PRIMARY KEY AUTOINCREMENT,"
        " project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,"
        " revision INTEGER NOT NULL REFERENCES revisions(id) ON DELETE CASCADE,"
        " name TEXT NOT NULL,"
        " payload TEXT NOT NULL,"
        " created_at TEXT NOT NULL,"
        " updated_at TEXT NOT NULL,"
        " UNIQUE(project_id, revision, name)"
        ")",
        "CREATE TABLE IF NOT EXISTS tasks ("
        " project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,"
        " task_id TEXT NOT NULL,"
        " payload TEXT NOT NULL,"
        " created_at TEXT NOT NULL,"
        " updated_at TEXT NOT NULL,"
        " PRIMARY KEY (project_id, task_id)"
        ")",
    ],
    [
        "CREATE TABLE IF NOT EXISTS events ("
        " id INTEGER PRIMARY KEY AUTOINCREMENT,"
        " project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,"
        " revision INTEGER,"
        " kind TEXT NOT NULL,"
        " tool TEXT NOT NULL,"
        " input_hash TEXT NOT NULL DEFAULT '',"
        " status TEXT,"
        " coverage TEXT,"
        " evidence TEXT NOT NULL DEFAULT '{}',"
        " decision TEXT,"
        " pair_of INTEGER,"
        " created_at TEXT NOT NULL"
        ")",
        "CREATE INDEX IF NOT EXISTS idx_events_project ON events(project_id, id)",
    ],
]


class Store:
    """SQLite-backed versioned store rooted at ``root``.

    ``Store(root)`` creates the directory and database if they do not exist.
    """

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.db_path = self.root / _DB_NAME
        conn = self._connect()
        try:
            self._migrate(conn)
        finally:
            conn.close()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=_BUSY_TIMEOUT_S)
        conn.row_factory = sqlite3.Row
        conn.execute(f"PRAGMA busy_timeout = {int(_BUSY_TIMEOUT_S * 1000)}")
        conn.execute("PRAGMA foreign_keys = ON")
        self._ensure_wal(conn)
        return conn

    @staticmethod
    def _ensure_wal(conn: sqlite3.Connection) -> None:
        """Switch to WAL once; the switch ignores the busy handler, so retry."""
        deadline = time.monotonic() + _BUSY_TIMEOUT_S
        while True:
            try:
                mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
                if str(mode).lower() != "wal":
                    conn.execute("PRAGMA journal_mode = WAL")
                return
            except sqlite3.OperationalError as exc:
                text = str(exc).lower()
                if ("locked" not in text and "busy" not in text) or time.monotonic() > deadline:
                    raise
                time.sleep(0.01)

    @contextmanager
    def _transaction(self, immediate: bool = False) -> Iterator[sqlite3.Connection]:
        """Run one transaction.

        ``immediate=True`` takes the write lock up front (``BEGIN IMMEDIATE``)
        so a read-check-write sequence (e.g. the ``expected_revision`` guard)
        cannot interleave with another writer.
        """
        conn = self._connect()
        try:
            if immediate:
                conn.execute("BEGIN IMMEDIATE")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _migrate(self, conn: sqlite3.Connection) -> None:
        """Apply pending migrations atomically; safe for concurrent openers.

        The version is re-read under the write lock, so a second opener sees
        the first one's committed schema instead of re-running its DDL.
        """
        if conn.execute("PRAGMA user_version").fetchone()[0] >= len(MIGRATIONS):
            return
        conn.execute("BEGIN IMMEDIATE")
        try:
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            for target in range(version + 1, len(MIGRATIONS) + 1):
                for statement in MIGRATIONS[target - 1]:
                    conn.execute(statement)
                conn.execute(f"PRAGMA user_version = {target}")
            conn.commit()
        except Exception:
            conn.rollback()
            raise

    def _project(self, conn: sqlite3.Connection, project_id: str) -> dict:
        row = conn.execute(
            "SELECT id, name, current_revision FROM projects WHERE id = ?",
            (project_id,),
        ).fetchone()
        if row is None:
            raise StoreError(f"unknown project {project_id!r}")
        return {"id": row["id"], "name": row["name"], "current_revision": row["current_revision"]}

    def _revision_row(self, conn: sqlite3.Connection, project_id: str, revision: int) -> sqlite3.Row:
        row = conn.execute(
            "SELECT id, project_id, parent_revision, kind, message, source_hash, created_at, snapshot"
            " FROM revisions WHERE id = ? AND project_id = ?",
            (revision, project_id),
        ).fetchone()
        if row is None:
            raise StoreError(f"unknown revision {revision!r} for project {project_id!r}")
        return row

    def _snapshot_dict(self, row: sqlite3.Row) -> dict:
        return {
            "revision": row["id"],
            "project_id": row["project_id"],
            "parent_revision": row["parent_revision"],
            "kind": row["kind"],
            "message": row["message"],
            "source_hash": row["source_hash"],
            "created_at": row["created_at"],
            "scene": json.loads(row["snapshot"]),
        }

    def _load_scene(self, conn: sqlite3.Connection, project_id: str, revision: int | None) -> dict:
        if revision is None:
            return _empty_scene()
        return json.loads(self._revision_row(conn, project_id, revision)["snapshot"])

    @staticmethod
    def _check_expected(expected_revision: Any, current_revision: int | None) -> None:
        if expected_revision is None:
            return
        try:
            expected = int(expected_revision)
        except (TypeError, ValueError) as exc:
            raise StoreConflictError(f"invalid expected_revision {expected_revision!r}") from exc
        if current_revision is None or expected != current_revision:
            raise StoreConflictError(
                f"expected_revision {expected} does not match current_revision {current_revision}"
            )

    def create_project(self, name: str, project_id: str | None = None) -> dict:
        if not isinstance(name, str) or not name:
            raise StoreValidationError("name must be a non-empty string")
        if project_id is None:
            project_id = uuid.uuid4().hex
        elif not isinstance(project_id, str) or not project_id:
            raise StoreValidationError("project_id must be a non-empty string")
        with self._transaction(immediate=True) as conn:
            existing = conn.execute("SELECT 1 FROM projects WHERE id = ?", (project_id,)).fetchone()
            if existing is not None:
                raise StoreConflictError(f"project {project_id!r} already exists")
            conn.execute(
                "INSERT INTO projects(id, name, current_revision) VALUES(?, ?, NULL)",
                (project_id, name),
            )
            return {"id": project_id, "name": name, "current_revision": None}

    def projects(self) -> list[dict]:
        with self._transaction() as conn:
            rows = conn.execute(
                "SELECT id, name, current_revision FROM projects ORDER BY id"
            ).fetchall()
            return [
                {"id": row["id"], "name": row["name"], "current_revision": row["current_revision"]}
                for row in rows
            ]

    def get_project(self, project_id: str) -> dict:
        with self._transaction() as conn:
            return self._project(conn, project_id)

    def import_scene(
        self,
        project_id: str,
        scene: dict,
        source_hash: str = "",
        message: str = "",
        expected_revision: Any = None,
    ) -> dict:
        """Validate and persist a scene as a new immutable revision.

        Returns ``revision``, ``changed`` (object-level changes) and
        ``invalidated`` (checks on the previous revision whose dependencies
        were touched).
        """
        source_hash = source_hash or ""
        message = message or ""
        with self._transaction(immediate=True) as conn:
            project = self._project(conn, project_id)
            current = project["current_revision"]
            self._check_expected(expected_revision, current)

            normalised = _validate_scene(scene)
            snapshot_json = _json_dumps(normalised)
            old_scene = self._load_scene(conn, project_id, current)
            changed = _compute_changes(old_scene, normalised)
            affected = _affected_closure(normalised, changed, old_scene)

            invalidated: list[dict] = []
            if current is not None:
                affected_ids = {obj_id for _, obj_id in affected}
                check_rows = conn.execute(
                    "SELECT id, check_id, dependencies FROM checks"
                    " WHERE project_id = ? AND revision = ?",
                    (project_id, current),
                ).fetchall()
                now = _now()
                for check in check_rows:
                    deps = _json_loads(check["dependencies"], [])
                    hits = [
                        dep
                        for dep in deps
                        if isinstance(dep, str)
                        and (dep in affected_ids or dep.split(":", 1)[-1] in affected_ids)
                    ]
                    if hits:
                        conn.execute(
                            "UPDATE checks SET invalidated = 1, updated_at = ? WHERE id = ?",
                            (now, check["id"]),
                        )
                        invalidated.append(
                            {"check_id": check["check_id"], "revision": current, "dependencies": hits}
                        )

            created_at = _now()
            cursor = conn.execute(
                "INSERT INTO revisions(project_id, parent_revision, kind, message, source_hash, created_at, snapshot)"
                " VALUES(?, ?, 'import', ?, ?, ?, ?)",
                (project_id, current, message, source_hash, created_at, snapshot_json),
            )
            new_revision = cursor.lastrowid
            conn.execute(
                "UPDATE projects SET current_revision = ? WHERE id = ?",
                (new_revision, project_id),
            )
            return {"revision": new_revision, "changed": changed, "invalidated": invalidated}

    def scene(self, project_id: str, revision: int | None = None) -> dict:
        with self._transaction() as conn:
            project = self._project(conn, project_id)
            if revision is None:
                revision = project["current_revision"]
                if revision is None:
                    raise StoreError(f"project {project_id!r} has no revision yet")
            return self._snapshot_dict(self._revision_row(conn, project_id, revision))

    def context(
        self,
        project_id: str,
        scope_id: str | None = None,
        depth: int = 1,
        limit: int = 20,
    ) -> dict:
        """Compact local view: containment tree, boundary relations, evidence."""
        if not isinstance(depth, int):
            depth = 1
        if not isinstance(limit, int) or limit < 1:
            limit = 20
        with self._transaction() as conn:
            project = self._project(conn, project_id)
            revision = project["current_revision"]
            if revision is None:
                raise StoreError(f"project {project_id!r} has no revision yet")

            scene = self._load_scene(conn, project_id, revision)
            instances = {obj["id"]: obj for obj in scene["instances"]}
            relations = {obj["id"]: obj for obj in scene["relations"]}
            definitions = {obj["id"]: obj for obj in scene["definitions"]}

            children: dict[str | None, list[str]] = {}
            for instance_id, instance in instances.items():
                children.setdefault(instance.get("parent_id"), []).append(instance_id)

            if scope_id is None:
                roots = sorted(
                    instance_id
                    for instance_id, instance in instances.items()
                    if instance.get("parent_id") is None
                )
            else:
                if scope_id not in instances:
                    raise StoreError(f"unknown scope_id {scope_id!r}")
                roots = [scope_id]

            local: list[str] = []
            frontier = roots
            level = 0
            seen: set[str] = set()
            while frontier and (depth < 0 or level <= depth):
                next_frontier: list[str] = []
                for instance_id in frontier:
                    if instance_id in seen:
                        continue
                    seen.add(instance_id)
                    local.append(instance_id)
                    for child in sorted(children.get(instance_id, [])):
                        if child not in seen:
                            next_frontier.append(child)
                frontier = next_frontier
                level += 1

            local_set = set(local)
            rel_instances = _relation_instance_sets(relations)
            boundary: list[dict] = []
            boundary_ids: set[str] = set()
            for relation_id in sorted(relations):
                ids = rel_instances.get(relation_id, set())
                if ids and (ids & local_set) and (ids - local_set):
                    boundary.append(relations[relation_id])
                    boundary_ids.add(relation_id)

            used_definitions: dict[str, list[str]] = {}
            for instance_id in local:
                definition_id = instances[instance_id]["definition_id"]
                used_definitions.setdefault(definition_id, []).append(instance_id)
            definition_entries = []
            for definition_id in sorted(used_definitions):
                definition = definitions[definition_id]
                definition_entries.append(
                    {
                        "id": definition_id,
                        "name": definition.get("name", definition_id),
                        "parameters": definition.get("parameters", {}),
                        "ports": definition.get("ports", {}),
                        "instances": used_definitions[definition_id],
                    }
                )

            state_by_name = {
                name: {"name": name, "payload": payload}
                for name, payload in scene.get("states", {}).items()
            }
            state_rows = conn.execute(
                "SELECT name, payload FROM states WHERE project_id = ? AND revision = ? ORDER BY name",
                (project_id, revision),
            ).fetchall()
            for row in state_rows:
                state_by_name[row["name"]] = {
                    "name": row["name"],
                    "payload": _json_loads(row["payload"], None),
                }
            state_entries = [state_by_name[name] for name in sorted(state_by_name)]

            scope_refs = local_set | set(used_definitions) | boundary_ids
            check_rows = conn.execute(
                "SELECT check_id, status, result, dependencies, invalidated FROM checks"
                " WHERE project_id = ? AND revision = ? ORDER BY check_id",
                (project_id, revision),
            ).fetchall()
            related_checks = []
            for row in check_rows:
                deps = _json_loads(row["dependencies"], [])
                related = any(
                    isinstance(dep, str)
                    and (dep in scope_refs or dep.split(":", 1)[-1] in scope_refs)
                    for dep in deps
                )
                if related:
                    related_checks.append(
                        {
                            "check_id": row["check_id"],
                            "status": row["status"],
                            "result": _json_loads(row["result"], None),
                            "dependencies": deps,
                            "invalidated": bool(row["invalidated"]),
                        }
                    )

            collections = {
                "tree": [instances[instance_id] for instance_id in local],
                "boundary_relations": boundary,
                "definitions": definition_entries,
                "state": state_entries,
                "checks": related_checks,
            }
            truncated = False
            counts = {}
            for key, items in collections.items():
                counts[key] = len(items)
                if len(items) > limit:
                    truncated = True
                    collections[key] = items[:limit]

            return {
                "project_id": project_id,
                "revision": revision,
                "scope_id": scope_id,
                "depth": depth,
                "tree": collections["tree"],
                "boundary_relations": collections["boundary_relations"],
                "definitions": collections["definitions"],
                "state": collections["state"],
                "checks": collections["checks"],
                "truncated": truncated,
                "counts": counts,
            }

    def library(self, project_id: str | None = None, query: str = "", limit: int = 20) -> list[dict]:
        """Reusable definitions and their source/version across projects."""
        if not isinstance(limit, int) or limit < 1:
            limit = 20
        query = (query or "").lower()
        with self._transaction() as conn:
            if project_id is None:
                rows = conn.execute("SELECT id FROM projects ORDER BY id").fetchall()
                project_ids = [row["id"] for row in rows]
            else:
                self._project(conn, project_id)
                project_ids = [project_id]

            results: list[dict] = []
            for pid in project_ids:
                project = self._project(conn, pid)
                revision = project["current_revision"]
                if revision is None:
                    continue
                scene = self._load_scene(conn, pid, revision)
                counts: dict[str, int] = {}
                for instance in scene["instances"]:
                    definition_id = instance["definition_id"]
                    counts[definition_id] = counts.get(definition_id, 0) + 1
                for definition in scene["definitions"]:
                    text = f"{definition['id']} {definition.get('name', definition['id'])}".lower()
                    if query and query not in text:
                        continue
                    results.append(
                        {
                            "project_id": pid,
                            "definition_id": definition["id"],
                            "id": definition["id"],
                            "name": definition.get("name", definition["id"]),
                            "version": definition.get("version"),
                            "source": definition.get("source"),
                            "parameters": definition.get("parameters", {}),
                            "ports": definition.get("ports", {}),
                            "instance_count": counts.get(definition["id"], 0),
                            "revision": revision,
                        }
                    )
            results.sort(key=lambda item: (item["project_id"], item["definition_id"]))
            return results[:limit]

    def diff(self, project_id: str, before: int, after: int | None = None) -> dict:
        """Object and relation level diff between two revisions."""
        with self._transaction() as conn:
            project = self._project(conn, project_id)
            if after is None:
                after = project["current_revision"]
                if after is None:
                    raise StoreError(f"project {project_id!r} has no revision yet")
            before_scene = self._load_scene(conn, project_id, before)
            after_scene = self._load_scene(conn, project_id, after)
            result = _diff_scenes(before_scene, after_scene)
            result["project_id"] = project_id
            result["before"] = before
            result["after"] = after
            return result

    def restore(self, project_id: str, revision: int, expected_revision: Any = None) -> dict:
        """Create a new restore revision from ``revision``, keeping history."""
        with self._transaction(immediate=True) as conn:
            project = self._project(conn, project_id)
            current = project["current_revision"]
            self._check_expected(expected_revision, current)
            target = self._revision_row(conn, project_id, revision)
            created_at = _now()
            cursor = conn.execute(
                "INSERT INTO revisions(project_id, parent_revision, kind, message, source_hash, created_at, snapshot)"
                " VALUES(?, ?, 'restore', ?, '', ?, ?)",
                (project_id, current, f"restore revision {revision}", created_at, target["snapshot"]),
            )
            new_revision = cursor.lastrowid
            conn.execute(
                "UPDATE projects SET current_revision = ? WHERE id = ?",
                (new_revision, project_id),
            )
            # The restored snapshot is byte-identical, so it inherits the build
            # products of the revision it restores (never evidence/checks).
            state_marks = ",".join("?" for _ in RESTORE_CARRIED_STATES)
            conn.execute(
                "INSERT INTO states(project_id, revision, name, payload, created_at, updated_at)"
                " SELECT project_id, ?, name, payload, ?, ? FROM states"
                f" WHERE project_id = ? AND revision = ? AND name IN ({state_marks})",
                (new_revision, created_at, created_at, project_id, revision, *RESTORE_CARRIED_STATES),
            )
            kind_marks = ",".join("?" for _ in RESTORE_CARRIED_ARTIFACT_KINDS)
            conn.execute(
                "INSERT INTO artifacts(project_id, revision, kind, path, metadata, created_at)"
                " SELECT project_id, ?, kind, path, metadata, ? FROM artifacts"
                f" WHERE project_id = ? AND revision = ? AND kind IN ({kind_marks}) ORDER BY id",
                (new_revision, created_at, project_id, revision, *RESTORE_CARRIED_ARTIFACT_KINDS),
            )
            carried = [
                row["name"]
                for row in conn.execute(
                    "SELECT name FROM states WHERE project_id = ? AND revision = ? ORDER BY name",
                    (project_id, new_revision),
                ).fetchall()
            ]
            return {
                "revision": new_revision,
                "restored_from": revision,
                "carried_states": carried,
                "project_id": project_id,
                "current_revision": new_revision,
            }

    def record_artifact(
        self,
        project_id: str,
        revision: int,
        kind: str,
        path: str,
        metadata: dict | None = None,
    ) -> dict:
        if not isinstance(kind, str) or not kind:
            raise StoreValidationError("kind must be a non-empty string")
        if not isinstance(path, str) or not path:
            raise StoreValidationError("path must be a non-empty string")
        metadata = metadata or {}
        _require_dict(metadata, "metadata")
        with self._transaction() as conn:
            self._revision_row(conn, project_id, revision)
            created_at = _now()
            cursor = conn.execute(
                "INSERT INTO artifacts(project_id, revision, kind, path, metadata, created_at)"
                " VALUES(?, ?, ?, ?, ?, ?)",
                (project_id, revision, kind, path, _json_dumps(metadata), created_at),
            )
            return {
                "id": cursor.lastrowid,
                "project_id": project_id,
                "revision": revision,
                "kind": kind,
                "path": path,
                "metadata": metadata,
                "created_at": created_at,
            }

    def record_check(
        self,
        project_id: str,
        revision: int,
        check_id: str,
        status: str,
        result: Any,
        dependencies: list[str] | None = None,
    ) -> dict:
        if not isinstance(check_id, str) or not check_id:
            raise StoreValidationError("check_id must be a non-empty string")
        if status not in CHECK_STATUSES:
            raise StoreValidationError(f"status must be one of {CHECK_STATUSES}")
        if dependencies is None:
            dependencies = []
        if not isinstance(dependencies, list):
            raise StoreValidationError("dependencies must be a list")
        dependencies = [dep for dep in dependencies if isinstance(dep, str)]
        with self._transaction() as conn:
            self._revision_row(conn, project_id, revision)
            now = _now()
            conn.execute(
                "INSERT INTO checks(project_id, revision, check_id, status, result, dependencies, invalidated, created_at, updated_at)"
                " VALUES(?, ?, ?, ?, ?, ?, 0, ?, ?)"
                " ON CONFLICT(project_id, revision, check_id)"
                " DO UPDATE SET status = excluded.status, result = excluded.result,"
                " dependencies = excluded.dependencies, invalidated = 0, updated_at = excluded.updated_at",
                (project_id, revision, check_id, status, _json_dumps(result), _json_dumps(dependencies), now, now),
            )
            return {
                "project_id": project_id,
                "revision": revision,
                "check_id": check_id,
                "status": status,
                "result": result,
                "dependencies": dependencies,
                "invalidated": False,
            }

    def checks(self, project_id: str, revision: int | None = None) -> list[dict]:
        with self._transaction() as conn:
            project = self._project(conn, project_id)
            if revision is None:
                revision = project["current_revision"]
            if revision is None:
                return []
            rows = conn.execute(
                "SELECT check_id, status, result, dependencies, invalidated, updated_at FROM checks"
                " WHERE project_id = ? AND revision = ? ORDER BY check_id",
                (project_id, revision),
            ).fetchall()
            return [
                {
                    "check_id": row["check_id"],
                    "status": row["status"],
                    "result": _json_loads(row["result"], None),
                    "dependencies": _json_loads(row["dependencies"], []),
                    "invalidated": bool(row["invalidated"]),
                    "updated_at": row["updated_at"],
                }
                for row in rows
            ]

    def record_state(self, project_id: str, revision: int, name: str, payload: Any) -> dict:
        if not isinstance(name, str) or not name:
            raise StoreValidationError("name must be a non-empty string")
        with self._transaction() as conn:
            self._revision_row(conn, project_id, revision)
            now = _now()
            conn.execute(
                "INSERT INTO states(project_id, revision, name, payload, created_at, updated_at)"
                " VALUES(?, ?, ?, ?, ?, ?)"
                " ON CONFLICT(project_id, revision, name)"
                " DO UPDATE SET payload = excluded.payload, updated_at = excluded.updated_at",
                (project_id, revision, name, _json_dumps(payload), now, now),
            )
            return {"project_id": project_id, "revision": revision, "name": name, "payload": payload}

    def states(self, project_id: str, revision: int | None = None) -> list[dict]:
        with self._transaction() as conn:
            project = self._project(conn, project_id)
            if revision is None:
                revision = project["current_revision"]
            if revision is None:
                return []
            rows = conn.execute(
                "SELECT name, payload FROM states WHERE project_id = ? AND revision = ? ORDER BY name",
                (project_id, revision),
            ).fetchall()
            return [
                {"name": row["name"], "payload": _json_loads(row["payload"], None)}
                for row in rows
            ]

    def record_event(
        self,
        project_id: str,
        kind: str,
        tool: str,
        revision: int | None = None,
        inputs: Any = None,
        status: str | None = None,
        coverage: Any = None,
        evidence: dict | None = None,
        decision: str | None = None,
        pair_of: int | None = None,
    ) -> dict:
        """Append one immutable trajectory event; the input hash makes replays comparable."""
        if not isinstance(kind, str) or not kind:
            raise StoreValidationError("kind must be a non-empty string")
        if not isinstance(tool, str) or not tool:
            raise StoreValidationError("tool must be a non-empty string")
        evidence = evidence or {}
        _require_dict(evidence, "evidence")
        input_hash = hashlib.sha256(_json_dumps(inputs).encode("utf-8")).hexdigest()[:16] if inputs is not None else ""
        with self._transaction() as conn:
            self._project(conn, project_id)
            if revision is not None:
                self._revision_row(conn, project_id, revision)
            created_at = _now()
            cursor = conn.execute(
                "INSERT INTO events(project_id, revision, kind, tool, input_hash, status, coverage, evidence, decision, pair_of, created_at)"
                " VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (project_id, revision, kind, tool, input_hash, status,
                 _json_dumps(coverage) if coverage is not None else None,
                 _json_dumps(evidence), decision, pair_of, created_at),
            )
            return {"id": cursor.lastrowid, "project_id": project_id, "revision": revision, "kind": kind,
                    "tool": tool, "input_hash": input_hash, "status": status, "decision": decision,
                    "pair_of": pair_of, "created_at": created_at}

    def events(self, project_id: str, revision: int | None = None, kind: str | None = None, limit: int = 200) -> list[dict]:
        """Trajectory events in append order, optionally filtered by revision or kind."""
        if not isinstance(limit, int) or limit < 1:
            limit = 200
        query = "SELECT * FROM events WHERE project_id = ?"
        params: list[Any] = [project_id]
        if revision is not None:
            query += " AND revision = ?"
            params.append(revision)
        if kind is not None:
            query += " AND kind = ?"
            params.append(kind)
        query += " ORDER BY id LIMIT ?"
        params.append(limit)
        with self._transaction() as conn:
            self._project(conn, project_id)
            rows = conn.execute(query, params).fetchall()
            return [
                {"id": row["id"], "revision": row["revision"], "kind": row["kind"], "tool": row["tool"],
                 "input_hash": row["input_hash"], "status": row["status"],
                 "coverage": _json_loads(row["coverage"], None), "evidence": _json_loads(row["evidence"], {}),
                 "decision": row["decision"], "pair_of": row["pair_of"], "created_at": row["created_at"]}
                for row in rows
            ]

    def put_task(self, project_id: str, task_id: str, payload: Any) -> dict:
        if not isinstance(task_id, str) or not task_id:
            raise StoreValidationError("task_id must be a non-empty string")
        with self._transaction() as conn:
            self._project(conn, project_id)
            now = _now()
            conn.execute(
                "INSERT INTO tasks(project_id, task_id, payload, created_at, updated_at)"
                " VALUES(?, ?, ?, ?, ?)"
                " ON CONFLICT(project_id, task_id)"
                " DO UPDATE SET payload = excluded.payload, updated_at = excluded.updated_at",
                (project_id, task_id, _json_dumps(payload), now, now),
            )
            return {"project_id": project_id, "task_id": task_id, "payload": payload}

    def tasks(self, project_id: str) -> list[dict]:
        with self._transaction() as conn:
            self._project(conn, project_id)
            rows = conn.execute(
                "SELECT task_id, payload, updated_at FROM tasks WHERE project_id = ? ORDER BY task_id",
                (project_id,),
            ).fetchall()
            return [
                {
                    "task_id": row["task_id"],
                    "payload": _json_loads(row["payload"], None),
                    "updated_at": row["updated_at"],
                }
                for row in rows
            ]
