"""Native build123d/OCP geometry backend.

Builds a scene by executing the agent-authored ``build()``, exports every
definition as STEP/STL plus a whole ``assembly.step``, writes a JSON-serializable
manifest, and re-imports real STEP geometry for measurement and rendering.
All measurements come from the actual native shapes (never from input
parameters), and motion comes from :mod:`mechharness.kinematics`.
"""

from __future__ import annotations

import hashlib
import io
import importlib.util
import json
import math
import sys
import types
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import __version__ as _PKG_VERSION
from . import kinematics
from .kinematics import KinematicsError, MissingReferenceError, evaluate, sample_motion

__all__ = [
    "build_scene",
    "load_shapes",
    "evaluate",
    "sample_motion",
    "measure_scene",
    "render_scene",
    "compute_cache_key",
]

_MEASURE_TYPES = ("bounds", "volume", "distance", "interference")


# ---------------------------------------------------------------------------
# Hashing / cache keys
# ---------------------------------------------------------------------------


def _hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _hash_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _ocp_version() -> str:
    try:
        import OCP  # type: ignore

        return str(getattr(OCP, "__version__", "unknown"))
    except Exception:  # pragma: no cover - environment dependent
        return "unknown"


def _build123d_version() -> str:
    try:
        import build123d  # type: ignore

        return str(getattr(build123d, "__version__", "unknown"))
    except Exception:  # pragma: no cover - environment dependent
        return "unknown"


def versions() -> Dict[str, str]:
    """Return the version vector used in cache keys and manifest metadata."""
    return {
        "mechharness": _PKG_VERSION,
        "build123d": _build123d_version(),
        "ocp": _ocp_version(),
        "schema": kinematics.MANIFEST_SCHEMA,
    }


def compute_cache_key(
    source_hash: str,
    versions: Dict[str, str],
    dependencies: Optional[str] = None,
) -> str:
    payload: Dict[str, Any] = {"source_hash": source_hash, "versions": versions}
    if dependencies is not None:
        payload["dependencies"] = dependencies
    return _hash_bytes(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    )


# ---------------------------------------------------------------------------
# Source loading
# ---------------------------------------------------------------------------


def _local_python_files(source_path: Path) -> List[Path]:
    """Local ``.py`` files under the scene source's parent directory.

    Bounded by design: only the project directory (never site-packages or the
    harness package) is fingerprinted, so a helper module the scene imports is
    part of the cache key but installed libraries are not re-hashed.
    """
    root = source_path.parent
    files: List[Path] = []
    for path in sorted(root.rglob("*.py")):
        if set(path.relative_to(root).parts) & {"__pycache__", ".mechanical", ".git", ".venv", "venv", "site-packages"}:
            continue
        files.append(path)
    return files


def _source_dependency_fingerprint(
    source_path: Path,
    library_files: Optional[Any] = None,
) -> Tuple[str, List[str], List[Dict[str, str]]]:
    """Hash the local Python dependency tree plus any used library files."""
    hashes: Dict[str, str] = {}
    rel_paths: List[str] = []
    for path in _local_python_files(source_path):
        rel = path.relative_to(source_path.parent).as_posix()
        hashes[rel] = _hash_file(path)
        rel_paths.append(rel)

    lib_entries: List[Dict[str, str]] = []
    if library_files:
        deduped: Dict[str, Dict[str, str]] = {}
        for item in library_files:
            resolved = Path(item["path"]).resolve()
            deduped[str(resolved)] = {
                "entry_id": str(item.get("entry_id", "")),
                "relative": str(item["relative"]),
                "path": str(resolved),
            }
        for key in sorted(deduped, key=lambda k: (deduped[k]["relative"], k)):
            item = deduped[key]
            sha = _hash_file(Path(item["path"]))
            hashes[f"_library:{item['relative']}|{item['path']}"] = sha
            lib_entries.append({**item, "sha256": sha})

    fingerprint = _hash_bytes(
        json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode("utf-8")
    )
    return fingerprint, rel_paths, lib_entries


