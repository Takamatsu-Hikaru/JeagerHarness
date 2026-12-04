"""Generate per-project MCP client configs for the mechanical harness.

Usage::

    python scripts/configure_clients.py ROOT --output-dir DIR [--project-id ID]

For every project in ``ROOT`` this writes, into ``DIR``:

* ``codex/<project>.toml``       -- Codex config mounting both the mechanical
                                    server and the real AgentCAD server, both run
                                    by the configured D: python, with tools
                                    pre-approved and geometry-sized timeouts.
* ``claude/<project>.mcp.json``  -- Claude Code ``.mcp.json`` for the same
                                    stdio servers.

Pass ``--catalog PATH`` to add the read-only craft catalog to both.

Plus one shared ``codex-exec-config.json`` (``-c`` key=value overrides) for the
campaign runner: ``gpt-6.1-terra``, high reasoning, service tier default,
OpenAI provider and the saved ChatGPT auth.

No global user configuration is touched; everything is written under
``--output-dir``.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

#: The exact interpreter the harness and upstream AgentCAD are installed under.
DEFAULT_PYTHON = (Path(__file__).resolve().parents[2] / "runtime/venv/Scripts/python.exe").as_posix()

MECH_SERVER = "mechanical"
AGENTCAD_SERVER = "agentcad"
# OpenBLAS reserves ~32 MB of commit per thread and defaults to one thread per
# core; clients keep one server set per session, which exhausts commit memory.
THREAD_LIMITS = {"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"}


def _toml_env_lines() -> list[str]:
    return [f"{key} = {_toml_str(value)}" for key, value in THREAD_LIMITS.items()]


def _toml_str(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _codex_toml(root: str, python: str, project_id: str, catalog: str | None = None) -> str:
    root_fwd = root.replace("\\", "/")
    upstream_root = f"{root_fwd}/upstream-agentcad"
    lines = [
        "# Codex MCP configuration for mechanical harness project",
        f"# project_id = {project_id}",
        "",
        f"[mcp_servers.{MECH_SERVER}]",
        f"command = {_toml_str(python)}",
        f"args = [{_toml_str('-m')}, {_toml_str('mechharness.mcp_server')}, {_toml_str('--root')}, {_toml_str(root)}]",
        "required = true",
        'default_tools_approval_mode = "approve"',
        "startup_timeout_sec = 120",
        "tool_timeout_sec = 300",
        "",
        f"[mcp_servers.{MECH_SERVER}.env]",
        *_toml_env_lines(),
        "",
        f"[mcp_servers.{AGENTCAD_SERVER}]",
        f"command = {_toml_str(python)}",
        f"args = [{_toml_str('-m')}, {_toml_str('agentcad.mcp_server')}]",
        "required = true",
        'default_tools_approval_mode = "approve"',
        "startup_timeout_sec = 120",
        "tool_timeout_sec = 300",
        "",
        f"[mcp_servers.{AGENTCAD_SERVER}.env]",
        f"AGENTCAD_ROOT = {_toml_str(upstream_root)}",
        'AGENTCAD_TOOL_PROFILE = "discovery"',
        'AGENTCAD_VIEWER = "0"',
        *_toml_env_lines(),
        "",
    ]
    if catalog:
        args = ", ".join(_toml_str(arg) for arg in ("-m", "mechharness.craft_catalog", "--manifest", catalog))
        lines.extend([
            "[mcp_servers.craft_catalog]",
            f"command = {_toml_str(python)}",
            f"args = [{args}]",
            "",
            "[mcp_servers.craft_catalog.env]",
            *_toml_env_lines(),
            "",
        ])
    return "\n".join(lines)


def _claude_json(root: str, python: str, project_id: str, catalog: str | None = None) -> str:
    root_fwd = root.replace("\\", "/")
    config = {
        "mcpServers": {
            MECH_SERVER: {
                "command": python,
                "args": ["-m", "mechharness.mcp_server", "--root", root],
                "env": dict(THREAD_LIMITS),
            },
            AGENTCAD_SERVER: {
                "command": python,
                "args": ["-m", "agentcad.mcp_server"],
                "env": {
                    "AGENTCAD_ROOT": f"{root_fwd}/upstream-agentcad",
                    "AGENTCAD_TOOL_PROFILE": "discovery",
                    "AGENTCAD_VIEWER": "0",
                    **THREAD_LIMITS,
                },
            },
        }
    }
    if catalog:
        config["mcpServers"]["craft_catalog"] = {
            "command": python,
            "args": ["-m", "mechharness.craft_catalog", "--manifest", catalog],
            "env": dict(THREAD_LIMITS),
        }
    return json.dumps(config, indent=2, ensure_ascii=False) + "\n"


def _codex_exec_overrides() -> str:
    overrides = {
        "model": "gpt-6.1-terra",
        "model_reasoning_effort": "high",
        "service_tier": "default",
        "model_provider": "openai",
        "forced_login_method": "chatgpt",
    }
    cli_args = [item for key, value in overrides.items() for item in ("-c", f"{key}={json.dumps(value)}")]
    return json.dumps({"overrides": overrides, "cli_args": cli_args}, indent=2, ensure_ascii=False) + "\n"


def _projects(root: Path) -> list[str]:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    try:
        from mechharness.runtime import Runtime

        return [entry["id"] for entry in Runtime(root).list_projects()]
    except Exception:  # noqa: BLE001 - no store yet is not fatal
        return []


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate per-project MCP client configs")
    parser.add_argument("root", help="Workspace root (store lives under ROOT/.mechanical)")
    parser.add_argument("--output-dir", required=True, help="Directory to write generated configs")
    parser.add_argument("--project-id", help="Only generate for this project (default: every project)")
    parser.add_argument("--catalog", type=Path, help="Optional craft resource manifest for both clients")
    parser.add_argument("--python", default=os.environ.get("MECHHARNESS_PYTHON", DEFAULT_PYTHON),
                        help="Interpreter used to run the servers (defaults to the configured D: python)")
    args = parser.parse_args(argv)

    root = str(Path(args.root).resolve())
    catalog = args.catalog.resolve().as_posix() if args.catalog else None
    if catalog and not Path(catalog).is_file():
        parser.error(f"Catalog manifest not found: {catalog}")
    output_dir = Path(args.output_dir).resolve()
    codex_dir = output_dir / "codex"
    claude_dir = output_dir / "claude"
    codex_dir.mkdir(parents=True, exist_ok=True)
    claude_dir.mkdir(parents=True, exist_ok=True)

    project_ids = [args.project_id] if args.project_id else _projects(Path(root))
    if not project_ids:
        project_ids = ["default"]

    written: list[str] = []
    for project_id in project_ids:
        codex_path = codex_dir / f"{project_id}.toml"
        codex_path.write_text(_codex_toml(root, args.python, project_id, catalog), encoding="utf-8")
        written.append(str(codex_path))

        claude_path = claude_dir / f"{project_id}.mcp.json"
        claude_path.write_text(_claude_json(root, args.python, project_id, catalog), encoding="utf-8")
        written.append(str(claude_path))

    exec_path = output_dir / "codex-exec-config.json"
    exec_path.write_text(_codex_exec_overrides(), encoding="utf-8")
    written.append(str(exec_path))

    print(json.dumps({"ok": True, "root": root, "projects": project_ids, "files": written}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
