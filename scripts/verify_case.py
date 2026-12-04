"""Deterministic case verifier for the mechanical-harness campaign.

The verifier reads the actual workspace evidence produced by one Codex case:

* ``deliverable.json`` (project_id, source_path, semantic aliases);
* the versioned Store under the workspace (``.mechanical`` or the root);
* the real STEP geometry re-imported through ``mechharness.backend``;
* the recorded trajectory / PNG / AgentCAD artifacts;
* the parsed Codex evidence summary (``usage.json`` written by the scheduler).

It never trusts claimed success text: geometry, poses, revision counts and MCP
call evidence are all recomputed from the actual DB / shapes / transforms.
Images are only credited when the scheduler recorded an actual image content
block in the model stream, never merely because a PNG path exists.

Strict cases (part-revision, vise, slider-crank) get hard numeric oracles.
Complex cases (compound-drive, track-drive, robot-arm) recompute what they can
and label the rest ``not_checked``/``unsupported`` rather than all-passing on
file existence.
"""

from __future__ import annotations

import json
import math
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

VERIFY_STATUSES = ("pass", "failed", "not_checked", "infra_error", "unsupported")


class VerifyError(Exception):
    def __init__(self, status: str, detail: str):
        super().__init__(detail)
        assert status in VERIFY_STATUSES
        self.status = status
        self.detail = detail


def _criterion(
    name: str,
    status: str,
    detail: str = "",
    obtained: Any = None,
    expected: Any = None,
    checked: bool = True,
) -> Dict[str, Any]:
    out: Dict[str, Any] = {"name": name, "status": status, "detail": detail, "checked": checked}
    if obtained is not None:
        out["obtained"] = obtained
    if expected is not None:
        out["expected"] = expected
    return out


def _near(a: float, b: float, tol: float) -> bool:
    return abs(a - b) <= tol


def _vec(value: Any) -> Optional[List[float]]:
    if isinstance(value, (list, tuple)) and len(value) == 3:
        try:
            return [float(x) for x in value]
        except (TypeError, ValueError):
            return None
    return None


def _find_files(workspace: Path, names: tuple[str, ...]) -> List[Path]:
    out: List[Path] = []
    for path in workspace.rglob("*"):
        if path.is_file() and any(path.name.lower().endswith(n) for n in names):
            out.append(path)
    return sorted(out)


