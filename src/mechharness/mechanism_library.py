"""Catalog lookup and verification for reusable mechanical examples."""

from __future__ import annotations

import contextlib
import hashlib
import inspect
import json
import math
import sys
import threading
from importlib.util import module_from_spec, spec_from_file_location
from numbers import Real
from pathlib import Path
from tempfile import TemporaryDirectory


LIBRARY_PATH = Path(__file__).resolve().parents[2] / "methods" / "mechanism-library"
SCHEMA = "mechharness.mechanism_library/v1"
TIERS = {"reference", "inspected_asset", "native_template"}
_TRACKER_LOCAL = threading.local()


@contextlib.contextmanager
def track_library_files():
    """Track native library entry/checks files loaded via instantiate() in this thread."""
    used: dict[str, dict[str, str]] = {}
    stack = getattr(_TRACKER_LOCAL, "stack", None)
    if stack is None:
        stack = []
        _TRACKER_LOCAL.stack = stack
    stack.append(used)
    try:
        yield used
    finally:
        stack.pop()


def _record_library_file(entry_id: str, relative: str, resolved: Path) -> None:
    stack = getattr(_TRACKER_LOCAL, "stack", None)
    if not stack:
        return
    record = {
        "entry_id": entry_id,
        "relative": Path(relative).as_posix(),
        "path": str(resolved),
    }
    key = record["path"]
    for bucket in stack:
        bucket[key] = record


def _load_module(path: Path):
    """Execute a library recipe under a path-unique module name.

    Recipes from different entries share file names (``entry.py``,
    ``checks.py``); a plain import or ``sys.path`` entry lets one shadow the
    other. The module is registered only while it executes.
    """
    name = "_mechlib_" + hashlib.sha256(str(path).encode("utf-8")).hexdigest()[:16]
    spec = spec_from_file_location(name, path)
    module = module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    finally:
        sys.modules.pop(name, None)
    return module


def _worst(statuses) -> str:
    statuses = list(statuses)
    return next((status for status in ("error", "fail", "not_checked") if status in statuses), "pass")


def _read_catalog(directory: Path) -> dict:
    with (directory / "catalog.json").open(encoding="utf-8") as stream:
        catalog = json.load(stream)
    if catalog.get("schema") != SCHEMA:
        raise ValueError(f"Unsupported mechanism library schema in {directory}")
    return catalog


def _asset_path(directory: Path, name: str) -> Path:
    relative = Path(name)
    asset = (directory / relative).resolve()
    if relative.is_absolute() or not asset.is_relative_to(directory) or not asset.is_file():
        raise ValueError(f"Invalid local mechanism asset path: {name}")
    return asset


def _inspect_lm8uu(step_path: Path) -> dict:
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cylinder
    from OCP.TopAbs import TopAbs_REVERSED
    from build123d import import_step

    shape = import_step(step_path)
    extent = tuple(shape.bounding_box().size)
    solids = shape.solids()
    bores = []
    for face in shape.faces():
        surface = BRepAdaptor_Surface(face.wrapped)
        if surface.GetType() != GeomAbs_Cylinder or face.wrapped.Orientation() != TopAbs_REVERSED:
            continue
        cylinder = surface.Cylinder()
        if abs(cylinder.Radius() - 4) < 1e-3:
            bores.append({
                "diameter_mm": 2 * cylinder.Radius(),
                "axis": cylinder.Axis().Direction().Coord(),
                "axial_length_mm": surface.LastVParameter() - surface.FirstVParameter(),
            })
    checks = {
        "valid_brep": shape.is_valid,
        "solid_count": len(solids) == 1,
        "envelope": all(abs(measured - expected) < 1e-3 for measured, expected in zip(extent, (15, 15, 24))),
        "nominal_8_mm_bore_along_z": any(abs(bore["axis"][2]) > 1 - 1e-6 for bore in bores),
    }
    return {
        "status": "pass" if all(checks.values()) else "fail",
        "checks": checks,
        "solid_count": len(solids),
        "extent_mm": extent,
        "volume_mm3": round(shape.volume, 6),
        "nominal_bore_faces": bores,
        "coverage": "STEP geometry measured in source coordinates",
    }


