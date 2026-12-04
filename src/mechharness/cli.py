"""Command line interface for the mechanical harness.

``python -m mechharness --root PATH <command>`` prints a single JSON envelope
on stdout; diagnostics go to stderr.  JSON-valued options accept either inline
JSON or a path to a JSON file (``motion`` reads a motion-input JSON file).
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any

logger = logging.getLogger("mechharness")


def _load_json(value: str | None, what: str) -> Any:
    if value is None:
        return None
    text = value.strip()
    try:
        return json.loads(text)
    except ValueError:
        candidate = Path(value)
        if candidate.is_file():
            try:
                return json.loads(candidate.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                raise ValueError(f"cannot read {what} file {value}: {exc}") from exc
        raise ValueError(f"invalid {what} JSON or file path: {value}") from None


def _emit(payload: dict) -> int:
    print(json.dumps(payload, ensure_ascii=False))
    return 0


def _fail(exc: Exception) -> int:
    print(json.dumps({"ok": False, "error": {"type": type(exc).__name__, "message": str(exc)}}, ensure_ascii=False))
    return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mechharness",
        description="Mechanical workbench: native geometry, motion, measure, render and revisions.",
        epilog="本地工作台入口为 mechharness workbench。",
    )
    parser.add_argument("--root", required=True, help="Workspace root; the store lives under ROOT/.mechanical")
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging on stderr")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="Initialize the workspace store and optionally create a project")
    p.add_argument("--name", help="Project name to create during init")
    p.add_argument("--project-id", help="Explicit project id for the created project")

    p = sub.add_parser("list", help="List projects")

    p = sub.add_parser("context", help="Compact local context for a project")
    p.add_argument("--project-id", required=True)
    p.add_argument("--scope-id")
    p.add_argument("--depth", type=int, default=1)
    p.add_argument("--limit", type=int, default=20)

    p = sub.add_parser("build", help="Build native geometry from an agent-authored source file")
    p.add_argument("--project-id", required=True)
    p.add_argument("--source", required=True, help="Path to a Python source file defining build()")
    p.add_argument("--expected-revision", type=int)
    p.add_argument("--message", default="")

    p = sub.add_parser("measure", help="Measure actual posed geometry")
    p.add_argument("--project-id", required=True)
    p.add_argument("--query", required=True, help='Inline JSON or file, e.g. {"type":"distance","a":"a","b":"b"}')
    p.add_argument("--drivers", help="Inline JSON or file of joint drivers")

    p = sub.add_parser("motion", help="Sample motion over a range of inputs")
    p.add_argument("--project-id", required=True)
    p.add_argument("--inputs", required=True, help="JSON file (or inline) of [{t, drivers}] samples or {range: ...}")
    p.add_argument("--label")

    p = sub.add_parser("review-motion", help="Review sampled-pose collision/clearance for instance pairs")
    p.add_argument("--project-id", required=True)
    p.add_argument("--inputs", required=True, help="JSON file (or inline) of [{t, drivers}] samples or {range: ...}")
    p.add_argument("--checks", required=True, help="JSON file (or inline) of [{a, b, min_distance?, max_intersection_volume?}]")
    p.add_argument("--expected-revision", type=int)

    p = sub.add_parser("reference", help="Photo-reference tool (register/fit/compare)")
    p.add_argument("--action", required=True, choices=["register", "fit", "compare"])
    p.add_argument("--spec", required=True, help="Inline JSON or file of the action spec")

    p = sub.add_parser("refine", help="Native Blender editing and reference feedback")
    p.add_argument("--action", required=True, choices=["inspect", "move", "render", "edit", "preview", "feedback"])
    p.add_argument("--spec", required=True, help="Inline JSON or file of the action spec")

    p = sub.add_parser("engineering", help="Run a Jaeger engineering check or query the mechanism library")
    p.add_argument("--action", required=True, choices=["geometry", "geometry_3d", "trajectory", "swept_clearance",
                                                      "plan_clearance", "pin_fit", "static_load", "mobility", "axis_fit",
                                                      "blender_conservation", "library"])
    p.add_argument("--spec", required=True, help="JSON spec file or inline JSON")
    p.add_argument("--project-id")
    p.add_argument("--expected-revision", type=int)
    p.add_argument("--require-pass", action="store_true", help="Return exit status 2 unless the verdict is pass")

    p = sub.add_parser("observe", help="Render the actual geometry to a PNG")
    p.add_argument("--project-id", required=True)
    p.add_argument("--drivers", help="Inline JSON or file of joint drivers")
    p.add_argument("--view", default="iso")
    p.add_argument("--view-spec", help="Inline JSON or file specifying fixed orthographic framing")
    p.add_argument("--highlight", help="Instance id to highlight")

    p = sub.add_parser("revision", help="Revision operations")
    p.add_argument("--project-id", required=True)
    p.add_argument("--action", required=True, choices=["info", "list", "diff", "restore"])
    p.add_argument("--before", type=int)
    p.add_argument("--after", type=int)
    p.add_argument("--expected-revision", type=int)

    p = sub.add_parser("tasks", help="Task records")
    p.add_argument("--project-id", required=True)
    p.add_argument("--action", required=True, choices=["put", "list", "get"])
    p.add_argument("--task-id")
    p.add_argument("--payload", help="Inline JSON or file")

    p = sub.add_parser("upstream", help="Call the real AgentCAD MCP server")
    p.add_argument("--action", default="status", choices=["status", "list", "search", "schema", "call"])
    p.add_argument("--query")
    p.add_argument("--name", help="Tool name for schema/call")
    p.add_argument("--arguments", help="Inline JSON or file of tool arguments")

    p = sub.add_parser("serve", help="Run the mechanical MCP server on stdio")

    return parser


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["workbench"]:
        from .workbench import main as workbench_main

        return workbench_main(argv[1:])

    from .runtime import Runtime

    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
        stream=sys.stderr,
    )
    runtime = Runtime(args.root)
    command = args.command

    try:
        if command == "init":
            if args.name:
                project = runtime.project("create", name=args.name, project_id=args.project_id)
                return _emit({"ok": True, "command": command, "root": str(runtime.root), "store": str(runtime.store.db_path), "project": project})
            return _emit({"ok": True, "command": command, "root": str(runtime.root), "store": str(runtime.store.db_path)})

        if command == "list":
            projects = runtime.list_projects()
            return _emit({"ok": True, "command": command, "projects": projects, "count": len(projects)})

        if command == "context":
            result = runtime.context(args.project_id, scope_id=args.scope_id, depth=args.depth, limit=args.limit)
            return _emit({"ok": True, "command": command, **result})

        if command == "build":
            result = runtime.build(args.project_id, args.source, expected_revision=args.expected_revision, message=args.message)
            return _emit({"ok": True, "command": command, **result})

        if command == "measure":
            query = _load_json(args.query, "query")
            drivers = _load_json(args.drivers, "drivers")
            result = runtime.measure(args.project_id, query, drivers=drivers)
            return _emit({"ok": True, "command": command, **result})

        if command == "motion":
            inputs = _load_json(args.inputs, "motion inputs")
            result = runtime.motion(args.project_id, inputs, label=args.label)
            return _emit({"ok": True, "command": command, **result})

        if command == "review-motion":
            inputs = _load_json(args.inputs, "review motion inputs")
            checks = _load_json(args.checks, "review motion checks")
            result = runtime.review_motion(
                args.project_id, inputs, checks, expected_revision=args.expected_revision
            )
            return _emit({"ok": True, "command": command, **result})

        if command == "reference":
            spec = _load_json(args.spec, "reference spec")
            result = runtime.reference(args.action, spec)
            return _emit({"ok": True, "command": command, **result})

        if command == "refine":
            spec = _load_json(args.spec, "refine spec")
            result = runtime.refine(args.action, spec)
            return _emit({"ok": True, "command": command, **result})

        if command == "engineering":
            result = runtime.engineering(args.action, _load_json(args.spec, "engineering spec"),
                                         args.project_id, args.expected_revision)
            _emit({"ok": True, "command": command, **result})
            if args.require_pass and result.get("status") != "pass":
                return 2
            return 0 if result.get("ok", True) else 1

        if command == "observe":
            drivers = _load_json(args.drivers, "drivers")
            view = args.view if args.view_spec is None else _load_json(args.view_spec, "view spec")
            result = runtime.observe(args.project_id, drivers=drivers, view=view, highlight=args.highlight)
            return _emit({"ok": True, "command": command, **result})

        if command == "revision":
            result = runtime.revision(
                args.project_id, args.action, before=args.before, after=args.after, expected_revision=args.expected_revision
            )
            return _emit({"ok": True, "command": command, **result})

        if command == "tasks":
            payload = _load_json(args.payload, "payload")
            result = runtime.tasks(args.project_id, args.action, task_id=args.task_id, payload=payload)
            if isinstance(result, list):
                return _emit({"ok": True, "command": command, "tasks": result, "count": len(result)})
            return _emit({"ok": True, "command": command, **result})

        if command == "upstream":
            arguments = _load_json(args.arguments, "arguments")
            result = runtime.upstream(args.action, query=args.query, name=args.name, arguments=arguments)
            return _emit({"ok": True, "command": command, **result})

        if command == "serve":
            from . import mcp_server

            mcp_server.serve(args.root)
            return 0

        raise ValueError(f"unknown command {command!r}")
    except Exception as exc:  # noqa: BLE001
        logger.exception("command %s failed", command)
        return _fail(exc)


if __name__ == "__main__":
    raise SystemExit(main())