def _purge_local_modules(source_path: Path, module_name: str) -> None:
    """Remove previously imported modules that belong to the scene project.

    The top-level scene module is freshly compiled under a unique name, but
    ``import helper`` caches ``helper`` in ``sys.modules``.  Without this purge
    a rewritten helper (or dataclass module) would be silently reused, and a
    same-named module from an earlier project directory would also shadow the
    fresh import.  Purge by both module name and ``__file__`` location.
    """
    source_dir = source_path.parent.resolve()
    local_names: set[str] = set()
    for path in _local_python_files(source_path):
        parts = list(path.relative_to(source_path.parent).with_suffix("").parts)
        if parts and parts[-1] == "__init__":
            parts = parts[:-1]
        if parts:
            local_names.add(".".join(parts))

    for name, module in list(sys.modules.items()):
        if name == module_name or name == "__main__":
            continue
        if name == "mechharness" or name.startswith("mechharness."):
            continue
        if name in local_names:
            sys.modules.pop(name, None)
            continue
        module_file = getattr(module, "__file__", None)
        if not module_file:
            continue
        try:
            if Path(module_file).resolve().is_relative_to(source_dir):
                sys.modules.pop(name, None)
        except (OSError, ValueError):
            continue


def _load_source(source_path: Path) -> Dict[str, Any]:
    """Execute an agent-authored source file and call its ``build()``.

    The file is read and compiled directly (no importlib bytecode cache) so a
    rewritten source is always executed freshly.  The source directory stays on
    ``sys.path`` through the ``build()`` call (helper imports inside ``build()``
    resolve), local modules are purged first so changed dependencies re-import,
    and the scene module is registered in ``sys.modules`` for dataclasses.
    """
    if not source_path.is_file():
        raise FileNotFoundError(f"source file not found: {source_path}")

    module_name = f"_mechharness_scene_{hashlib.sha256(str(source_path).encode()).hexdigest()[:16]}"
    _purge_local_modules(source_path, module_name)
    # Python's timestamp/size pyc validation can miss a same-length helper edit
    # within one second. Only remove generated caches for these local sources.
    for local_file in _local_python_files(source_path):
        cached = Path(importlib.util.cache_from_source(str(local_file)))
        if cached.is_relative_to(source_path.parent):
            cached.unlink(missing_ok=True)

    source_dir = str(source_path.parent)
    added = source_dir not in sys.path
    if added:
        sys.path.insert(0, source_dir)

    module = types.ModuleType(module_name)
    module.__file__ = str(source_path)
    sys.modules[module_name] = module
    try:
        source_code = source_path.read_text(encoding="utf-8")
        code = compile(source_code, str(source_path), "exec")
        exec(code, module.__dict__)

        build = getattr(module, "build", None)
        if not callable(build):
            raise KinematicsError(f"scene source {source_path} must define callable build()")
        scene = build()
        if not isinstance(scene, dict):
            raise KinematicsError(f"build() must return a dict, got {type(scene).__name__}")
        kinematics.validate_scene(scene)
        from . import modes as _modes

        _modes.validate_modes(scene)
        return scene
    finally:
        sys.modules.pop(module_name, None)
        if added:
            try:
                sys.path.remove(source_dir)
            except ValueError:
                pass


# ---------------------------------------------------------------------------
# Native shape helpers
# ---------------------------------------------------------------------------


def _export_shape(shape: Any, step_path: Path, stl_path: Path) -> None:
    """Export a build123d shape to STEP and STL on disk."""
    import build123d  # type: ignore

    build123d.export_step(shape, str(step_path))
    build123d.export_stl(shape, str(stl_path))


def _shape_volume(shape: Any) -> float:
    try:
        return float(shape.volume)
    except Exception:
        from OCP.GProp import GProp_GProps  # type: ignore
        from OCP.BRepGProp import BRepGProp  # type: ignore

        props = GProp_GProps()
        BRepGProp.VolumeProperties_s(shape.wrapped, props)
        return float(props.Mass())


def _shape_bounds(shape: Any) -> Dict[str, List[float]]:
    bb = shape.bounding_box()
    lo = bb.min
    hi = bb.max

    def _xyz(v: Any) -> List[float]:
        if hasattr(v, "X"):
            return [float(v.X), float(v.Y), float(v.Z)]
        return [float(v[0]), float(v[1]), float(v[2])]

    lo_v = _xyz(lo)
    hi_v = _xyz(hi)
    return {
        "min": lo_v,
        "max": hi_v,
        "size": [hi_v[0] - lo_v[0], hi_v[1] - lo_v[1], hi_v[2] - lo_v[2]],
    }