def _verify_native(entry: dict, directory: Path, spec: dict) -> dict:
    """Generic verification runner for native entries using checks.py."""
    identifier = entry["id"]
    checks_mod = _load_module(_asset_path(directory, entry["files"]["checks"]))
    cases_spec = checks_mod.CASES
    if not isinstance(cases_spec, dict) or not cases_spec:
        raise ValueError(f"Native entry {identifier!r} checks.py must define non-empty CASES")
    all_names = tuple(cases_spec.keys())
    bad_names = tuple(name for name, cfg in cases_spec.items() if cfg.get("expected") == "fail")
    case = spec.get("case", "all")
    if case == "all":
        selected = all_names
    elif case == "bad":
        selected = bad_names
    elif case in cases_spec:
        selected = (case,)
    else:
        raise ValueError(f"case must be one of {('all', 'bad', *all_names)}")

    keep_evidence = bool(spec.get("output_dir"))
    render = bool(spec.get("render", False))
    if render and not keep_evidence:
        raise ValueError("render requires output_dir")

    sig = inspect.signature(checks_mod.run)
    run_kwargs = {}
    if "render" in sig.parameters:
        run_kwargs["render"] = render
    if "keep_evidence" in sig.parameters:
        run_kwargs["keep_evidence"] = keep_evidence

    with TemporaryDirectory(prefix="mechharness-library-") as scratch:
        output = Path(spec.get("output_dir") or scratch).resolve() / identifier
        output.mkdir(parents=True, exist_ok=True)
        results = {}
        case_matches = {}
        negatives = {}
        for name in selected:
            declared = cases_spec[name]
            row = checks_mod.run(name, output / name, **run_kwargs)
            expected_status = declared.get("expected", "pass")
            expected_reason = declared.get("reason")
            if expected_status == "pass":
                matched = row["status"] == "pass"
            else:
                observed_reason = row.get("reason") or ""
                reason_ok = (not expected_reason) or (expected_reason in observed_reason)
                neg = row.get("negative_control")
                sole_ok = True if neg is None else (
                    bool(neg.get("matched")) and bool(neg.get("other_checks_pass", True))
                )
                matched = row["status"] == expected_status and reason_ok and sole_ok
                if neg is not None:
                    negatives[name] = neg
            results[name] = {**row, "matches_expected": matched}
            case_matches[name] = matched

        overall_matched = all(case_matches.values())
        status = ("pass" if overall_matched else "fail") if case == "all" else _worst(
            r["status"] for r in results.values()
        )
        expected_map = {
            name: (cases_spec[name] if cases_spec[name].get("expected") == "fail" else "pass")
            for name in results
        }
        coverage = getattr(checks_mod, "COVERAGE", None) or {
            name: row.get("coverage") for name, row in results.items()
        }
        verification_path = output / "verification.json"
        payload = {
            "id": identifier,
            "ok": status != "error",
            "status": status,
            "expected": expected_map,
            "matches_expected": overall_matched,
            "cases": results,
            "negative_controls": negatives,
            "coverage": coverage,
            "evidence_path": str(verification_path) if keep_evidence else None,
        }
        if keep_evidence:
            verification_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return payload


def _verify(entry: dict, directory: Path, spec: dict) -> dict:
    identifier = entry["id"]
    if entry["tier"] == "reference":
        return {"id": identifier, "status": "not_checked", "reason": "Entry is a linked reference."}
    if identifier == "freecad.lm8uu":
        path = _asset_path(directory, entry["files"]["step"])
        return {"id": identifier, **_inspect_lm8uu(path)}
    if entry["tier"] in ("native", "native_template"):
        if "checks" not in entry.get("files", {}):
            return {"id": identifier, "status": "not_checked", "reason": "Native entry has no checks.py."}
        return _verify_native(entry, directory, spec)
    return {"id": identifier, "status": "not_checked", "reason": "No verification adapter for this entry."}


def action(action: str, spec: dict | None = None) -> dict:
    """Search, fetch and verify entries in the repository-relative catalog."""
    spec = spec or {}
    directory = Path(spec.get("library_path") or LIBRARY_PATH).resolve()
    catalog = _read_catalog(directory)
    entries = catalog["entries"]
    if action == "search":
        term = spec.get("query", "").casefold().strip()
        tier = spec.get("tier")
        if tier is not None and tier not in TIERS:
            raise ValueError(f"Unknown mechanism library tier: {tier}")
        use_query = term in {tag.casefold() for tag in catalog.get("use_tags", ())}
        hits = []
        for entry in entries:
            if tier is not None and entry["tier"] != tier:
                continue
            uses = entry.get("uses", [])
            searchable = " ".join((entry["id"], entry["title"], entry["summary"], *entry["tags"], *uses))
            matches = term in {tag.casefold() for tag in uses} if use_query else term in searchable.casefold()
            if matches:
                hit = {key: entry[key] for key in ("id", "title", "tier", "tags", "summary")}
                if "uses" in entry:
                    hit["uses"] = uses
                hits.append(hit)
        return {"status": "pass", "entries": hits, "count": len(hits)}
    if action not in ("get", "verify"):
        raise ValueError(f"Unknown mechanism library action: {action}")
    identifier = spec.get("id")
    entry = next((entry for entry in entries if entry["id"] == identifier), None)
    if entry is None:
        raise ValueError(f"Unknown mechanism library id: {identifier}")
    if action == "get":
        return {"status": "pass", "entry": entry}
    return _verify(entry, directory, spec)


