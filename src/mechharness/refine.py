"""Native Blender local refinement tools (wrapper; never imports ``bpy``).

The geometry and rendering work happens in :mod:`mechharness.blender_worker`,
which the real Blender binary runs in ``--background --factory-startup``.  This
module only locates Blender, marshals a compact JSON request, runs the hidden
Blender process with a timeout, and returns results with hashes and provenance.

Public API: ``refinement_action(action, spec, output_dir) -> dict``.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

# Windows install locations checked after spec/env/PATH, newest first.
_BLENDER_WIN_KNOWN: tuple[Path, ...] = (
    Path("C:/Program Files/Blender Foundation/Blender 4.5/blender.exe"),
    Path("C:/Program Files/Blender Foundation/Blender 4.4/blender.exe"),
    Path("C:/Program Files/Blender Foundation/Blender 4.3/blender.exe"),
)


def find_blender_executable(spec: Dict[str, Any] | None = None) -> Path:
    """Locate the Blender executable.

    Resolution order: ``spec["blender_executable"]``, environment variable
    ``MECHHARNESS_BLENDER``, ``PATH``, then known Windows install paths.
    """
    candidates: List[Path] = []
    spec = spec or {}
    explicit = spec.get("blender_executable")
    if explicit:
        candidates.append(Path(explicit))
    env = os.environ.get("MECHHARNESS_BLENDER")
    if env:
        candidates.append(Path(env))
    for name in ("blender", "blender.exe"):
        found = shutil.which(name)
        if found:
            candidates.append(Path(found))
    candidates.extend(_BLENDER_WIN_KNOWN)

    seen: set[str] = set()
    for candidate in candidates:
        try:
            path = candidate.expanduser().resolve()
        except OSError:
            continue
        if str(path) in seen:
            continue
        seen.add(str(path))
        if path.is_file():
            return path
    raise FileNotFoundError(
        "Blender not found; set spec['blender_executable'] or MECHHARNESS_BLENDER, "
        "or put blender.exe on PATH."
    )


def _worker_path() -> Path:
    return Path(__file__).with_name("blender_worker.py")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _tail(path: Path, limit: int = 40) -> str:
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return "<unreadable log>"
    return "\n".join(lines[-limit:])


def _guard_candidate(output_dir: Path, blend_path: Path) -> None:
    """Refuse any move whose output would overwrite the input or evidence."""
    candidate = (output_dir / "candidate.blend").resolve()
    source = blend_path.resolve()
    if candidate == source:
        raise ValueError(
            f"refusing to overwrite input blend: candidate path {str(candidate)!r} "
            f"resolves to the input blend {str(source)!r}"
        )
    if candidate.exists():
        raise FileExistsError(
            f"refusing to overwrite existing candidate blend {str(candidate)!r}"
        )


def _validate_action(action: Any) -> str:
    if action not in ("inspect", "move", "render", "edit", "preview", "feedback"):
        raise ValueError(f"unknown refinement action {action!r}")
    return action


def refinement_action(action: str, spec: dict, output_dir: Any) -> dict:
    """Run a Blender refinement action and return a compact JSON-serializable dict.

    ``output_dir`` is a caller-provided directory (outside the repository for
    the runtime); Blender logs, the request, edit.json, candidate.blend and
    render.png are written there.  The input blend is never overwritten.
    """
    if not isinstance(spec, dict):
        raise TypeError("spec must be a dict")
    action = _validate_action(action)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    if action == "feedback":
        from .feedback import feedback_action
        return feedback_action(spec, output_dir)

    blend_path = Path(spec.get("blend_path") or "")
    if not blend_path.is_file():
        raise FileNotFoundError(f"blend_path is not a readable file: {str(blend_path)!r}")

    if action == "render":
        camera_path = Path(spec.get("camera_path") or "")
        if not camera_path.is_file():
            raise FileNotFoundError(f"camera_path is not a readable file: {str(camera_path)!r}")

    if action in ("move", "edit"):
        _guard_candidate(output_dir, blend_path)

    blender = find_blender_executable(spec)

    timeout = spec.get("timeout")
    if not isinstance(timeout, (int, float)) or not timeout > 0:
        timeout = 300.0
    timeout = float(timeout)

    request = {
        "action": action,
        "spec": dict(spec),
        "output_dir": str(output_dir.resolve()),
    }
    request_path = output_dir / f"request-{action}.json"
    request_path.write_text(json.dumps(request, ensure_ascii=False), encoding="utf-8")
    result_path = output_dir / "result.json"
    log_path = output_dir / f"blender-{action}.log"
    result_path.unlink(missing_ok=True)

    command = [
        str(blender),
        "--background",
        "--factory-startup",
        "--python-exit-code", "1",
        "--python",
        str(_worker_path()),
        "--",
        str(request_path),
    ]

    run_kwargs: Dict[str, Any] = {
        "stdout": None,  # replaced below
        "stderr": subprocess.STDOUT,
        "stdin": subprocess.DEVNULL,
        "timeout": timeout,
    }
    if os.name == "nt":
        run_kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW

    try:
        with open(log_path, "wb") as log:
            run_kwargs["stdout"] = log
            proc = subprocess.run(command, **run_kwargs)
    except subprocess.TimeoutExpired as exc:
        raise TimeoutError(
            f"Blender {action} timed out after {timeout:g}s; log: {log_path}"
        ) from exc

    result: dict | None = None
    if result_path.is_file():
        try:
            result = json.loads(result_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            result = None

    if result is None:
        raise RuntimeError(
            f"Blender {action} failed (return code {proc.returncode}); no result written. "
            f"Log tail:\n{_tail(log_path)}"
        )

    if result.get("status") == "error":
        error = result.get("error", {})
        message = error.get("message") if isinstance(error, dict) else str(error)
        raise RuntimeError(
            f"Blender {action} reported an error: {message}\nLog tail:\n{_tail(log_path)}"
        )

    if proc.returncode != 0:
        raise RuntimeError(
            f"Blender {action} exited with non-zero return code {proc.returncode} "
            f"after writing a result; log tail:\n{_tail(log_path)}"
        )

    result.setdefault("output_dir", str(output_dir.resolve()))
    result.setdefault("log_path", str(log_path))
    return result


if __name__ == "__main__":  # pragma: no cover - small diagnostic entry point
    import argparse

    parser = argparse.ArgumentParser(description="Run a Blender refinement action")
    parser.add_argument("action", choices=["inspect", "move", "render", "edit", "preview", "feedback"])
    parser.add_argument("spec_json", help="Inline JSON or path to a JSON spec file")
    parser.add_argument("output_dir")
    args = parser.parse_args()

    raw = args.spec_json.strip()
    try:
        spec = json.loads(raw)
    except ValueError:
        spec = json.loads(Path(raw).read_text(encoding="utf-8"))
    print(json.dumps(refinement_action(args.action, spec, args.output_dir), ensure_ascii=False, indent=2))