def _shape_geometry_hash(shape: Any) -> str:
    """Return a deterministic fingerprint of the native shape itself.

    STEP/STL exporters embed timestamps and paths in their headers, so hashing
    those bytes reports a false geometry change when the same shape is rebuilt
    elsewhere or later.  The OCCT BREP serialisation depends only on the actual
    topology/geometry of the shape and is stable for identical dimensions.
    """
    from OCP.BRepTools import BRepTools  # type: ignore

    wrapped = getattr(shape, "wrapped", shape)
    buffer = io.BytesIO()
    BRepTools.Write_s(wrapped, buffer)
    return _hash_bytes(buffer.getvalue())


def _to_gp_trsf(matrix: List[List[float]]) -> Any:
    from OCP.gp import gp_Trsf  # type: ignore

    trsf = gp_Trsf()
    trsf.SetValues(
        matrix[0][0], matrix[0][1], matrix[0][2], matrix[0][3],
        matrix[1][0], matrix[1][1], matrix[1][2], matrix[1][3],
        matrix[2][0], matrix[2][1], matrix[2][2], matrix[2][3],
    )
    return trsf


def transform_shape(shape: Any, matrix: List[List[float]]) -> Any:
    """Return a copy of ``shape`` posed by a 4x4 world matrix."""
    trsf = _to_gp_trsf(matrix)
    try:
        from build123d import Location  # type: ignore

        return shape.moved(Location(trsf))
    except Exception:
        from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform  # type: ignore

        result = BRepBuilderAPI_Transform(shape.wrapped, trsf).Shape()
        try:
            from build123d import Shape  # type: ignore

            return Shape.cast(result, label=getattr(shape, "label", ""))
        except Exception:
            return shape.__class__(result)


def _distance(a: Any, b: Any) -> float:
    try:
        return float(a.distance_to(b))
    except Exception:
        from OCP.BRepExtrema import BRepExtrema_DistShapeShape  # type: ignore

        dss = BRepExtrema_DistShapeShape()
        dss.LoadS1(a.wrapped)
        dss.LoadS2(b.wrapped)
        dss.Perform()
        if not dss.IsDone():
            raise KinematicsError("distance computation did not complete")
        return float(dss.Value())


class BooleanFailure(RuntimeError):
    """An OpenCascade boolean did not give a usable result. Never read this as zero overlap."""


def _occ_common_volume(a: Any, b: Any) -> float:
    """Common volume through OpenCascade directly, single-threaded, with a checked result.

    OpenCascade booleans fail now and then under load: Build raises, reports errors, or returns a null
    shape while IsDone() is true. A null shape has zero mass, so reading it as a volume turns "could not
    compute" into "no interference". Each attempt is therefore checked; if none succeeds the caller gets
    BooleanFailure.
    """
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common  # type: ignore
    from OCP.BRepGProp import BRepGProp  # type: ignore
    from OCP.GProp import GProp_GProps  # type: ignore
    try:
        from OCP.TopTools import TopTools_ListOfShape  # type: ignore
    except ImportError:  # newer OCP builds renamed the collection
        from OCP.collections import List_TopoDS_Shape as TopTools_ListOfShape  # type: ignore

    last = "no attempt made"
    for fuzzy in (0.0, 1e-6, 1e-5):
        operation = BRepAlgoAPI_Common()
        arguments, tools = TopTools_ListOfShape(), TopTools_ListOfShape()
        arguments.Append(a.wrapped)
        tools.Append(b.wrapped)
        operation.SetArguments(arguments)
        operation.SetTools(tools)
        operation.SetRunParallel(False)
        if fuzzy:
            operation.SetFuzzyValue(fuzzy)
        try:
            operation.Build()
        except Exception as exc:  # OpenCascade raises several unrelated types here
            last = f"Build raised {exc!r}"
            continue
        has_errors = getattr(operation, "HasErrors", None)       # not exposed by every OCP build
        if not operation.IsDone() or (has_errors is not None and has_errors()):
            last = "boolean reported errors"
            continue
        common = operation.Shape()
        if common is None or common.IsNull():
            last = "boolean returned a null shape"
            continue
        props = GProp_GProps()
        BRepGProp.VolumeProperties_s(common, props)
        volume = float(props.Mass())
        if not math.isfinite(volume):
            last = "common volume is not finite"
            continue
        return max(volume, 0.0)
    raise BooleanFailure(f"interference boolean failed: {last}")