def _vec3_finite(value, what: str) -> list[float]:
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise ValueError(f"{what} must be a 3-element sequence, got {value!r}")
    out = []
    for item in value:
        if isinstance(item, bool) or not isinstance(item, Real) or not math.isfinite(float(item)):
            raise ValueError(f"{what} must contain finite numbers, got {value!r}")
        out.append(float(item))
    return out


def _unit_vec(v: list[float], what: str) -> list[float]:
    norm = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if norm < 1e-12:
        raise ValueError(f"{what} must be non-zero")
    return [v[0] / norm, v[1] / norm, v[2] / norm]


def _frame_matrix(position, axis, ref=None) -> list[list[float]]:
    """Build a right-handed 4x4 frame with local +Z along axis and +X along ref."""
    from . import kinematics as K

    pos = _vec3_finite(position, "port position")
    z = _unit_vec(_vec3_finite(axis, "port axis"), "port axis")
    if ref is None:
        x, y, z = K._orthonormal(z)
    else:
        r = _vec3_finite(ref, "port ref")
        dot = r[0] * z[0] + r[1] * z[1] + r[2] * z[2]
        proj = [r[0] - dot * z[0], r[1] - dot * z[1], r[2] - dot * z[2]]
        if math.sqrt(proj[0] * proj[0] + proj[1] * proj[1] + proj[2] * proj[2]) < 1e-6:
            raise ValueError("port ref must not be parallel to axis")
        x = _unit_vec(proj, "port ref")
        y = [
            z[1] * x[2] - z[2] * x[1],
            z[2] * x[0] - z[0] * x[2],
            z[0] * x[1] - z[1] * x[0],
        ]
    return [
        [x[0], y[0], z[0], pos[0]],
        [x[1], y[1], z[1], pos[1]],
        [x[2], y[2], z[2], pos[2]],
        [0.0, 0.0, 0.0, 1.0],
    ]


def _rigid_inv(m: list[list[float]]) -> list[list[float]]:
    """Exact inverse of a 4x4 rigid transform matrix."""
    rt = [
        [m[0][0], m[1][0], m[2][0]],
        [m[0][1], m[1][1], m[2][1]],
        [m[0][2], m[1][2], m[2][2]],
    ]
    t = [m[0][3], m[1][3], m[2][3]]
    inv_t = [-(rt[i][0] * t[0] + rt[i][1] * t[1] + rt[i][2] * t[2]) for i in range(3)]
    return [
        [rt[0][0], rt[0][1], rt[0][2], inv_t[0]],
        [rt[1][0], rt[1][1], rt[1][2], inv_t[1]],
        [rt[2][0], rt[2][1], rt[2][2], inv_t[2]],
        [0.0, 0.0, 0.0, 1.0],
    ]


def _validate_params(entry_id: str, schema: dict, params: dict) -> dict:
    unknown = set(params) - set(schema)
    if unknown:
        raise ValueError(f"Unknown parameter(s) {sorted(unknown)} for {entry_id}; expected {sorted(schema)}")
    validated = {}
    for name, value in params.items():
        spec = schema[name]
        lo, hi = spec["range"]
        if isinstance(spec.get("default"), bool) or spec.get("unit") == "bool":
            if not (isinstance(value, bool) or (isinstance(value, int) and value in (0, 1))):
                raise ValueError(f"Parameter {name!r}={value!r} must be a boolean for {entry_id}")
            validated[name] = bool(value)
        else:
            if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(float(value)):
                raise ValueError(f"Parameter {name!r}={value!r} must be a finite number for {entry_id}")
            num = float(value)
            if not (float(lo) <= num <= float(hi)):
                raise ValueError(
                    f"Parameter {name!r}={value!r} is out of range [{lo}, {hi}] for {entry_id}"
                )
            validated[name] = num
    return validated


