"""Integration runtime for the mechanical harness.

``Runtime(root)`` owns the versioned :class:`~mechharness.store.Store` under
``root/.mechanical`` and wires the native geometry backend, motion sampling,
measurement and rendering together into compact, evidence-backed outcomes.

Source files authored by an agent are the single source of truth.  ``build``
runs ``backend.build_scene`` (real build123d geometry) and imports the resulting
manifest into the store as an immutable revision; no geometry truth is
duplicated by hand.  Derived outputs live under
``root/.mechanical/artifacts/<project>/<build-id>/`` and are never overwritten
in place, so every revision keeps its own immutable artifacts.

Motion and measurement failures are recorded as ``error`` checks and raised --
they are never silently reported as a pass.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import json
import math
import os
import shutil
import sqlite3
import sys
import uuid
from datetime import datetime, timezone
from numbers import Real
from pathlib import Path
from typing import Any

from . import backend
from .store import Store

__all__ = ["Runtime"]

_MOTION_FRAME_FORMATS = ("png", "gif")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_label(label: str | None, fallback: str) -> str:
    label = (label or "").strip() or fallback
    return "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in label)


def _json_loads(text: str | None) -> Any:
    if text is None:
        return None
    if isinstance(text, (dict, list)):
        return text
    try:
        return json.loads(text)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"invalid JSON: {exc}") from exc


def _normalize_inputs(inputs: Any) -> list[dict]:
    """Accept a list of samples or a compact ``{"range": {...}}`` spec."""
    if isinstance(inputs, list):
        samples = inputs
    elif isinstance(inputs, dict) and "range" in inputs:
        spec = inputs["range"]
        t_start, t_stop = (spec.get("t") or [0.0, 1.0])[:2]
        count = int(spec.get("count", 2))
        if count < 1:
            raise ValueError("range count must be >= 1")
        driver_spec = spec.get("drivers") or {}
        samples = []
        for index in range(count):
            frac = index / (count - 1) if count > 1 else 0.0
            drivers = {}
            for joint_id, value in driver_spec.items():
                if isinstance(value, (list, tuple)) and len(value) == 2:
                    drivers[joint_id] = float(value[0]) + (float(value[1]) - float(value[0])) * frac
                else:
                    drivers[joint_id] = float(value)
            samples.append({"t": float(t_start) + (float(t_stop) - float(t_start)) * frac, "drivers": drivers})
    elif isinstance(inputs, dict) and "samples" in inputs:
        samples = inputs["samples"]
    else:
        raise ValueError("motion inputs must be a list of {t, drivers} samples or a {range: ...} spec")

    if not isinstance(samples, list):
        raise ValueError("motion inputs must be a list of samples")
    for sample in samples:
        if not isinstance(sample, dict):
            raise ValueError("each motion sample must be a dict with 't' and 'drivers'")
    return samples


def _summarize_motion(samples: list[dict]) -> dict[str, Any]:
    coordinates: dict[str, list[float]] = {}
    issue_count = 0
    for sample in samples:
        issue_count += len(sample.get("issues") or [])
        for joint_id, value in (sample.get("coordinates") or {}).items():
            coordinates.setdefault(joint_id, []).append(float(value))
    minmax = {
        joint_id: {"min": min(values), "max": max(values)}
        for joint_id, values in sorted(coordinates.items())
    }
    return {
        "sample_count": len(samples),
        "issue_count": issue_count,
        "joints": sorted(coordinates),
        "coordinates_minmax": minmax,
    }


def _effective_drivers(manifest: dict, drivers: dict | None) -> tuple[dict, str]:
    """The driver values a pose is actually requested with, and their source.

    Mirrors ``kinematics.evaluate``: ``None`` means the scene defaults, an
    explicit dict (even ``{}``) replaces them.
    """
    if drivers is None:
        return dict(manifest.get("drivers") or {}), "scene_default"
    return dict(drivers), "explicit"


def _pose_key(drivers: dict) -> str:
    """Stable short hash of requested driver values ('' for the static pose)."""
    if not drivers:
        return ""
    payload = json.dumps(drivers, sort_keys=True, ensure_ascii=False, default=repr)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]


def _measure_check_id(query: dict, drivers: dict | None = None) -> str:
    """``measure:<type>[:<refs>]`` plus ``@pose-<hash>`` when any driver is set.

    Binding the id to the requested pose keeps evidence from one pose from
    overwriting evidence from another; a static (driver-free) measurement
    keeps the plain id.
    """
    qtype = query.get("type", "unknown")
    refs = [query.get(k) for k in ("part", "a", "b") if query.get(k)]
    base = "measure:" + str(qtype) + (":" + ":".join(str(ref) for ref in refs) if refs else "")
    key = _pose_key(drivers or {})
    return f"{base}@pose-{key}" if key else base


def _pose_record(manifest: dict, drivers: dict | None) -> dict[str, Any]:
    """Resolve the pose: requested drivers, solved coordinates and issues."""
    from . import kinematics

    requested, source = _effective_drivers(manifest, drivers)
    evaluated = kinematics.evaluate(manifest, drivers)
    issues = list(evaluated.get("issues") or [])
    return {
        "drivers": requested,
        "drivers_source": source,
        "coordinates": dict(evaluated.get("coordinates") or {}),
        "issues": issues,
        "valid": not issues,
    }


def _measure_dependencies(query: dict) -> list[str]:
    return [str(query[k]) for k in ("part", "a", "b") if query.get(k)]


def _finite_number(value: Any, what: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{what} must be a finite number, got {value!r}")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{what} must be finite, got {value!r}")
    return number


def _normalize_checks(checks: Any) -> list[dict]:
    """Normalize motion-review checks into ``{a, b, min_distance?, max_intersection_volume?}``."""
    if not isinstance(checks, list) or not checks:
        raise ValueError("motion review checks must be a non-empty list")
    normalized: list[dict] = []
    for index, check in enumerate(checks):
        if not isinstance(check, dict):
            raise ValueError(f"check {index} must be a dict")
        a = check.get("a")
        b = check.get("b")
        if not isinstance(a, str) or not a:
            raise ValueError(f"check {index} 'a' must be a non-empty instance id")
        if not isinstance(b, str) or not b:
            raise ValueError(f"check {index} 'b' must be a non-empty instance id")
        entry: dict[str, Any] = {"a": a, "b": b}
        if "min_distance" in check:
            value = _finite_number(check["min_distance"], f"check {index} 'min_distance'")
            if value < 0:
                raise ValueError(f"check {index} 'min_distance' must be non-negative")
            entry["min_distance"] = value
        if "max_intersection_volume" in check:
            value = _finite_number(
                check["max_intersection_volume"], f"check {index} 'max_intersection_volume'"
            )
            if value < 0:
                raise ValueError(f"check {index} 'max_intersection_volume' must be non-negative")
            entry["max_intersection_volume"] = value
        normalized.append(entry)
    return normalized


def _review_dependencies(manifest: dict, checks: list[dict], samples: list[dict]) -> list[str]:
    """Return the conservative dependency set for a sampled-pose review.

    Every relation and default driver in the manifest is included because a
    scene default can change a pose without appearing in the samples/checks;
    this keeps the small-scene invalidation baseline correct without touching
    the store.
    """
    dependencies: set[str] = set()
    for relation in manifest.get("relations") or []:
        if isinstance(relation, dict) and relation.get("id"):
            dependencies.add(str(relation["id"]))
    for joint_id in (manifest.get("drivers") or {}):
        dependencies.add(str(joint_id))
    for check in checks:
        dependencies.add(check["a"])
        dependencies.add(check["b"])
    for sample in samples:
        for joint_id in (sample.get("drivers") or {}):
            dependencies.add(str(joint_id))
    return sorted(dependencies)


class Runtime:
    """Workbench runtime rooted at ``root``.

    The store database and all derived artifacts live under
    ``root/.mechanical``; the upstream AgentCAD workspace lives under
    ``root/upstream-agentcad``.
    """

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.mech_root = self.root / ".mechanical"
        self.store = Store(self.mech_root)
        self.artifacts_root = self.mech_root / "artifacts"
        self.upstream_root = self.root / "upstream-agentcad"

    # ------------------------------------------------------------------
    # Projects / context / library
    # ------------------------------------------------------------------

    def project(self, action: str, name: str | None = None, project_id: str | None = None) -> Any:
        """``create``, ``list`` or ``get`` a project."""
        if action == "create":
            if not name:
                raise ValueError("project create requires a name")
            return self.store.create_project(name, project_id=project_id)
        if action == "list":
            return self.store.projects()
        if action == "get":
            if not project_id:
                raise ValueError("project get requires a project_id")
            return self.store.get_project(project_id)
        raise ValueError(f"unknown project action {action!r}; expected create, list or get")

    def list_projects(self) -> list[dict]:
        return self.store.projects()

    def context(
        self,
        project_id: str,
        scope_id: str | None = None,
        depth: int = 1,
        limit: int = 20,
    ) -> dict:
        return self.store.context(project_id, scope_id=scope_id, depth=depth, limit=limit)

    def library(self, project_id: str | None = None, query: str = "", limit: int = 20) -> list[dict]:
        return self.store.library(project_id=project_id, query=query, limit=limit)

    # ------------------------------------------------------------------
    # Build / import
    # ------------------------------------------------------------------

    def build(
        self,
        project_id: str,
        source_path: str | Path,
        expected_revision: Any = None,
        message: str = "",
    ) -> dict:
        """Build native geometry from an agent-authored source and import it.

        Artifacts are written under ``artifacts/<project>/<build-id>/`` where
        Each build receives a fresh directory: helper/dependency edits must not
        overwrite geometry referenced by an earlier immutable revision.
        """
        source_path = Path(source_path).resolve()
        if not source_path.is_file():
            raise FileNotFoundError(f"source file not found: {source_path}")

        source_hash = _hash_file(source_path)
        build_id = f"build-{source_hash[:12]}-{uuid.uuid4().hex[:12]}"
        output_dir = self.artifacts_root / project_id / build_id

        manifest = backend.build_scene(source_path, output_dir)
        # Preserve the authored program alongside its geometry, including local
        # Python dependencies used by the backend cache fingerprint.
        for relative in manifest.get("metadata", {}).get("source", {}).get("local_files", []):
            original = (source_path.parent / relative).resolve()
            if original.is_relative_to(source_path.parent) and original.is_file():
                target = output_dir / "source" / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(original, target)
        for lib_file in manifest.get("metadata", {}).get("source", {}).get("library_files", []):
            original = Path(lib_file["path"]).resolve()
            if original.is_file():
                target = output_dir / "source" / "_library" / lib_file["relative"]
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(original, target)
        result = self.store.import_scene(
            project_id,
            manifest,
            source_hash=source_hash,
            message=message or f"build {source_path.name}",
            expected_revision=expected_revision,
        )
        revision = result["revision"]

        manifest_path = output_dir / "manifest.json"
        metadata = manifest.get("metadata") or {}
        build_info = {
            "build_id": build_id,
            "output_dir": str(output_dir),
            "manifest_path": str(manifest_path),
            "source_path": str(source_path),
            "source_hash": source_hash,
            "cache_key": metadata.get("cache_key"),
            "assembly_step": metadata.get("assembly_step"),
        }

        self.store.record_artifact(project_id, revision, "build", str(output_dir), build_info)
        self.store.record_artifact(project_id, revision, "manifest", str(manifest_path), {"build_id": build_id})
        assembly_step = metadata.get("assembly_step")
        if assembly_step:
            self.store.record_artifact(project_id, revision, "assembly", assembly_step, {"build_id": build_id})
        for definition in manifest.get("definitions", []):
            for key, kind in (("step", "step"), ("stl", "stl")):
                path = definition.get(key)
                if path:
                    self.store.record_artifact(
                        project_id, revision, kind, path, {"definition_id": definition.get("id"), "build_id": build_id}
                    )
        self.store.record_state(project_id, revision, "build", build_info)
        self._event(project_id, "build", "build", revision, inputs={"source_hash": source_hash, "expected_revision": expected_revision},
                    status="pass", evidence={"manifest_path": str(manifest_path), "message": message or f"build {source_path.name}", "changed": len(result["changed"]), "invalidated": len(result["invalidated"])})

        return {
            "ok": True,
            "project_id": project_id,
            "revision": revision,
            "build_id": build_id,
            "source_path": str(source_path),
            "source_hash": source_hash,
            "manifest_path": str(manifest_path),
            "output_dir": str(output_dir),
            "manifest": {
                "schema": manifest.get("schema"),
                "backend": metadata.get("backend"),
                "cache_key": metadata.get("cache_key"),
                "assembly_step": assembly_step,
                "definition_count": len(manifest.get("definitions", [])),
                "instance_count": len(manifest.get("instances", [])),
                "relation_count": len(manifest.get("relations", [])),
            },
            "changed": result["changed"],
            "invalidated": result["invalidated"],
        }

    # ------------------------------------------------------------------
    # Motion
    # ------------------------------------------------------------------

    def motion(
        self,
        project_id: str,
        inputs: Any,
        label: str | None = None,
        expected_revision: Any = None,
        render_frames: list[int] | None = None,
        render_format: str = "png",
    ) -> dict:
        """Sample motion, persist a trajectory and record evidence.

        Structural/motion errors record an ``error`` check and re-raise; a
        limit violation is recorded as ``fail``, never as ``pass``.
        """
        revision = self._current_revision(project_id, expected_revision)
        manifest = self.store.scene(project_id, revision)["scene"]
        samples_spec = _normalize_inputs(inputs)
        if not (label or "").strip():
            # Without a caller label, the identity is the inputs themselves so
            # different sweeps never overwrite each other's evidence.
            payload = json.dumps(samples_spec, sort_keys=True, ensure_ascii=False, default=repr)
            label = "motion-" + hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]
        safe_label = _safe_label(label, "motion")
        build_info = self._build_info(project_id, revision)
        output_dir = Path(build_info["output_dir"])

        try:
            samples = backend.sample_motion(manifest, samples_spec)
        except Exception as exc:
            summary = {"sample_count": len(samples_spec), "issue_count": 1, "error": str(exc)}
            self.store.record_check(project_id, revision, f"motion:{safe_label}", "error", summary)
            self.store.record_state(project_id, revision, f"motion:{safe_label}", {"status": "error", "summary": summary})
            raise

        summary = _summarize_motion(samples)
        summary["coverage"] = {
            "mode": "sampled_ideal_kinematics",
            "checked": ["joint_transforms", "transmission_relations", "joint_limits"],
            "collision": "not_checked",
            "forces_contact": "not_checked",
        }
        status = "pass" if summary["issue_count"] == 0 else "fail"

        records = [
            {
                "t": sample["t"],
                "drivers": sample.get("drivers", {}),
                "coordinates": sample.get("coordinates", {}),
                "poses": sample.get("poses", {}),
                "issues": sample.get("issues", []),
            }
            for sample in samples
        ]
        trajectory = {
            "project_id": project_id,
            "revision": revision,
            "label": safe_label,
            "created_at": _now(),
            "inputs": samples_spec,
            "samples": records,
            "summary": summary,
        }
        trajectories_dir = output_dir / "trajectories"
        trajectories_dir.mkdir(parents=True, exist_ok=True)
        trajectory_path = trajectories_dir / f"{safe_label}-{revision}.json"
        trajectory_path.write_text(json.dumps(trajectory, indent=2, ensure_ascii=False), encoding="utf-8")

        rendered: list[str] = []
        if render_frames:
            if render_format not in _MOTION_FRAME_FORMATS:
                raise ValueError(f"render_format must be one of {_MOTION_FRAME_FORMATS}")
            frames_dir = trajectories_dir / f"{safe_label}-{revision}-frames"
            frames_dir.mkdir(parents=True, exist_ok=True)
            for frame_index in render_frames:
                if not isinstance(frame_index, int) or not 0 <= frame_index < len(samples):
                    raise ValueError(f"render frame index {frame_index!r} out of range")
                sample = samples[frame_index]
                frame_path = frames_dir / f"frame_{frame_index:04d}.png"
                render_result = backend.render_scene(
                    manifest,
                    frame_path,
                    drivers=sample.get("drivers"),
                    view="iso",
                )
                rendered.append(render_result["output_path"])
            if render_format == "gif" and rendered:
                gif_path = trajectories_dir / f"{safe_label}-{revision}.gif"
                self._frames_to_gif(rendered, gif_path)
                rendered = [str(gif_path)]

        self.store.record_artifact(
            project_id,
            revision,
            "trajectory",
            str(trajectory_path),
            {"label": safe_label, "status": status, "summary": summary, "frames": rendered},
        )
        state = self.store.record_state(
            project_id,
            revision,
            f"motion:{safe_label}",
            {"status": status, "summary": summary, "trajectory_path": str(trajectory_path), "frames": rendered},
        )
        check = self.store.record_check(
            project_id,
            revision,
            f"motion:{safe_label}",
            status,
            {"summary": summary, "trajectory_path": str(trajectory_path), "frames": rendered},
        )
        self._event(project_id, "motion", "motion", revision, inputs={"inputs": samples_spec},
                    status=status, coverage=summary["coverage"],
                    evidence={"trajectory_path": str(trajectory_path), "label": safe_label, "issue_count": summary["issue_count"]})
        return {
            "ok": True,
            "project_id": project_id,
            "revision": revision,
            "label": safe_label,
            "status": status,
            "summary": summary,
            "trajectory_path": str(trajectory_path),
            "rendered_frames": rendered,
            "check": check,
            "state": state,
        }

    @staticmethod
    def _frames_to_gif(frame_paths: list[str], gif_path: Path) -> None:
        try:
            from PIL import Image as PILImage

            images = [PILImage.open(frame_path) for frame_path in frame_paths]
            first, *rest = images
            first.save(
                str(gif_path),
                save_all=True,
                append_images=rest,
                duration=200,
                loop=0,
                format="GIF",
            )
        except ImportError as exc:  # pragma: no cover - Pillow is a declared dependency
            raise RuntimeError("Pillow is required to render a motion GIF") from exc

    # ------------------------------------------------------------------
    # Measure
    # ------------------------------------------------------------------

    def measure(self, project_id: str, query: dict, drivers: dict | None = None, log_event: bool = True) -> dict:
        """Measure actual posed geometry and record a check for the revision."""
        revision = self._current_revision(project_id)
        manifest = self.store.scene(project_id, revision)["scene"]
        requested, _ = _effective_drivers(manifest, drivers)
        check_id = _measure_check_id(query if isinstance(query, dict) else {}, requested)
        dependencies = _measure_dependencies(query) if isinstance(query, dict) else []
        try:
            pose = _pose_record(manifest, drivers)
            result = dict(backend.measure_scene(manifest, query, drivers))
        except Exception as exc:
            error = {"ok": False, "error": {"type": type(exc).__name__, "message": str(exc)},
                     "pose": {"drivers": requested}}
            self.store.record_check(project_id, revision, check_id, "error", error, dependencies)
            raise

        result["pose"] = pose
        if result.get("type") == "interference" and result.get("status") == "interfering":
            status = "fail"
        elif result.get("status") in ("ok", "clear", "touching"):
            status = "pass"
        else:
            status = "error"
        issues = list(result.get("issues") or []) or pose["issues"]
        if issues:
            # The solver clamped/adjusted the requested pose: whatever was
            # measured is not the pose that was asked for, so it is no pass.
            result["issues"] = issues
            pose["valid"] = False
            if status == "pass":
                status = "fail"
            if status == "fail":
                result["status_reason"] = "invalid_pose"

        check = self.store.record_check(project_id, revision, check_id, status, result, dependencies)
        if log_event:
            self._event(project_id, "measure", "measure", revision, inputs={"query": query, "drivers": drivers},
                        status=status, evidence={"check_id": check_id, "pose_valid": pose["valid"]})
        return {
            "ok": status != "error",
            "project_id": project_id,
            "revision": revision,
            "measurement": result,
            "check": check,
        }

    # ------------------------------------------------------------------
    # Visual refinement tools (independent photo / Blender workflows)
    # ------------------------------------------------------------------

    def measure_batch(self, project_id: str, queries: Any, drivers: dict | None = None, purpose: str | None = None) -> dict:
        '''Run many measurements as one sweep: every check is still recorded, but the trajectory gets a single summary event.'''
        if not isinstance(queries, list) or not queries:
            raise ValueError('measure_batch requires a non-empty list of queries')
        revision = self._current_revision(project_id)
        items = []
        counts: dict[str, int] = {}
        worst: dict[str, float | None] = {'max_intersection_volume': None, 'min_distance': None}
        for query in queries:
            try:
                out = self.measure(project_id, query, drivers=drivers, log_event=False)
                status = out['check']['status']
                measurement = out['measurement']
                volume = measurement.get('intersection_volume')
                if volume is not None and (worst['max_intersection_volume'] is None or float(volume) > worst['max_intersection_volume']):
                    worst['max_intersection_volume'] = float(volume)
                distance = measurement.get('distance')
                if distance is not None and (worst['min_distance'] is None or float(distance) < worst['min_distance']):
                    worst['min_distance'] = float(distance)
                items.append({'query': query, 'status': status})
            except Exception as exc:  # noqa: BLE001
                status = 'error'
                items.append({'query': query, 'status': 'error', 'error': str(exc)})
            counts[status] = counts.get(status, 0) + 1
        overall = 'error' if counts.get('error') else ('fail' if counts.get('fail') else 'pass')
        self._event(project_id, 'measure_batch', 'measure_batch', revision, inputs={'queries': queries, 'drivers': drivers},
                    status=overall, evidence={'purpose': purpose, 'counts': counts, 'worst': worst, 'query_count': len(queries)})
        return {'ok': True, 'project_id': project_id, 'revision': revision, 'status': overall, 'counts': counts, 'worst': worst, 'items': items}

    def reference(self, action: str, spec: dict) -> dict:
        """Run a photo-reference action (register/fit/compare) in a fresh artifact dir."""
        return self._visual_action("reference", action, spec)

    def refine(self, action: str, spec: dict) -> dict:
        """Run native editing, preview, or a reference feedback session in a fresh artifact dir.

        An optional ``project_id`` in the spec binds feedback trial/review to that project's event log.
        Without it nothing is logged and behaviour is unchanged.
        """
        project_id = spec.get('project_id') if isinstance(spec, dict) else None
        clean = {k: v for k, v in spec.items() if k != 'project_id'} if isinstance(spec, dict) else spec
        result = self._visual_action('refine', action, clean)
        if project_id and action == 'feedback' and clean.get('operation') in ('trial', 'review'):
            self._feedback_event(project_id, clean, result)
        return result

    def _feedback_event(self, project_id: str, spec: dict, result: dict) -> None:
        """Log a feedback trial/review; a review is paired with the latest opposite decision of the same session."""
        try:
            operation = spec['operation']
            session = str(spec.get('session_path', ''))
            inner = result.get('result') or {}
            if operation == 'trial':
                self._event(project_id, 'trial', 'refine', inputs={'session': session, 'intent': spec.get('intent'), 'edit': spec.get('edit') or spec.get('candidate_path')},
                            status='pending', evidence={'session_path': session, 'trial_id': inner.get('trial_id')})
                return
            decision = spec.get('decision')
            observations = spec.get('observations') or {}
            structured = bool(observations.get('metrics'))
            evidence = {'session_path': session, 'trial_id': spec.get('trial_id')}
            review = inner.get('last_review') or {}
            evidence.update({key: review[key] for key in ('acceptance', 'measurement', 'override') if key in review})
            pair_of = None
            for event in reversed(self.store.events(project_id, kind='review', limit=1000)):
                if event['evidence'].get('session_path') == session and event['decision'] != decision:
                    pair_of = event['id']
                    break
            self._event(project_id, 'review', 'refine', inputs={'session': session, 'trial_id': spec.get('trial_id'), 'decision': decision, 'observations': observations},
                        coverage={'observations': 'structured' if structured else 'unverified_free_text', 'scope': 'local_edit_not_whole_asset'},
                        evidence=evidence, decision=decision, pair_of=pair_of)
        except Exception:  # noqa: BLE001
            logging.getLogger('mechharness').exception('feedback event write failed')

    def _visual_action(self, module_name: str, action: str, spec: dict) -> dict:
        if not isinstance(action, str) or not action:
            raise ValueError(f"{module_name} requires a non-empty action")
        if not isinstance(spec, dict):
            raise ValueError(f"{module_name} spec must be a dict")
        output_dir = self.mech_root / "visual" / f"{action}-{uuid.uuid4().hex}"
        if module_name == "reference":
            from . import reference as module
            result = module.reference_action(action, spec, output_dir)
        elif module_name == "refine":
            from . import refine as module
            result = module.refinement_action(action, spec, output_dir)
        else:
            raise ValueError(f"unknown visual module {module_name!r}")
        if not isinstance(result, dict):
            raise ValueError(f"{module_name}.{action} must return a dict")
        return {
            "ok": True,
            "action": action,
            "module": module_name,
            "output_dir": str(output_dir),
            "result": result,
        }

    # ------------------------------------------------------------------
    # Motion review
    # ------------------------------------------------------------------

    def review_motion(
        self,
        project_id: str,
        inputs: Any,
        checks: Any,
        expected_revision: Any = None,
    ) -> dict:
        """Review per-pair collision/clearance at the supplied sampled poses.

        The current revision is read once and never promoted: the manifest and
        the recorded artifact/check are bound to that same revision.
        """
        revision = self._current_revision(project_id, expected_revision)
        manifest = self.store.scene(project_id, revision)["scene"]
        samples_spec = _normalize_inputs(inputs)
        if not samples_spec:
            raise ValueError("motion review requires at least one motion sample")
        normalized_checks = _normalize_checks(checks)
        dependencies = _review_dependencies(manifest, normalized_checks, samples_spec)

        label_payload = json.dumps(
            {"inputs": samples_spec, "checks": normalized_checks},
            sort_keys=True,
            ensure_ascii=False,
        )
        label = f"review_motion:{hashlib.sha256(label_payload.encode('utf-8')).hexdigest()[:12]}"

        build_info = self._build_info(project_id, revision)
        run_id = uuid.uuid4().hex
        output_dir = Path(build_info["output_dir"]) / "motion_reviews" / label.split(":", 1)[1] / run_id
        context = {"project_id": project_id, "revision": revision, "check_id": label, "run_id": run_id}

        from . import motion_review

        try:
            result = motion_review.review_motion(
                manifest, samples_spec, normalized_checks, output_dir, context=context
            )
        except Exception as exc:
            error = {"ok": False, "error": {"type": type(exc).__name__, "message": str(exc)}}
            self.store.record_check(project_id, revision, label, "error", error, dependencies)
            self.store.record_state(project_id, revision, label, {"status": "error", "error": error})
            raise

        compact = {
            "status": result["status"],
            "summary": result["summary"],
            "evidence_path": result["evidence_path"],
            "coverage": result.get("coverage", "sampled_poses_only"),
            "revision": revision,
            "check_id": label,
            "run_id": run_id,
        }
        artifact = self.store.record_artifact(
            project_id,
            revision,
            "motion_review",
            result["evidence_path"],
            {"status": result["status"], "summary": result["summary"]},
        )
        check = self.store.record_check(
            project_id,
            revision,
            label,
            result["status"],
            compact,
            dependencies,
        )
        state = self.store.record_state(
            project_id,
            revision,
            label,
            {"status": result["status"], "summary": result["summary"], "evidence_path": result["evidence_path"]},
        )
        self._event(project_id, "review_motion", "review_motion", revision,
                    inputs={"inputs": samples_spec, "checks": normalized_checks}, status=result["status"],
                    coverage=result.get("coverage", "sampled_poses_only"),
                    evidence={"evidence_path": result["evidence_path"], "check_id": label, "run_id": run_id})
        return {
            "ok": True,
            "project_id": project_id,
            "revision": revision,
            "check_id": label,
            "run_id": run_id,
            "status": result["status"],
            "summary": result["summary"],
            "evidence_path": result["evidence_path"],
            "coverage": result.get("coverage", "sampled_poses_only"),
            "check": check,
            "state": state,
            "artifact": artifact,
        }

    def engineering(self, action: str, spec: dict, project_id: str | None = None,
                    expected_revision: int | None = None) -> dict:
        """Run a particular engineering review with explicit evidence coverage."""
        if not isinstance(spec, dict):
            raise ValueError("engineering spec must be an object")
        if action == "library":
            from . import mechanism_library

            return mechanism_library.action(spec.get("operation", "search"),
                                            {k: v for k, v in spec.items() if k != "operation"})
        if action not in {"geometry", "geometry_3d", "trajectory", "swept_clearance", "plan_clearance", "pin_fit",
                          "static_load", "mobility", "axis_fit", "blender_conservation"}:
            raise ValueError("unknown engineering action")
        if project_id is None and (action in {"trajectory", "swept_clearance", "plan_clearance", "pin_fit", "static_load", "mobility"}
                                   or expected_revision is not None):
            raise ValueError(f"{action} requires project_id for a revision-bound review")

        revision = self._current_revision(project_id, expected_revision) if project_id is not None else None
        payload = json.dumps(spec, sort_keys=True, ensure_ascii=False, allow_nan=False)
        label = f"engineering:{action}:{hashlib.sha256(payload.encode('utf-8')).hexdigest()[:12]}"
        run_id = uuid.uuid4().hex
        directory = self.mech_root / "engineering" / action / run_id
        directory.mkdir(parents=True)
        manifest = self.store.scene(project_id, revision)["scene"] if revision is not None else {}
        context = {"project_id": project_id, "revision": revision, "check_id": label, "run_id": run_id}
        if action == "geometry":
            from .geometry_review import geometry_review

            result = geometry_review(spec, directory)
            views = result["views"]
            overlay = next((part["overlay_path"] for view in views for part in view["parts"]
                            if part.get("overlay_path") and part["status"] == "fail"), None)
            if overlay is None:
                overlay = next((part["overlay_path"] for view in views for part in view["parts"] if part.get("overlay_path")), None)
            result["summary"] = {"views": [{"id": view["id"], "status": view["status"]} for view in views],
                                 "overlay_path": overlay}
            result["coverage"] = {"geometry": "aligned_2d_masks_and_landmarks", "calibration": "per_view"}
        elif action == "trajectory":
            from .trajectory_review import review_trajectory

            result = review_trajectory(manifest, _normalize_inputs(spec["inputs"]), _normalize_checks(spec["checks"]),
                                       directory, options=spec.get("options"), observed_frames=spec.get("observed_frames"),
                                       transition_id=spec.get("transition_id"), context=context)
        elif action == "pin_fit":
            from .pin_fit import review_pin_fit

            result = review_pin_fit(manifest, spec)
        elif action == "geometry_3d":
            from .geometry_3d import geometry_review_3d

            result = geometry_review_3d(spec, directory)
        elif action == "blender_conservation":
            from .blender_conservation import review_blender_conservation

            result = review_blender_conservation(spec, directory)
        elif action == "swept_clearance":
            from .swept_clearance import review_swept_clearance

            result = review_swept_clearance(manifest, spec, directory)
        elif action == "plan_clearance":
            from .swept_clearance import plan_clearance

            result = plan_clearance(manifest, spec, directory)
        elif action == "static_load":
            from .static_load import review_static_load

            result = review_static_load(manifest, spec, directory)
        elif action == "mobility":
            from .mobility import review_mobility

            result = review_mobility(manifest, spec)
        else:
            from .axis_fit import fit_revolute_axis

            result = fit_revolute_axis(spec)

        evidence = directory / "engineering.json"
        evidence.write_text(json.dumps({"schema": "mechharness.engineering/v1", "context": context,
                                        "action": action, "inputs": spec, "review": result},
                                       ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
        status = "not_checked" if result["status"] == "diagnostic" else result["status"]
        compact = {"ok": status != "error", **context, "action": action, "status": status,
                   "summary": result.get("summary", {}), "coverage": result.get("coverage", {}),
                   "evidence_path": str(evidence)}
        if revision is not None:
            dependencies = sorted({entry["id"] for key in ("definitions", "instances", "relations", "mates", "modes", "transitions")
                                   for entry in manifest.get(key, []) if "id" in entry})
            self.store.record_artifact(project_id, revision, "engineering", str(evidence), {"action": action, "status": status})
            self.store.record_check(project_id, revision, label, status, compact, dependencies)
            self._event(project_id, "engineering", action, revision, inputs=spec, status=status,
                        coverage=compact["coverage"], evidence={"evidence_path": str(evidence), "check_id": label})
        return compact

    # ------------------------------------------------------------------
    # Observe / render
    # ------------------------------------------------------------------

    def observe(
        self,
        project_id: str,
        drivers: dict | None = None,
        view: str | dict = "iso",
        highlight: Any = None,
    ) -> dict:
        """Render the actual native tessellation to a PNG and record the artifact."""
        revision = self._current_revision(project_id)
        manifest = self.store.scene(project_id, revision)["scene"]
        build_info = self._build_info(project_id, revision)
        output_dir = Path(build_info["output_dir"])
        renders_dir = output_dir / "renders"
        renders_dir.mkdir(parents=True, exist_ok=True)

        view_name = view if isinstance(view, str) else "custom"
        output_path = renders_dir / f"observe-{_safe_label(view_name, 'view')}-{uuid.uuid4().hex[:8]}.png"

        pose = _pose_record(manifest, drivers)
        result = backend.render_scene(manifest, output_path, drivers=drivers, view=view, highlight=highlight)
        issues = list(result.get("issues") or []) or pose["issues"]
        # A render of a clamped pose shows a pose nobody asked for.
        status = "fail" if issues else "pass"
        artifact = self.store.record_artifact(
            project_id,
            revision,
            "render",
            result["output_path"],
            {"view": view, "framing": result.get("framing"), "highlight": highlight, "triangles": result.get("triangles"),
             "drivers": pose["drivers"], "drivers_source": pose["drivers_source"],
             "coordinates": pose["coordinates"], "issues": issues, "status": status},
        )
        self._event(project_id, "observe", "observe", revision, inputs={"view": view, "drivers": drivers, "highlight": highlight},
                    status=status, evidence={"render_path": result["output_path"], "triangles": result.get("triangles"),
                                             "issue_count": len(issues)})
        return {
            "ok": True,
            "project_id": project_id,
            "revision": revision,
            "status": status,
            "issues": issues,
            "render": result,
            "artifact": artifact,
        }

    # ------------------------------------------------------------------
    # Revisions / tasks
    # ------------------------------------------------------------------

    def revision(
        self,
        project_id: str,
        action: str,
        before: Any = None,
        after: Any = None,
        expected_revision: Any = None,
    ) -> dict:
        """``info`` / ``list`` / ``diff`` / ``restore`` revision operations."""
        if action == "info":
            snapshot = self.store.scene(project_id)
            return {
                "ok": True,
                "project_id": project_id,
                "current_revision": snapshot["revision"],
                "snapshot": snapshot,
            }
        if action == "list":
            return {"ok": True, "project_id": project_id, "revisions": self._list_revisions(project_id)}
        if action == "diff":
            if before is None:
                raise ValueError("revision diff requires 'before'")
            result = self.store.diff(project_id, int(before), int(after) if after is not None else None)
            result["ok"] = True
            return result
        if action == "restore":
            if before is None:
                raise ValueError("revision restore requires 'before' (the revision to restore)")
            result = self.store.restore(project_id, int(before), expected_revision=expected_revision)
            result["ok"] = True
            return result
        raise ValueError(f"unknown revision action {action!r}; expected info, list, diff or restore")

    def _list_revisions(self, project_id: str) -> list[dict]:
        current = self.store.get_project(project_id)["current_revision"]
        conn = sqlite3.connect(self.store.db_path)
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute(
                "SELECT id, parent_revision, kind, message, source_hash, created_at"
                " FROM revisions WHERE project_id = ? ORDER BY id",
                (project_id,),
            ).fetchall()
        finally:
            conn.close()
        return [
            {
                "revision": row["id"],
                "parent_revision": row["parent_revision"],
                "kind": row["kind"],
                "message": row["message"],
                "source_hash": row["source_hash"],
                "created_at": row["created_at"],
                "current": row["id"] == current,
            }
            for row in rows
        ]

    def tasks(self, project_id: str, action: str, task_id: str | None = None, payload: Any = None) -> Any:
        if action == "put":
            if not task_id:
                raise ValueError("tasks put requires task_id")
            return self.store.put_task(project_id, task_id, payload)
        if action == "list":
            return self.store.tasks(project_id)
        if action == "get":
            for task in self.store.tasks(project_id):
                if task["task_id"] == task_id:
                    return task
            raise KeyError(f"unknown task {task_id!r} for project {project_id!r}")
        raise ValueError(f"unknown tasks action {action!r}; expected put, list or get")

    # ------------------------------------------------------------------
    # Upstream AgentCAD (real stdio MCP)
    # ------------------------------------------------------------------

    def upstream(self, action: str, query: str | None = None, name: str | None = None, arguments: dict | None = None) -> dict:
        """Synchronous wrapper for :meth:`upstream_async` (short-lived session)."""
        return asyncio.run(self.upstream_async(action, query=query, name=name, arguments=arguments))

    async def upstream_async(
        self,
        action: str,
        query: str | None = None,
        name: str | None = None,
        arguments: dict | None = None,
    ) -> dict:
        """Run a real AgentCAD stdio MCP call in the discovery profile."""
        from mcp import ClientSession
        from mcp.client.stdio import StdioServerParameters, stdio_client

        action = (action or "status").strip()
        self.upstream_root.mkdir(parents=True, exist_ok=True)

        python = os.environ.get("MECHHARNESS_UPSTREAM_PYTHON") or sys.executable
        params = StdioServerParameters(
            command=python,
            args=["-m", "agentcad.mcp_server"],
            env={
                "AGENTCAD_ROOT": str(self.upstream_root),
                "AGENTCAD_TOOL_PROFILE": "discovery",
                "AGENTCAD_VIEWER": "0",
            },
            cwd=str(self.root),
        )

        async with stdio_client(params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()

                if action == "status":
                    tools = await session.list_tools()
                    status_result = await session.call_tool(
                        "call_tool",
                        {"name": "agentcad_status", "arguments": {"label": query or "mechharness"}},
                    )
                    return {
                        "ok": True,
                        "action": "status",
                        "server": "agentcad",
                        "workspace": str(self.upstream_root),
                        "tools": [tool.name for tool in tools.tools],
                        "status": self._extract_call_result(status_result),
                    }

                if action == "list":
                    tools = await session.list_tools()
                    return {
                        "ok": True,
                        "action": "list",
                        "tools": [
                            {
                                "name": tool.name,
                                "description": tool.description,
                                "input_schema": tool.inputSchema,
                            }
                            for tool in tools.tools
                        ],
                    }

                if action == "search":
                    search_result = await session.call_tool(
                        "search_tools", {"query": query or "", "limit": int(arguments.get("limit", 3)) if arguments else 3}
                    )
                    return {"ok": True, "action": "search", "query": query or "", "result": self._extract_call_result(search_result)}

                if action == "schema":
                    if not name:
                        raise ValueError("upstream schema requires 'name'")
                    schema_result = await session.call_tool("tool_schema", {"name": name})
                    return {"ok": True, "action": "schema", "name": name, "result": self._extract_call_result(schema_result)}

                if action == "call":
                    if not name:
                        raise ValueError("upstream call requires 'name'")
                    call_result = await session.call_tool(
                        "call_tool", {"name": name, "arguments": arguments or {}}
                    )
                    return {"ok": True, "action": "call", "name": name, "result": self._extract_call_result(call_result)}

                raise ValueError(f"unknown upstream action {action!r}; expected status, list, search, schema or call")

    @staticmethod
    def _extract_call_result(result: Any) -> Any:
        """Return the useful payload of a client ``CallToolResult`` faithfully."""
        if result is None:
            return None
        structured = getattr(result, "structuredContent", None)
        if structured is not None:
            return structured
        content = getattr(result, "content", None)
        if content is None:
            return result

        blocks: list[Any] = []
        for block in content:
            block_type = getattr(block, "type", None)
            if block_type == "text":
                text = getattr(block, "text", "")
                try:
                    blocks.append(json.loads(text))
                except (TypeError, ValueError):
                    blocks.append({"type": "text", "text": text})
            elif block_type == "image":
                data = getattr(block, "data", "") or ""
                # Preserve native image content, bounded to keep responses small.
                blocks.append(
                    {
                        "type": "image",
                        "mimeType": getattr(block, "mimeType", "image/png"),
                        "data_base64": data[:200_000],
                        "truncated": len(data) > 200_000,
                    }
                )
            else:
                blocks.append({"type": block_type})
        if len(blocks) == 1 and isinstance(blocks[0], dict) and blocks[0].get("type") not in ("text", "image"):
            return blocks[0]
        return blocks

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def mode(self, project_id: str, action: str, mode_id: str | None = None, transition_id: str | None = None, drivers: dict | None = None) -> dict:
        '''Mode queries and mate checks for a transforming mechanism; checks are recorded against the current revision.'''
        from . import modes as _modes

        revision = self._current_revision(project_id)
        scene = self.store.scene(project_id, revision)['scene']
        info = _modes.validate_modes(scene)
        if action == 'list':
            return {'ok': True, 'project_id': project_id, 'revision': revision, 'mates': sorted(info['mates']),
                    'modes': {k: {'mates': sorted(v['mates']), 'drivers': v['drivers']} for k, v in info['modes'].items()},
                    'transitions': {k: {'from': t['from'], 'to': t['to'], 'steps': t.get('steps') or []} for k, t in info['transitions'].items()}}
        if action == 'graph':
            if not mode_id:
                raise ValueError('mode graph requires mode_id')
            return {'ok': True, 'project_id': project_id, 'revision': revision, **_modes.connection_graph(scene, mode_id)}
        if action == 'conservation':
            result = _modes.check_conservation(scene)
            dependencies = [i['id'] for i in scene.get('instances') or []] + sorted(info['mates'])
            check = self.store.record_check(project_id, revision, 'mode:conservation', result['status'], result, dependencies)
            self._event(project_id, 'mode', 'mode', revision, inputs={'action': action}, status=result['status'], coverage=result['coverage'], evidence={'check_id': 'mode:conservation'})
            return {'ok': True, 'project_id': project_id, 'revision': revision, 'action': action, 'result': result, 'check': check}
        trace = None
        if action == 'transition':
            if transition_id not in info['transitions']:
                raise ValueError('unknown transition %r' % (transition_id,))
            transition = info['transitions'][transition_id]
            active = set(info['modes'][transition['from']]['mates'])
            trace = []
            for index, step in enumerate(transition.get('steps') or []):
                release, engage = sorted(step.get('release') or []), sorted(step.get('engage') or [])
                active = (active - set(release)) | set(engage)
                trace.append({'step': index, 'release': release, 'engage': engage, 'active': sorted(active)})
            target = transition['to']
        elif action == 'check':
            if not mode_id:
                raise ValueError('mode check requires mode_id')
            target = mode_id
        else:
            raise ValueError('unknown mode action %r; expected list, graph, check or transition' % (action,))
        check_id = 'mode:' + target
        owners = sorted({_modes._owner(info['mates'][m][side]) for m in info['modes'][target]['mates'] for side in ('a', 'b')})
        dependencies = owners + sorted(info['modes'][target]['mates'])
        try:
            result = _modes.check_mates(scene, target, drivers)
        except Exception as exc:
            error = {'ok': False, 'error': {'type': type(exc).__name__, 'message': str(exc)}}
            self.store.record_check(project_id, revision, check_id, 'error', error, dependencies)
            raise
        check = self.store.record_check(project_id, revision, check_id, result['status'], result, dependencies)
        self._event(project_id, 'mode', 'mode', revision, inputs={'action': action, 'target': target, 'transition': transition_id, 'drivers': drivers},
                    status=result['status'], coverage=result['coverage'], evidence={'check_id': check_id})
        return {'ok': True, 'project_id': project_id, 'revision': revision, 'action': action, 'target_mode': target, 'steps': trace, 'result': result, 'check': check}

    def trajectory(self, project_id: str, action: str, revision: int | None = None, kind: str | None = None, limit: int = 200) -> dict:
        '''Query or export the recorded trajectory events of a project.'''
        if action not in ('query', 'export'):
            raise ValueError('unknown trajectory action %r; expected query or export' % (action,))
        events = self.store.events(project_id, revision=revision, kind=kind, limit=limit)
        if action == 'query':
            return {'ok': True, 'project_id': project_id, 'count': len(events), 'events': events}
        out_dir = self.mech_root / 'trajectories' / _safe_label(project_id, 'project')
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / ('events-' + uuid.uuid4().hex[:8] + '.jsonl')
        path.write_text(''.join(json.dumps(e, ensure_ascii=False, sort_keys=True) + '\n' for e in events), encoding='utf-8')
        return {'ok': True, 'project_id': project_id, 'count': len(events), 'path': str(path)}

    def _event(self, project_id: str, kind: str, tool: str, revision: int | None = None, **fields: Any) -> dict | None:
        """Append a trajectory event. The log is auxiliary: a write failure is logged, never raised."""
        try:
            return self.store.record_event(project_id, kind, tool, revision=revision, **fields)
        except Exception:  # noqa: BLE001
            logging.getLogger("mechharness").exception("event log write failed for %s", tool)
            return None

    def _current_revision(self, project_id: str, expected_revision: Any = None) -> int:
        current = self.store.get_project(project_id)["current_revision"]
        if current is None:
            raise ValueError(f"project {project_id!r} has no revision yet")
        if expected_revision is not None and int(expected_revision) != current:
            raise ValueError(f"expected_revision {expected_revision} does not match current_revision {current}")
        return current

    def _build_info(self, project_id: str, revision: int) -> dict[str, Any]:
        """The recorded build of ``revision``; never a fabricated location.

        ``build`` records it and ``restore`` carries it over from the restored
        revision.  A revision without one (e.g. imported straight into the
        store) has no build directory to bind derived evidence to.
        """
        for state in self.store.states(project_id, revision):
            if state["name"] == "build":
                return state["payload"]
        raise ValueError(
            f"revision {revision} of project {project_id!r} has no build state; "
            "build the source (or restore a built revision) before motion/observe"
        )