def _intersection_volume(a: Any, b: Any) -> float:
    try:
        common = a.intersect(b)
        if common is None or getattr(common, "is_empty", False):
            return 0.0
        return _shape_volume(common)
    except Exception:
        return _occ_common_volume(a, b)


def _make_compound(shapes: List[Any]) -> Any:
    from build123d import Compound  # type: ignore

    try:
        return Compound(children=shapes)
    except TypeError:
        try:
            return Compound(shapes)
        except TypeError:
            return Compound.make_compound(shapes)


# ---------------------------------------------------------------------------
# build_scene
# ---------------------------------------------------------------------------


def _artifacts_valid(manifest: Dict[str, Any]) -> bool:
    """Verify referenced artifacts exist *and* their bytes match stored SHAs.

    Existence alone is not enough: a truncated or tampered STEP/STL would
    otherwise be silently served from cache.  Hashes are stored next to each
    artifact path (``step_sha256``/``stl_sha256``/``assembly_step_sha256``).
    """
    for definition in manifest.get("definitions", []):
        for key in ("step", "stl"):
            path = definition.get(key)
            expected = definition.get(f"{key}_sha256")
            if not path or not expected:
                return False
            try:
                if _hash_file(Path(path)) != expected:
                    return False
            except OSError:
                return False

    metadata = manifest.get("metadata", {})
    assembly = metadata.get("assembly_step")
    expected = metadata.get("assembly_step_sha256")
    if assembly:
        if not expected:
            return False
        try:
            if _hash_file(Path(assembly)) != expected:
                return False
        except OSError:
            return False
    return True


def _static_transforms(scene: Dict[str, Any]) -> Dict[str, List[List[float]]]:
    """World transforms with every joint at its zero position (for assembly export)."""
    idx = kinematics.validate_scene(scene)
    zero = {jid: 0.0 for jid in idx["joints"]}
    return kinematics.compute_instance_transforms(
        idx["instances"], idx["joints"], idx["incoming_joint"], zero
    )