def instantiate(
    entry_id: str,
    prefix: str = "",
    params: dict | None = None,
    at_port: dict | None = None,
    *,
    library_path: str | Path | None = None,
) -> dict:
    """Instantiate a native library mechanism with an id prefix and optional port placement."""
    from . import kinematics as K

    directory = Path(library_path or LIBRARY_PATH).resolve()
    catalog = _read_catalog(directory)
    entry = next((item for item in catalog["entries"] if item["id"] == entry_id), None)
    if entry is None:
        raise ValueError(f"Unknown mechanism library id: {entry_id}")
    files = entry.get("files") or {}
    if "entry" not in files:
        raise ValueError(f"Mechanism library entry {entry_id!r} has no entry.py")

    entry_path = _asset_path(directory, files["entry"])
    _record_library_file(entry_id, files["entry"], entry_path)
    if "checks" in files:
        checks_path = _asset_path(directory, files["checks"])
        _record_library_file(entry_id, files["checks"], checks_path)

    mod = _load_module(entry_path)
    schema = getattr(mod, "PARAMS", {})
    validated = _validate_params(entry_id, schema, dict(params or {}))
    fragment = mod.build_parts(prefix, **validated)

    if at_port is not None:
        if not isinstance(at_port, dict) or "port" not in at_port:
            raise ValueError("at_port must be a dict containing 'port', 'position', and 'axis'")
        ports = getattr(mod, "PORTS", {})
        port_name = at_port["port"]
        if port_name not in ports:
            raise ValueError(f"Unknown port {port_name!r} for {entry_id}; available: {sorted(ports)}")
        port_spec = ports[port_name]
        port_inst_id = f"{prefix}{port_spec['instance']}"
        t_port_local = _frame_matrix(port_spec["position"], port_spec["axis"], port_spec.get("ref"))
        transforms = K.evaluate(fragment)["transforms"]
        if port_inst_id not in transforms:
            raise ValueError(f"Port {port_name!r} references missing instance {port_inst_id!r}")
        m_port_world0 = K._mul(transforms[port_inst_id], t_port_local)
        t_target = _frame_matrix(at_port["position"], at_port["axis"], at_port.get("ref"))
        delta = K._mul(t_target, _rigid_inv(m_port_world0))

        joint_children = {
            rel["child"] for rel in fragment.get("relations") or []
            if rel.get("type") in K.JOINT_TYPES
        }
        roots = [
            inst for inst in fragment.get("instances") or []
            if inst.get("parent_id") is None and inst["id"] not in joint_children
        ]
        if not roots:
            raise ValueError(f"Cannot place {entry_id!r}: fragment has no root instance")
        for inst in roots:
            m_new = K._mul(delta, K.pose_matrix(inst.get("pose")))
            inst["pose"] = {
                "position": [m_new[0][3], m_new[1][3], m_new[2][3]],
                "rotation": K.matrix_to_euler_xyz_deg(m_new),
            }

    return fragment


def merge(*fragments: dict) -> dict:
    """Merge multiple scene fragments, raising ValueError with all conflicting ids on collision."""
    list_sections = ("definitions", "instances", "relations", "mates", "modes", "transitions")
    dict_sections = ("drivers", "states")

    merged_lists: dict[str, list] = {sec: [] for sec in list_sections}
    seen_lists: dict[str, set[str]] = {sec: set() for sec in list_sections}
    merged_dicts: dict[str, dict] = {sec: {} for sec in dict_sections}
    seen_dicts: dict[str, set[str]] = {sec: set() for sec in dict_sections}
    present_optional: set[str] = set()
    conflicts: dict[str, list[str]] = {}

    for index, fragment in enumerate(fragments):
        if not isinstance(fragment, dict):
            raise ValueError(f"Fragment {index} must be a dict, got {type(fragment).__name__}")
        for sec in list_sections:
            if sec in fragment:
                if sec in ("mates", "modes", "transitions"):
                    present_optional.add(sec)
                for item in fragment[sec] or []:
                    item_id = item.get("id") if isinstance(item, dict) else None
                    if not isinstance(item_id, str) or not item_id:
                        raise ValueError(f"Fragment {index} {sec} item missing string id: {item!r}")
                    if item_id in seen_lists[sec]:
                        conflicts.setdefault(sec, []).append(item_id)
                    else:
                        seen_lists[sec].add(item_id)
                        merged_lists[sec].append(dict(item))
        for sec in dict_sections:
            for key, value in (fragment.get(sec) or {}).items():
                if key in seen_dicts[sec]:
                    conflicts.setdefault(sec, []).append(str(key))
                else:
                    seen_dicts[sec].add(key)
                    merged_dicts[sec][key] = value

    if conflicts:
        detail = "; ".join(f"{sec}={sorted(set(ids))}" for sec, ids in conflicts.items())
        raise ValueError(f"ID conflict while merging scene fragments: {detail}")

    result = {
        "definitions": merged_lists["definitions"],
        "instances": merged_lists["instances"],
        "relations": merged_lists["relations"],
        "drivers": merged_dicts["drivers"],
        "states": merged_dicts["states"],
    }
    for sec in ("mates", "modes", "transitions"):
        if sec in present_optional:
            result[sec] = merged_lists[sec]
    return result