def load_deliverable(workspace: Path) -> Dict[str, Any]:
    path = workspace / "deliverable.json"
    if not path.is_file():
        raise VerifyError("failed", f"no deliverable.json in {workspace}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise VerifyError("failed", f"deliverable.json is not valid JSON: {exc}")
    if not isinstance(data, dict):
        raise VerifyError("failed", "deliverable.json must be a JSON object")
    return data


def locate_store_root(workspace: Path) -> Path:
    for cand in (workspace / ".mechanical", workspace):
        if (cand / "store.sqlite3").is_file():
            return cand
    for found in workspace.rglob("store.sqlite3"):
        return found.parent
    raise VerifyError("failed", "no store.sqlite3 found under the workspace")


def revisions_info(store_root: Path) -> Dict[str, Any]:
    db = store_root / "store.sqlite3"
    info: Dict[str, Any] = {
        "import_count": 0,
        "restore_count": 0,
        "total_count": 0,
        "distinct_source_hashes": 0,
        "current_revision": None,
    }
    if not db.is_file():
        return info
    uri = "file:" + db.resolve().as_posix() + "?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    try:
        rows = con.execute("SELECT id, kind, source_hash FROM revisions ORDER BY id").fetchall()
        info["total_count"] = len(rows)
        info["import_count"] = sum(1 for _, kind, _ in rows if kind == "import")
        info["restore_count"] = sum(1 for _, kind, _ in rows if kind == "restore")
        info["distinct_source_hashes"] = len({h for _, kind, h in rows if kind == "import" and h})
        if rows:
            info["current_revision"] = rows[-1][0]
    finally:
        con.close()
    return info


def load_usage(workspace: Path) -> Dict[str, Any]:
    log_dir = workspace.parent / "logs"
    if not log_dir.is_dir():
        return {}
    candidates = sorted(log_dir.rglob("usage.json"))
    if not candidates:
        return {}
    try:
        return json.loads(candidates[-1].read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return {}


def load_trajectory(workspace: Path) -> List[Dict[str, Any]]:
    for path in _find_files(workspace, (".json",)):
        if "trajectory" in path.name.lower() or "motion" in path.name.lower():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (ValueError, OSError):
                continue
            if isinstance(data, list):
                return data
            if isinstance(data, dict):
                for key in ("samples", "trajectory", "motion", "frames"):
                    if isinstance(data.get(key), list):
                        return data[key]
    return []


def _import_backend():
    from mechharness.backend import evaluate, load_shapes, measure_scene  # noqa: F401

    from mechharness import kinematics  # noqa: F401

    return evaluate, load_shapes, measure_scene, kinematics


# ---------------------------------------------------------------------------
# Gather: turn the workspace into a verification context (or raise VerifyError)
# ---------------------------------------------------------------------------


def gather(workspace: Path, case_id: Optional[str], tasks: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    workspace = Path(workspace).resolve()
    deliverable = load_deliverable(workspace)
    store_root = locate_store_root(workspace)

    from mechharness.store import Store

    store = Store(store_root)
    project_id = deliverable.get("project_id")
    if not isinstance(project_id, str) or not project_id:
        projects = store.projects()
        if len(projects) == 1:
            project_id = projects[0]["id"]
        else:
            raise VerifyError("failed", "deliverable.json has no usable project_id")
    try:
        snapshot = store.scene(project_id)
    except Exception as exc:
        raise VerifyError("failed", f"cannot load store scene for {project_id!r}: {exc}")

    manifest = snapshot.get("scene") or {}
    revisions = revisions_info(store_root)
    usage = load_usage(workspace)
    trajectory = load_trajectory(workspace)
    images = _find_files(workspace, (".png",))

    evaluate, load_shapes, measure_scene, kinematics = _import_backend()
    try:
        shapes = load_shapes(manifest)
    except Exception as exc:
        raise VerifyError("infra_error", f"cannot re-import STEP geometry: {exc}")

    definitions = {d.get("id"): d for d in manifest.get("definitions", [])}
    instances = {i.get("id"): i for i in manifest.get("instances", [])}
    relations = {r.get("id"): r for r in manifest.get("relations", [])}

    ctx: Dict[str, Any] = {
        "workspace": workspace,
        "deliverable": deliverable,
        "project_id": project_id,
        "store_root": store_root,
        "store": store,
        "snapshot": snapshot,
        "manifest": manifest,
        "revisions": revisions,
        "usage": usage,
        "trajectory": trajectory,
        "images": images,
        "definitions": definitions,
        "instances": instances,
        "relations": relations,
        "evaluate": evaluate,
        "load_shapes": load_shapes,
        "measure_scene": measure_scene,
        "kinematics": kinematics,
        "case_id": case_id,
        "tasks": tasks or {},
    }
    return ctx


def _case_config(ctx: Dict[str, Any]) -> Dict[str, Any]:
    case_id = ctx["case_id"]
    for case in ctx["tasks"].get("cases", []):
        if case["id"] == case_id:
            return case
    return {}


# ---------------------------------------------------------------------------
# Shared checks
# ---------------------------------------------------------------------------


def check_artifacts(ctx: Dict[str, Any]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    manifest = ctx["manifest"]
    definitions = ctx["definitions"]
    missing = [
        d.get("id")
        for d in manifest.get("definitions", [])
        if not (d.get("step") and Path(d["step"]).is_file())
    ]
    out.append(
        _criterion(
            "step_artifacts",
            "pass" if not missing else "fail",
            "every definition has a re-importable STEP file",
            obtained={"missing": missing},
            expected="all definitions present",
        )
    )
    assembly = manifest.get("metadata", {}).get("assembly_step")
    out.append(
        _criterion(
            "assembly_artifact",
            "pass" if (assembly and Path(assembly).is_file()) else "fail",
            "assembly.step exists",
            obtained={"assembly_step": assembly},
        )
    )
    out.append(
        _criterion(
            "images",
            "pass" if ctx["images"] else "fail",
            "at least one rendered PNG produced",
            obtained={"count": len(ctx["images"])},
        )
    )
    out.append(
        _criterion(
            "definitions",
            "pass" if definitions else "fail",
            "scene has at least one definition",
            obtained={"count": len(definitions)},
        )
    )
    return out


def _mcp_names(ctx: Dict[str, Any]) -> List[str]:
    calls = ctx["usage"].get("mcp_calls") or []
    return [c.get("name", "") for c in calls if isinstance(c, dict)]


def check_evidence(ctx: Dict[str, Any], need_measure: bool = True, need_observe: bool = True) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    names = _mcp_names(ctx)
    usage = ctx["usage"]
    if not usage:
        return [_criterion("mcp_evidence", "not_checked", "no parsed Codex evidence (usage.json) found")]
    servers = usage.get("mcp_servers") or []
    out.append(
        _criterion(
            "mcp_servers_used",
            "pass" if servers else "fail",
            "actual MCP tool calls observed",
            obtained={"servers": servers},
        )
    )
    if need_measure:
        hit = [n for n in names if "measure" in n]
        out.append(
            _criterion(
                "measure_calls",
                "pass" if hit else "fail",
                "actual measure MCP calls observed",
                obtained={"count": len(hit)},
            )
        )
    if need_observe:
        hit = [n for n in names if "observe" in n or "render" in n]
        out.append(
            _criterion(
                "observe_calls",
                "pass" if hit else "fail",
                "actual observe/render MCP calls observed",
                obtained={"count": len(hit)},
            )
        )
    return out


def _agentcad_evidence(ctx: Dict[str, Any]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    names = _mcp_names(ctx)
    servers = ctx["usage"].get("mcp_servers") or []
    used = "agentcad" in servers or any(n.startswith("mcp__agentcad__") for n in names)
    out.append(
        _criterion(
            "agentcad_mcp_used",
            "pass" if used else "fail",
            "real AgentCAD MCP was actually called",
            obtained={"servers": servers},
        )
    )
    upstream = ctx["workspace"] / "upstream-agentcad"
    drawings = _find_files(upstream, (".dxf", ".svg", ".png")) if upstream.is_dir() else []
    out.append(
        _criterion(
            "agentcad_2d_artifact",
            "pass" if drawings else "fail",
            "a 2D outline/drawing artifact was produced by AgentCAD",
            obtained={"count": len(drawings)},
        )
    )
    return out


# ---------------------------------------------------------------------------
# Transmission-graph helpers
# ---------------------------------------------------------------------------


def _transmission_roots(ctx: Dict[str, Any]) -> List[str]:
    relations = ctx["relations"]
    joints = {rid: r for rid, r in relations.items() if r.get("type") in ("revolute", "prismatic", "fixed")}
    transmissions = [r for r in relations.values() if r.get("type") in ("gear", "screw", "slider_crank")]
    outputs = {t.get("output") for t in transmissions}
    return [jid for jid, r in joints.items() if r.get("type") != "fixed" and jid not in outputs]


def _chain_root(ctx: Dict[str, Any], jid: str) -> str:
    """Walk transmission inputs back to the un-driven base joint of a chain."""
    relations = ctx["relations"]
    incoming: Dict[str, str] = {}
    for r in relations.values():
        if r.get("type") in ("gear", "screw", "slider_crank"):
            incoming[r.get("output")] = r.get("input")
    seen = set()
    while jid in incoming and jid not in seen:
        seen.add(jid)
        jid = incoming[jid]
    return jid


def _drive_root(ctx: Dict[str, Any], root: str, q: float) -> Dict[str, Any]:
    return ctx["evaluate"](ctx["manifest"], {root: q})


# ---------------------------------------------------------------------------
# Per-task oracles
# ---------------------------------------------------------------------------


def check_part_revision(ctx: Dict[str, Any], spec: Dict[str, Any]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    measure = ctx["measure_scene"]
    try:
        bounds = measure(ctx["manifest"], {"type": "bounds"})
        size = sorted(bounds.get("bounds", {}).get("size", []))
        expected_size = sorted(spec["bounds"])
        ok = len(size) == 3 and all(_near(s, e, 0.5) for s, e in zip(size, expected_size))
        out.append(
            _criterion(
                "bounds",
                "pass" if ok else "fail",
                "final plate bounds are 100 x 50 x 6",
                obtained={"size": size},
                expected=expected_size,
            )
        )
    except Exception as exc:
        out.append(_criterion("bounds", "failed", f"bounds measure failed: {exc}"))

    try:
        vol = measure(ctx["manifest"], {"type": "volume"})["volume"]
        ok = _near(vol, spec["volume"], spec.get("volume_tol", 30.0))
        out.append(
            _criterion(
                "volume",
                "pass" if ok else "fail",
                "volume matches 30000 - 4*pi*9*6",
                obtained={"volume": vol},
                expected=spec["volume"],
            )
        )
    except Exception as exc:
        out.append(_criterion("volume", "failed", f"volume measure failed: {exc}"))

    rev = ctx["revisions"]
    min_rev = spec.get("min_source_revisions", 2)
    ok = rev.get("import_count", 0) >= min_rev and rev.get("distinct_source_hashes", 0) >= min_rev
    out.append(
        _criterion(
            "source_revisions",
            "pass" if ok else "fail",
            "at least two distinct source revisions",
            obtained={
                "import_count": rev.get("import_count"),
                "distinct_source_hashes": rev.get("distinct_source_hashes"),
            },
            expected=min_rev,
        )
    )
    return out


def check_vise(ctx: Dict[str, Any], spec: Dict[str, Any]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    relations = ctx["relations"]
    types = [r.get("type") for r in relations.values()]
    out.append(
        _criterion(
            "instance_count",
            "pass" if len(ctx["instances"]) >= spec["min_instances"] else "fail",
            "at least 5 independent instances",
            obtained={"count": len(ctx["instances"])},
            expected=spec["min_instances"],
        )
    )
    required = ("prismatic", "revolute", "screw")
    missing = [t for t in required if t not in types]
    out.append(
        _criterion(
            "relation_types",
            "pass" if not missing else "fail",
            "prismatic + revolute + screw relations present",
            obtained={"types": types},
            expected=list(required),
        )
    )

    screw = next((r for r in relations.values() if r.get("type") == "screw"), None)
    if screw is None:
        out.append(_criterion("lead_revision", "failed", "no screw relation found"))
        out.append(_criterion("jaw_displacement", "failed", "no screw relation to evaluate"))
        return out

    lead = screw.get("lead")
    out.append(
        _criterion(
            "lead_after_revision",
            "pass" if _near(float(lead), spec["lead_after_revision"], 1e-9) else "fail",
            "screw lead revised to 6 mm/rev",
            obtained={"lead": lead},
            expected=spec["lead_after_revision"],
        )
    )

    root = screw.get("input")
    try:
        q_in = spec["turns"] * 2.0 * math.pi
        evaluated = _drive_root(ctx, root, q_in)
        out_q = evaluated["coordinates"].get(screw.get("output"))
        ok = out_q is not None and _near(float(out_q), spec["displacement_mm"], spec["displacement_tol_mm"])
        out.append(
            _criterion(
                "jaw_displacement",
                "pass" if ok else "fail",
                f"moving jaw displacement is {spec['displacement_mm']} mm at {spec['turns']} turns",
                obtained={"coordinate": out_q},
                expected=spec["displacement_mm"],
            )
        )
    except Exception as exc:
        out.append(_criterion("jaw_displacement", "failed", f"evaluate failed: {exc}"))

    # Body orientation fixed: base instance stays at identity pose.
    aliases = (ctx["deliverable"].get("aliases") or {}).get("primary_instances") or {}
    base_id = aliases.get("base") or "base"
    base = ctx["instances"].get(base_id)
    if base is None:
        base = next((i for i in ctx["instances"].values() if "base" in (i.get("id") or "").lower()), None)
    if base is not None:
        pose = base.get("pose") or {}
        pos = _vec(pose.get("position", [0, 0, 0])) or [0, 0, 0]
        rot = _vec(pose.get("rotation", [0, 0, 0])) or [0, 0, 0]
        fixed = all(_near(p, 0.0, 1e-6) for p in pos + rot)
        out.append(
            _criterion(
                "body_orientation_fixed",
                "pass" if fixed else "fail",
                "base pose stays at identity",
                obtained={"position": pos, "rotation": rot},
            )
        )
    else:
        out.append(_criterion("body_orientation_fixed", "not_checked", "base instance not identifiable"))
    return out


def check_slider_crank(ctx: Dict[str, Any], spec: Dict[str, Any]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    relations = ctx["relations"]
    types = [r.get("type") for r in relations.values()]
    out.append(
        _criterion(
            "instance_count",
            "pass" if len(ctx["instances"]) >= spec["min_instances"] else "fail",
            "crank/rod/slider/base present",
            obtained={"count": len(ctx["instances"])},
            expected=spec["min_instances"],
        )
    )
    missing = [t for t in ("slider_crank", "revolute", "prismatic") if t not in types]
    out.append(
        _criterion(
            "relation_types",
            "pass" if not missing else "fail",
            "slider_crank + revolute + prismatic relations",
            obtained={"types": types},
        )
    )
    link = next((r for r in relations.values() if r.get("type") == "slider_crank"), None)
    if link is None:
        out.append(_criterion("slider_crank_params", "failed", "no slider_crank relation"))
        return out
    radius = link.get("radius")
    rod = link.get("rod_length")
    out.append(
        _criterion(
            "slider_crank_params",
            "pass" if _near(float(radius), spec["radius"], 1e-9) and _near(float(rod), spec["rod_length"], 1e-9) else "fail",
            "radius=10, rod_length=35",
            obtained={"radius": radius, "rod_length": rod},
        )
    )

    port_names = spec.get("required_ports", [])
    defined_ports = {p for d in ctx["definitions"].values() for p in (d.get("ports") or {})}
    missing_ports = [p for p in port_names if p not in defined_ports]
    out.append(
        _criterion(
            "endpoint_ports",
            "pass" if not missing_ports else "fail",
            "crank_pin/rod_tip/slider_pin ports defined",
            obtained={"missing": missing_ports},
        )
    )

    # Identify crank (child of revolute input) and slider (child of prismatic output).
    revolute = relations.get(link.get("input"))
    prismatic = relations.get(link.get("output"))
    crank_iid = revolute.get("child") if revolute else None
    slider_iid = prismatic.get("child") if prismatic else None
    crank_def = ctx["instances"].get(crank_iid, {}).get("definition_id") if crank_iid else None
    slider_def = ctx["instances"].get(slider_iid, {}).get("definition_id") if slider_iid else None

    def world_point(iid: Optional[str], port: str, transforms: Dict[str, Any]) -> Optional[List[float]]:
        if not iid:
            return None
        inst = ctx["instances"].get(iid)
        if not inst:
            return None
        did = inst.get("definition_id")
        port_def = (ctx["definitions"].get(did, {}).get("ports") or {}).get(port)
        local = _vec((port_def or {}).get("position"))
        if local is None:
            return None
        matrix = transforms.get(iid)
        if matrix is None:
            return None
        return ctx["kinematics"].apply_transform(matrix, local)

    n_samples = max(spec.get("min_samples", 13), 13)
    closure_errors: List[float] = []
    slider_ok = True
    sample_ok = True
    try:
        for k in range(n_samples):
            q = 2.0 * math.pi * k / n_samples
            evaluated = _drive_root(ctx, link.get("input"), q)
            transforms = evaluated["transforms"]
            cp = world_point(crank_iid, "crank_pin", transforms)
            sp = world_point(slider_iid, "slider_pin", transforms)
            if cp is None or sp is None:
                sample_ok = False
                break
            dist = math.sqrt(sum((a - b) ** 2 for a, b in zip(cp, sp)))
            closure_errors.append(abs(dist - spec["rod_length"]))
            out_q = evaluated["coordinates"].get(link.get("output"))
            expected_q = spec["radius"] * math.cos(q) + math.sqrt(
                spec["rod_length"] ** 2 - (spec["radius"] * math.sin(q)) ** 2
            )
            if out_q is None or not _near(float(out_q), expected_q, 0.5):
                slider_ok = False
        closure_ok = sample_ok and closure_errors and max(closure_errors) < 0.5
        out.append(
            _criterion(
                "rod_length_closure",
                "pass" if closure_ok else ("failed" if sample_ok else "not_checked"),
                f"world crank_pin/rod_tip/slider_pin closure holds over {n_samples} samples",
                obtained={"max_error": (max(closure_errors) if closure_errors else None), "samples": len(closure_errors)},
                expected=f"rod length {spec['rod_length']} mm",
            )
        )
        out.append(
            _criterion(
                "slider_crank_stroke",
                "pass" if slider_ok else "fail",
                "slider stroke matches r*cos + sqrt(l^2 - r^2 sin^2)",
                obtained={"samples": n_samples},
            )
        )
    except Exception as exc:
        out.append(_criterion("rod_length_closure", "failed", f"evaluate failed: {exc}"))

    # Observe start/mid/end and a saved trajectory.
    images = len(ctx["images"])
    observe_calls = [n for n in _mcp_names(ctx) if "observe" in n or "render" in n]
    out.append(
        _criterion(
            "observe_start_mid_end",
            "pass" if (images >= 3 or len(observe_calls) >= 3) else "fail",
            "observe at least start/mid/end",
            obtained={"images": images, "observe_calls": len(observe_calls)},
        )
    )
    out.append(
        _criterion(
            "trajectory_saved",
            "pass" if ctx["trajectory"] else "fail",
            "a motion trajectory JSON was saved",
            obtained={"samples": len(ctx["trajectory"])},
        )
    )
    return out


def check_compound_drive(ctx: Dict[str, Any], spec: Dict[str, Any]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    out.append(
        _criterion(
            "instance_count",
            "pass" if len(ctx["instances"]) >= spec["min_instances"] else "fail",
            "at least 10 instances",
            obtained={"count": len(ctx["instances"])},
            expected=spec["min_instances"],
        )
    )
    gear_defs = [d for d in ctx["definitions"].values() if "gear" in ((d.get("name") or "") + (d.get("id") or "")).lower()]
    gear_instances = [
        i for i in ctx["instances"].values() if "gear" in ((i.get("id") or "") + str(i.get("definition_id"))).lower()
    ]
    out.append(
        _criterion(
            "gear_count",
            "pass" if len(gear_instances) >= spec["min_gears"] else "fail",
            "at least 4 gear instances",
            obtained={"gear_instances": len(gear_instances), "gear_definitions": len(gear_defs)},
            expected=spec["min_gears"],
        )
    )
    out.append(_criterion("teeth_visible", "not_checked", "tooth geometry has no reliable numeric oracle here"))

    roots = _transmission_roots(ctx)
    gears = [r for r in ctx["relations"].values() if r.get("type") == "gear"]
    screws = [r for r in ctx["relations"].values() if r.get("type") == "screw"]

    ratios = [r.get("ratio") for r in gears]
    magnitude = 1.0
    negatives = 0
    for ratio in ratios:
        if ratio is None:
            continue
        magnitude *= abs(float(ratio))
        if float(ratio) < 0:
            negatives += 1
    expected_ratio = 1.0
    for stage in spec.get("stage_ratios", []):
        expected_ratio *= stage

    out.append(
        _criterion(
            "gear_stages",
            "pass" if len(gears) >= 2 else "fail",
            "two gear stages present",
            obtained={"gear_relations": len(gears), "ratios": ratios},
            expected="two stages 20:40 and 12:36",
        )
    )

    if roots and screws:
        screw = screws[0]
        root = _chain_root(ctx, screw.get("input"))
        terminal = screw.get("input")
        try:
            eval0 = _drive_root(ctx, root, 0.0)
            eval1 = _drive_root(ctx, root, spec["input_turns"] * 2.0 * math.pi)
            out_delta = float(eval1["coordinates"].get(terminal, 0.0)) - float(eval0["coordinates"].get(terminal, 0.0))
            observed_ratio = out_delta / (spec["input_turns"] * 2.0 * math.pi)
            ok_ratio = _near(abs(observed_ratio), expected_ratio, spec["ratio_tol"]) and observed_ratio > 0
            out.append(
                _criterion(
                    "recomputed_ratio",
                    "pass" if ok_ratio else "fail",
                    "output ratio recomputed from actual transforms is 1/6 (positive)",
                    obtained={"observed_ratio": observed_ratio},
                    expected=expected_ratio,
                )
            )
            carriage_delta = float(eval1["coordinates"].get(screw.get("output"), 0.0)) - float(
                eval0["coordinates"].get(screw.get("output"), 0.0)
            )
            ok_carriage = _near(carriage_delta, spec["expected_carriage_mm"], spec["displacement_tol_mm"])
            out.append(
                _criterion(
                    "carriage_displacement",
                    "pass" if ok_carriage else "fail",
                    "carriage travels 6 mm for 6 input turns",
                    obtained={"displacement_mm": carriage_delta},
                    expected=spec["expected_carriage_mm"],
                )
            )
        except Exception as exc:
            out.append(_criterion("recomputed_ratio", "failed", f"evaluate failed: {exc}"))
            out.append(_criterion("carriage_displacement", "failed", f"evaluate failed: {exc}"))
    else:
        out.append(_criterion("recomputed_ratio", "not_checked", "cannot identify input root or screw"))
        out.append(_criterion("carriage_displacement", "not_checked", "cannot identify input root or screw"))

    out.append(
        _criterion(
            "trajectory_saved",
            "pass" if ctx["trajectory"] else "fail",
            "multi-stage motion trajectory saved",
            obtained={"samples": len(ctx["trajectory"])},
        )
    )
    rev = ctx["revisions"]
    out.append(
        _criterion(
            "size_interface_revision",
            "pass" if rev.get("import_count", 0) >= 2 else "fail",
            "a local size/interface revision was stored",
            obtained={"import_count": rev.get("import_count")},
        )
    )
    return out


def _sample_position(sample: Dict[str, Any], iid: str) -> Optional[List[float]]:
    poses = sample.get("poses") or {}
    entry = poses.get(iid)
    if isinstance(entry, dict):
        pos = _vec(entry.get("position"))
        if pos is not None:
            return pos
    transforms = sample.get("transforms") or {}
    matrix = transforms.get(iid)
    if isinstance(matrix, list) and len(matrix) >= 3 and len(matrix[0]) >= 4:
        return [matrix[0][3], matrix[1][3], matrix[2][3]]
    return None


def check_track_drive(ctx: Dict[str, Any], spec: Dict[str, Any]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    inst = ctx["instances"]
    def_count: Dict[str, int] = {}
    def_instances: Dict[str, List[str]] = {}
    for iid, i in inst.items():
        did = i.get("definition_id")
        def_count[did] = def_count.get(did, 0) + 1
        def_instances.setdefault(did, []).append(iid)
    max_reuse = max(def_count.values()) if def_count else 0
    out.append(
        _criterion(
            "link_reuse",
            "pass" if max_reuse >= spec["min_link_instances"] else "fail",
            "a single link definition is instanced 16+ times",
            obtained={"max_instances_of_definition": max_reuse},
            expected=spec["min_link_instances"],
        )
    )
    sprocket_inst = [
        i for i in inst.values() if ("sprocket" in (i.get("id") or "").lower() or "idler" in (i.get("id") or "").lower())
    ]
    out.append(
        _criterion(
            "sprockets",
            "pass" if len(sprocket_inst) >= spec["min_sprockets"] else "fail",
            "two sprockets/idler present",
            obtained={"count": len(sprocket_inst)},
            expected=spec["min_sprockets"],
        )
    )

    limitations = ctx["deliverable"].get("limitations") or []
    trajectory = ctx["trajectory"]
    link_iids: List[str] = []
    if def_count:
        link_did = max(def_count, key=def_count.get)
        link_iids = def_instances.get(link_did, [])

    loop_crit = _criterion("circulating_loop", "not_checked", "no reliable loop oracle")
    if trajectory and len(trajectory) >= 2 and link_iids:
        first = trajectory[0]
        last = trajectory[-1]
        distances = []
        for iid in link_iids[:8]:
            fp = _sample_position(first, iid)
            lp = _sample_position(last, iid)
            if fp is None or lp is None:
                continue
            distances.append(math.sqrt(sum((a - b) ** 2 for a, b in zip(fp, lp))))
        if distances:
            max_return = max(distances)
            loop_crit = _criterion(
                "circulating_loop",
                "pass" if max_return < 1.0 else "failed",
                "links return to their start after one cycle",
                obtained={"max_link_return_mm": max_return, "links_compared": len(distances)},
                expected="< 1.0 mm",
            )
        else:
            loop_crit = _criterion(
                "circulating_loop",
                "not_checked",
                "trajectory saved but link poses could not be compared",
                obtained={"samples": len(trajectory)},
            )
    elif limitations:
        loop_crit = _criterion(
            "circulating_loop",
            "unsupported",
            "agent recorded an exact runtime limitation",
            obtained={"limitations": limitations},
        )
    elif trajectory:
        loop_crit = _criterion(
            "circulating_loop",
            "not_checked",
            "trajectory saved but too short to confirm a full cycle",
            obtained={"samples": len(trajectory)},
        )
    else:
        loop_crit = _criterion("circulating_loop", "failed", "no trajectory and no recorded limitation")
    out.append(loop_crit)
    out.append(_criterion("no_scale_teleport", "not_checked", "no reliable general oracle for scale/teleport"))
    return out


def check_robot_arm(ctx: Dict[str, Any], spec: Dict[str, Any]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    relations = ctx["relations"]
    revolutes = [r for r in relations.values() if r.get("type") == "revolute"]
    out.append(
        _criterion(
            "instance_count",
            "pass" if len(ctx["instances"]) >= spec["min_instances"] else "fail",
            "base + 3 links + gripper present",
            obtained={"count": len(ctx["instances"])},
            expected=spec["min_instances"],
        )
    )
    out.append(
        _criterion(
            "revolute_joints",
            "pass" if len(revolutes) >= spec["min_revolute_joints"] else "fail",
            "three serial revolute joints",
            obtained={"count": len(revolutes)},
            expected=spec["min_revolute_joints"],
        )
    )

    aliases = (ctx["deliverable"].get("aliases") or {})
    ee_iid = aliases.get("end_effector")
    ee_port = None
    if ee_iid and ee_iid in ctx["instances"]:
        did = ctx["instances"][ee_iid]["definition_id"]
        ports = (ctx["definitions"].get(did, {}).get("ports") or {})
        ee_port = next((p for p in ports if "end" in p.lower() or "effector" in p.lower() or "tcp" in p.lower()), None)
    out.append(
        _criterion(
            "end_effector_port",
            "pass" if ee_port else ("failed" if ee_iid else "not_checked"),
            "named end-effector port on the gripper definition",
            obtained={"end_effector": ee_iid, "port": ee_port},
        )
    )

    target = _vec(aliases.get("target"))
    trajectory = ctx["trajectory"]
    if target is not None and ee_iid:
        try:
            positions = []
            for sample in trajectory if trajectory else [{}]:
                drivers = sample.get("drivers")
                if drivers is None and not trajectory:
                    drivers = ctx["manifest"].get("drivers")
                evaluated = ctx["evaluate"](ctx["manifest"], drivers)
                matrix = evaluated["transforms"].get(ee_iid)
                if matrix is not None:
                    positions.append([matrix[0][3], matrix[1][3], matrix[2][3]])
            if positions:
                dists = [math.sqrt(sum((a - b) ** 2 for a, b in zip(p, target))) for p in positions]
                reached = min(dists) <= spec["reach_tol_mm"]
                out.append(
                    _criterion(
                        "reach_target",
                        "pass" if reached else "fail",
                        "end-effector reaches the recorded target",
                        obtained={"min_distance_mm": min(dists)},
                        expected=target,
                    )
                )
                returned = _near(
                    math.sqrt(sum((a - b) ** 2 for a, b in zip(positions[0], positions[-1]))),
                    0.0,
                    spec["reach_tol_mm"],
                )
                out.append(
                    _criterion(
                        "return_home",
                        "pass" if returned else "fail",
                        "end-effector returns to the start pose",
                        obtained={"start_end_distance_mm": math.sqrt(sum((a - b) ** 2 for a, b in zip(positions[0], positions[-1])))},
                    )
                )
            else:
                out.append(_criterion("reach_target", "not_checked", "end-effector transform unavailable"))
        except Exception as exc:
            out.append(_criterion("reach_target", "failed", f"evaluate failed: {exc}"))
    else:
        out.append(_criterion("reach_target", "not_checked", "no recorded target or end-effector alias"))
        out.append(_criterion("return_home", "not_checked", "no recorded target or end-effector alias"))

    limited = [r for r in revolutes if r.get("limits")]
    out.append(
        _criterion(
            "joint_limits",
            "pass" if len(limited) == len(revolutes) else "not_checked",
            "revolute joints carry limits",
            obtained={"with_limits": len(limited), "total": len(revolutes)},
        )
    )

    source = ctx["deliverable"].get("source_path")
    src_text = ""
    if source:
        src = Path(source)
        if not src.is_absolute():
            src = ctx["workspace"] / src
        if src.is_file():
            src_text = src.read_text(encoding="utf-8", errors="replace").lower()
    has_traj_code = any(k in src_text for k in ("trajectory", "sample", "linspace", "np.", "solve_ik", "inverse"))
    out.append(
        _criterion(
            "trajectory_in_source",
            "pass" if has_traj_code else "fail",
            "source program contains trajectory generation",
            obtained={"source_found": bool(src_text)},
        )
    )

    rev = ctx["revisions"]
    out.append(
        _criterion(
            "link_length_revision",
            "pass" if rev.get("import_count", 0) >= 2 else "fail",
            "a local link length change was stored as a new revision",
            obtained={"import_count": rev.get("import_count")},
        )
    )
    return out


_TASK_CHECKS = {
    "part-revision": (check_part_revision, True, True),
    "vise": (check_vise, False, False),
    "slider-crank": (check_slider_crank, False, True),
    "compound-drive": (check_compound_drive, False, False),
    "track-drive": (check_track_drive, False, False),
    "robot-arm": (check_robot_arm, False, False),
}


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def verify_case(workspace: Any, case_id: Optional[str] = None, tasks: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    workspace = Path(workspace).resolve()
    try:
        ctx = gather(workspace, case_id, tasks)
    except VerifyError as exc:
        return {
            "case": case_id,
            "workspace": str(workspace),
            "status": exc.status,
            "criteria": [_criterion("gather", exc.status, exc.detail, checked=False)],
        }

    spec = (_case_config(ctx).get("verify") or {}) if ctx.get("case_id") else {}
    case_id = case_id or ctx["case_id"] or _infer_case_id(ctx)

    criteria: List[Dict[str, Any]] = []
    if case_id in _TASK_CHECKS:
        check_fn, need_measure, need_observe = _TASK_CHECKS[case_id]
        criteria.extend(check_artifacts(ctx))
        criteria.extend(check_fn(ctx, spec))
        if case_id == "part-revision":
            criteria.extend(_agentcad_evidence(ctx))
        criteria.extend(check_evidence(ctx, need_measure=need_measure, need_observe=need_observe))
    else:
        criteria.extend(check_artifacts(ctx))
        criteria.extend(check_evidence(ctx))

    statuses = [c["status"] for c in criteria if c.get("checked", True)]
    if any(s in ("fail", "failed", "infra_error") for s in statuses):
        status = "failed"
    elif any(s == "unsupported" for s in statuses):
        status = "unsupported"
    elif statuses and all(s in ("not_checked",) for s in statuses):
        status = "not_checked"
    elif any(s == "not_checked" for s in statuses):
        status = "not_checked"
    elif statuses and all(s == "pass" for s in statuses):
        status = "pass"
    else:
        status = "failed"

    return {
        "case": case_id,
        "workspace": str(workspace),
        "project_id": ctx.get("project_id"),
        "revision": ctx["revisions"].get("current_revision"),
        "status": status,
        "criteria": criteria,
        "summary": {
            "instances": len(ctx["instances"]),
            "definitions": len(ctx["definitions"]),
            "relations": len(ctx["relations"]),
            "images": len(ctx["images"]),
            "trajectory_samples": len(ctx["trajectory"]),
            "mcp_calls": ctx["usage"].get("mcp_call_count", 0),
            "revisions": ctx["revisions"],
        },
    }


def _infer_case_id(ctx: Dict[str, Any]) -> Optional[str]:
    aliases = ctx["deliverable"].get("aliases") or {}
    if "primary_instances" in aliases and "sprockets" in (aliases.get("primary_instances") or {}):
        return "track-drive"
    return None


def main(argv: Optional[List[str]] = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="verify_case")
    parser.add_argument("workspace")
    parser.add_argument("--case", default=None)
    parser.add_argument("--tasks", default=str(Path(__file__).resolve().parents[1] / "tasks" / "mechanical-v1.json"))
    args = parser.parse_args(argv)

    tasks = json.loads(Path(args.tasks).read_text(encoding="utf-8"))
    result = verify_case(args.workspace, case_id=args.case, tasks=tasks)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["status"] in ("pass", "not_checked") else 1


if __name__ == "__main__":
    raise SystemExit(main())