def build_scene(source_path: Any, output_dir: Any) -> Dict[str, Any]:
    """Execute ``build()``, export geometry and return the canonical manifest.

    Both arguments become absolute paths.  A previously written manifest is
    reused only when its ``cache_key`` matches the current source hash, local
    Python dependency fingerprint and build123d/OCP versions *and* every
    referenced artifact still exists with matching bytes; otherwise the scene
    is rebuilt and overwritten (never a silent stale return).
    """
    source_path = Path(source_path).resolve()
    output_dir = Path(output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    source_hash = _hash_file(source_path)
    version_info = versions()
    manifest_path = output_dir / "manifest.json"

    if manifest_path.is_file():
        try:
            existing = json.loads(manifest_path.read_text(encoding="utf-8"))
            existing_lib = existing.get("metadata", {}).get("source", {}).get("library_files") or []
            if all(Path(item["path"]).is_file() for item in existing_lib):
                dep_hash, _, _ = _source_dependency_fingerprint(source_path, existing_lib)
                cache_key = compute_cache_key(source_hash, version_info, dep_hash)
                if existing.get("metadata", {}).get("cache_key") == cache_key and _artifacts_valid(
                    existing
                ):
                    return existing
        except Exception:
            # Corrupt or incompatible manifest: rebuild, do not return stale files.
            pass

    from . import mechanism_library as _mechlib

    with _mechlib.track_library_files() as used_library_files:
        scene = _load_source(source_path)
    dependency_hash, local_files, library_entries = _source_dependency_fingerprint(
        source_path, used_library_files.values()
    )
    cache_key = compute_cache_key(source_hash, version_info, dependency_hash)
    manifest = _build_manifest(
        scene,
        source_path,
        output_dir,
        source_hash,
        dependency_hash,
        local_files,
        version_info,
        cache_key,
        library_entries,
    )
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return manifest


def _build_manifest(
    scene: Dict[str, Any],
    source_path: Path,
    output_dir: Path,
    source_hash: str,
    dependency_hash: str,
    local_files: List[str],
    version_info: Dict[str, str],
    cache_key: str,
    library_files: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, Any]:
    definitions_dir = output_dir / "definitions"
    definitions_dir.mkdir(parents=True, exist_ok=True)

    definitions: List[Dict[str, Any]] = []
    for definition in scene.get("definitions", []):
        did = definition["id"]
        shape = definition["shape"]
        step_path = definitions_dir / f"{did}.step"
        stl_path = definitions_dir / f"{did}.stl"
        _export_shape(shape, step_path, stl_path)

        entry = {key: value for key, value in definition.items() if key != "shape"}
        entry["properties"] = {
            "volume": _shape_volume(shape),
            "bounds": _shape_bounds(shape),
            "geometry_hash": _shape_geometry_hash(shape),
        }
        entry["step"] = str(step_path)
        entry["stl"] = str(stl_path)
        entry["step_sha256"] = _hash_file(step_path)
        entry["stl_sha256"] = _hash_file(stl_path)
        definitions.append(entry)

    assembly_path = output_dir / "assembly.step"
    transforms = _static_transforms(scene)
    posed = []
    instance_map = {inst["id"]: inst for inst in scene.get("instances", [])}
    native_shapes = {definition["id"]: definition["shape"] for definition in scene.get("definitions", [])}
    for inst_id, inst in instance_map.items():
        shape = native_shapes[inst["definition_id"]]
        posed.append(transform_shape(shape, transforms[inst_id]))
    if posed:
        import build123d  # type: ignore

        assembly = _make_compound(posed)
        build123d.export_step(assembly, str(assembly_path))
        assembly_step = str(assembly_path)
        assembly_step_sha256 = _hash_file(assembly_path)
    else:
        assembly_step = None
        assembly_step_sha256 = None

    source_meta: Dict[str, Any] = {
        "path": str(source_path),
        "hash": source_hash,
        "dependencies_hash": dependency_hash,
        "local_files": local_files,
    }
    if library_files:
        source_meta["library_files"] = library_files

    return {
        "schema": kinematics.MANIFEST_SCHEMA,
        "metadata": {
            "backend": "build123d",
            "version": version_info,
            "source": source_meta,
            "cache_key": cache_key,
            "assembly_step": assembly_step,
            "assembly_step_sha256": assembly_step_sha256,
            "created": datetime.now(timezone.utc).isoformat(),
        },
        "definitions": definitions,
        "instances": scene.get("instances", []),
        "relations": scene.get("relations", []),
        "drivers": scene.get("drivers", {}),
        "states": scene.get("states", {}),
        **{key: scene[key] for key in ("mates", "modes", "transitions") if key in scene},
    }


# ---------------------------------------------------------------------------
# load_shapes / measure / render
# ---------------------------------------------------------------------------


def load_shapes(manifest: Dict[str, Any]) -> Dict[str, Any]:
    """Re-import every definition from its STEP file, keyed by definition id."""
    import build123d  # type: ignore

    shapes: Dict[str, Any] = {}
    for definition in manifest.get("definitions", []):
        step = definition.get("step")
        if not step or not Path(step).is_file():
            raise FileNotFoundError(
                f"definition {definition.get('id')!r} has no readable STEP file: {step!r}"
            )
        shapes[definition["id"]] = build123d.import_step(str(step))
    return shapes


def _resolve_part(ref: str, instances: Dict[str, Any], definitions: Dict[str, Any]) -> str:
    if ref in instances:
        return ref
    if ref in definitions:
        matches = [iid for iid, inst in instances.items() if inst.get("definition_id") == ref]
        if len(matches) == 1:
            return matches[0]
        if not matches:
            raise MissingReferenceError(f"no instance uses definition {ref!r}")
        raise MissingReferenceError(
            f"definition {ref!r} is used by multiple instances {matches}; reference an instance id"
        )
    raise MissingReferenceError(f"unknown instance/definition reference {ref!r}")


def measure_scene(
    manifest: Dict[str, Any], query: Dict[str, Any], drivers: Optional[Dict[str, float]] = None
) -> Dict[str, Any]:
    """Measure actual posed geometry.

    ``query["type"]`` is one of ``bounds``, ``volume``, ``distance`` or
    ``interference``.  ``distance``/``interference`` need ``a``/``b`` instance
    (or unambiguous definition) references and use the actual transformed shapes.
    """
    if not isinstance(query, dict):
        raise KinematicsError("measure query must be a dict")
    qtype = query.get("type")
    if qtype not in _MEASURE_TYPES:
        raise KinematicsError(f"unsupported measure type {qtype!r}; expected one of {_MEASURE_TYPES}")

    idx = kinematics.validate_scene(manifest)
    instances = idx["instances"]
    definitions = idx["definitions"]
    evaluated = evaluate(manifest, drivers)
    transforms = evaluated["transforms"]
    shapes = load_shapes(manifest)
    issues = list(evaluated["issues"])

    def world_shape(iid: str) -> Any:
        return transform_shape(shapes[instances[iid]["definition_id"]], transforms[iid])

    if qtype == "bounds":
        ref = query.get("part")
        if ref is None:
            bounds = None
            for iid in instances:
                bb = _shape_bounds(world_shape(iid))
                lo, hi = bb["min"], bb["max"]
                if bounds is None:
                    bounds = {"min": list(lo), "max": list(hi)}
                else:
                    bounds["min"] = [
                        min(bounds["min"][k], lo[k]) for k in range(3)
                    ]
                    bounds["max"] = [
                        max(bounds["max"][k], hi[k]) for k in range(3)
                    ]
            if bounds is None:
                bounds = {"min": [0.0, 0.0, 0.0], "max": [0.0, 0.0, 0.0]}
            bounds["size"] = [
                bounds["max"][k] - bounds["min"][k] for k in range(3)
            ]
            return {"type": "bounds", "status": "ok", "part": None, "bounds": bounds, "issues": issues}

        iid = _resolve_part(ref, instances, definitions)
        bounds = _shape_bounds(world_shape(iid))
        return {"type": "bounds", "status": "ok", "part": iid, "bounds": bounds, "issues": issues}

    if qtype == "volume":
        ref = query.get("part")
        if ref is None:
            per_part = {}
            for iid in instances:
                per_part[iid] = _shape_volume(world_shape(iid))
            total = float(sum(per_part.values()))
            return {
                "type": "volume",
                "status": "ok",
                "part": None,
                "volume": total,
                "per_part": per_part,
                "issues": issues,
            }
        iid = _resolve_part(ref, instances, definitions)
        volume = _shape_volume(world_shape(iid))
        return {"type": "volume", "status": "ok", "part": iid, "volume": volume, "issues": issues}

    # distance / interference require two parts
    a_ref = query.get("a")
    b_ref = query.get("b")
    if not a_ref or not b_ref:
        raise KinematicsError(f"measure type {qtype!r} requires 'a' and 'b' references")
    a_iid = _resolve_part(a_ref, instances, definitions)
    b_iid = _resolve_part(b_ref, instances, definitions)
    shape_a = world_shape(a_iid)
    shape_b = world_shape(b_iid)
    distance = _distance(shape_a, shape_b)

    if qtype == "distance":
        return {
            "type": "distance",
            "status": "ok",
            "a": a_iid,
            "b": b_iid,
            "distance": distance,
            "issues": issues,
        }

    volume = _intersection_volume(shape_a, shape_b)
    tolerance = 1e-6
    if volume > tolerance:
        status = "interfering"
    elif distance < tolerance:
        status = "touching"
    else:
        status = "clear"
    return {
        "type": "interference",
        "status": status,
        "a": a_iid,
        "b": b_iid,
        "intersection_volume": volume,
        "distance": distance,
        "issues": issues,
    }


def render_scene(
    manifest: Dict[str, Any],
    output_path: Any,
    drivers: Optional[Dict[str, float]] = None,
    view: Any = "iso",
    highlight: Any = None,
) -> Dict[str, Any]:
    """Render the transformed native tessellation to a headless PNG.

    Delegates to :mod:`mechharness.render` (real geometry, matplotlib Agg).
    """
    from . import render as _render

    return _render.render_scene(
        manifest, output_path, drivers=drivers, view=view, highlight=highlight
    )
