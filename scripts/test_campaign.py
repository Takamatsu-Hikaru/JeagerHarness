"""Background Codex test campaign scheduler for the mechanical harness.

A single scheduler owns a campaign directory under ``runs/<campaign>/`` and
dispatches the configured cases sequentially:

* one exclusive file lock so only one scheduler runs per campaign;
* a ``STOP`` file that pauses dispatch before the next case;
* durable ``campaign.json`` state plus an append-only ``results.jsonl``;
* one bounded, detached Codex run per case (``CREATE_NO_WINDOW``), with its
  config, model request, stdout JSONL, stderr and final answer preserved;
* a deterministic verifier run after each case (``verify_case.py``);
* a provider/adapter failure stops dispatch, while a valid task failure is
  kept and the next case proceeds.

The configured task list lives in ``tasks/mechanical-v1.json``.  This module is
also imported by the unit tests, so all decision logic (flag parsing, selection,
reconciliation, MCP/Codex command construction) stays pure and testable; no real
LLM is launched here and nothing is committed to Git.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
DEFAULT_TASKS = ROOT / "tasks" / "mechanical-v1.json"
DEFAULT_HINTS = ROOT / "docs" / "WORKFLOW_HINTS.md"

CASE_STATUSES = (
    "pending",
    "running",
    "passed",
    "failed",
    "infra_error",
    "stopped",
    "skipped",
)

#: Statuses that already have a terminal result and are not re-dispatched
#: unless ``--rerun`` is given.
_TERMINAL = ("passed", "failed", "infra_error")

#: Windows process creation flags.
_CREATE_NO_WINDOW = 0x08000000
_CREATE_NEW_PROCESS_GROUP = 0x00000200
_DETACHED_PROCESS = 0x00000008

#: Infra keywords used to distinguish a provider/adapter failure (which stops
#: dispatch) from a normal task failure (which is kept and the queue proceeds).
_INFRA_KEYWORDS = (
    "authentication",
    "unauthorized",
    "auth",
    "credential",
    "login",
    "provider",
    "adapter",
    "rate_limit",
    "rate limit",
    "429",
    "401",
    "403",
    "500",
    "502",
    "503",
    "504",
    "connection",
    "network",
    "refused",
    "unreachable",
    "not found: model",
    "model_not_found",
    "service_tier",
    "forced_login_method",
)


# ---------------------------------------------------------------------------
# Small pure helpers
# ---------------------------------------------------------------------------


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _toml_str(value: str) -> str:
    """JSON-escape a string for use inside a TOML basic string literal."""
    return json.dumps(value, ensure_ascii=True)


def _toml_value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, str):
        return _toml_str(value)
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(_toml_value(v) for v in value) + "]"
    if isinstance(value, dict):
        return "{" + ",".join(f"{_toml_str(k)}={_toml_value(v)}" for k, v in value.items()) + "}"
    raise TypeError(f"cannot render {value!r} as TOML")


def _forward(path: Path) -> str:
    return str(path.resolve()).replace("\\", "/")


def _substitute(template: str, workspace: Path, python_exe: str) -> str:
    return (
        template.replace("${CASE_ROOT}", _forward(workspace))
        .replace("${PYTHON}", _forward(Path(python_exe)))
    )


def hash_files(paths: Iterable[Path]) -> Dict[str, str]:
    """Return ``{str(path): sha256}`` for every existing file in ``paths``."""
    out: Dict[str, str] = {}
    for path in sorted({Path(p) for p in paths}):
        if path.is_file():
            out[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    return out


def protected_files() -> List[Path]:
    """Runtime + verifier files whose mutation invalidates a trial."""
    files = sorted((ROOT / "src" / "mechharness").glob("*.py"))
    files += [
        SCRIPTS / "verify_case.py",
        SCRIPTS / "test_campaign.py",
    ]
    return files


# ---------------------------------------------------------------------------
# Config loading / selection / reconciliation
# ---------------------------------------------------------------------------


def load_tasks(path: Path = DEFAULT_TASKS) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def case_ids(tasks: Dict[str, Any]) -> List[str]:
    return [case["id"] for case in tasks.get("cases", [])]


def resolve_selection(
    tasks: Dict[str, Any],
    case: Optional[Sequence[str]] = None,
    cases: Optional[str] = None,
    pilot: bool = False,
) -> List[str]:
    """Resolve ``--case/--cases/--pilot`` to an ordered, de-duplicated id list."""
    known = case_ids(tasks)
    if not known:
        raise SystemExit("task list has no cases")

    selected: List[str] = []
    if case:
        selected.extend(case)
    if cases:
        selected.extend(part for part in cases.split(",") if part)
    if pilot:
        selected.extend(c["id"] for c in tasks["cases"] if c.get("pilot"))

    if selected:
        unknown = [cid for cid in selected if cid not in known]
        if unknown:
            raise SystemExit(f"unknown case id(s): {', '.join(unknown)}")
        # Preserve task-list order, drop duplicates.
        order = {cid: i for i, cid in enumerate(known)}
        return sorted(set(selected), key=lambda cid: order[cid])

    return list(known)


def reconcile(
    tasks: Dict[str, Any],
    state: Dict[str, Any],
    selection: Sequence[str],
    rerun: bool = False,
) -> List[Dict[str, str]]:
    """Return a dispatch plan of ``{"case_id", "action", "reason"}`` entries.

    ``action`` is ``run`` or ``skip``.  Terminal results are kept unless
    ``rerun`` is set; anything pending/stopped/skipped is re-dispatched.
    """
    cases = state.get("cases", {})
    plan: List[Dict[str, str]] = []
    for cid in selection:
        if rerun:
            status = cases.get(cid, {}).get("status")
            if status == "running":
                plan.append({"case_id": cid, "action": "skip", "reason": "running"})
            else:
                plan.append({"case_id": cid, "action": "run", "reason": "rerun"})
            continue
        status = cases.get(cid, {}).get("status", "pending")
        if status in _TERMINAL or status == "running":
            plan.append({"case_id": cid, "action": "skip", "reason": status})
        else:
            plan.append({"case_id": cid, "action": "run", "reason": status or "pending"})
    return plan


# ---------------------------------------------------------------------------
# Codex command construction (no subprocess is spawned here)
# ---------------------------------------------------------------------------


def mcp_inline_toml(spec: Dict[str, Any], workspace: Path, python_exe: str) -> str:
    """Render one MCP server config as a TOML inline table for ``-c``."""
    parts: List[str] = []
    command = _substitute(spec.get("command", "${PYTHON}"), workspace, python_exe)
    parts.append(f"command={_toml_str(command)}")
    args = [_substitute(a, workspace, python_exe) for a in spec.get("args", [])]
    parts.append(f"args=[{','.join(_toml_str(a) for a in args)}]")
    env = spec.get("env")
    if env:
        items = [
            f"{_toml_str(k)}={_toml_str(_substitute(v, workspace, python_exe))}"
            for k, v in env.items()
        ]
        parts.append("env={" + ",".join(items) + "}")
    for key in ("required", "default_tools_approval_mode", "startup_timeout_sec", "tool_timeout_sec"):
        if key in spec:
            parts.append(f"{key}={_toml_value(spec[key])}")
    return "{" + ",".join(parts) + "}"


def build_codex_argv(
    case: Dict[str, Any],
    tasks: Dict[str, Any],
    workspace: Path,
    prompt: str,
    codex_exe: str,
    python_exe: str,
    last_message_path: Optional[str] = None,
) -> List[str]:
    """Build the full ``codex exec`` argv, preserving the exact model settings.

    Only config keys validated against the native Codex binary are emitted here:
    the exact model/effort/tier/login keys, MCP server inline tables (with the
    per-server ``required``/``default_tools_approval_mode``/``startup_timeout_sec``/
    ``tool_timeout_sec`` fields), and the disable set (``hooks.enabled`` and the
    ``browser_use``/``computer_use``/``image_generation``/``plugins``/``apps``
    feature flags).  Native shell/read/edit/view_image are always available in
    ``exec`` and are listed in ``tasks.tools.allow_native`` for documentation.
    """
    cx = tasks["codex"]
    argv: List[str] = [codex_exe, cx.get("cli", "exec")]
    if cx.get("ignore_user_config", True):
        argv.append("--ignore-user-config")
    if cx.get("json_output", True):
        argv.append("--json")
    argv += ["--ephemeral", "--skip-git-repo-check"]
    argv += ["--sandbox", cx.get("sandbox", "danger-full-access")]
    argv += ["-c", f'approval_policy="{cx["approval_policy"]}"']
    argv += ["-m", cx["model"]]
    argv += ["-c", f'model_reasoning_effort="{cx["model_reasoning_effort"]}"']
    argv += ["-c", f'service_tier="{cx["service_tier"]}"']
    argv += ["-c", f'model_provider="{cx["model_provider"]}"']
    argv += ["-c", f'forced_login_method="{cx["forced_login_method"]}"']
    argv += ["-c", f'web_search="{cx["web_search"]}"']

    for name, spec in tasks.get("mcp_servers", {}).items():
        argv += ["-c", f"mcp_servers.{name}={mcp_inline_toml(spec, workspace, python_exe)}"]

    tools = tasks.get("tools", {})
    if tools.get("disable_hooks"):
        argv += ["-c", "hooks.enabled=false"]
    for feature in tools.get("disable_features", []):
        argv += ["-c", f"features.{feature}=false"]

    argv += ["-C", _forward(workspace)]
    if last_message_path:
        argv += ["-o", last_message_path]
    argv.append(prompt)
    return argv


def codex_exe() -> str:
    return os.environ.get("CODEX_APP_RUNTIME_CLI_PATH", "codex")


def python_exe(tasks: Dict[str, Any], override: Optional[str] = None) -> str:
    if override:
        return override
    env = os.environ.get("MECHHARNESS_PYTHON")
    if env:
        return env
    value = tasks.get("python", "python")
    return value.replace("${CRAFT_ROOT}", ROOT.parent.as_posix())


# ---------------------------------------------------------------------------
# Codex stdout JSONL parsing (actual MCP calls / images only, never file guesses)
# ---------------------------------------------------------------------------


def _walk(value: Any, hit: Dict[str, Any], seq: int = 0) -> None:
    if isinstance(value, dict):
        typ = value.get("type")
        name = value.get("name")
        if typ == "mcp_tool_call":
            server, tool = value.get("server"), value.get("tool")
            if server and tool:
                hit["calls"].append({"name": f"mcp__{server}__{tool}", "server": server,
                                     "status": value.get("status")})
        if typ == "command_execution":
            hit["calls"].append({"name": "shell", "server": None})
        if typ in ("function_call", "custom_tool_call") and isinstance(name, str):
            hit["calls"].append(
                {"name": name, "server": value.get("server") or value.get("mcp_server")}
            )
        if typ == "image" or (typ == "image_url" and isinstance(value.get("source"), str)):
            hit["images"] += 1
        error_text = value.get("error")
        if typ in ("error", "turn.failed") or value.get("is_error") is True or (isinstance(error_text, str) and error_text):
            hit["errors"].append(value)
            hit["error_seqs"].append(seq)
        if isinstance(value.get("usage"), dict):
            hit["usage"].append(value["usage"])
        model = value.get("model")
        if isinstance(model, str) and model:
            hit["models"].add(model)
        for child in value.values():
            _walk(child, hit, seq)
    elif isinstance(value, list):
        for child in value:
            _walk(child, hit, seq)


def parse_codex_jsonl(path: Path) -> Dict[str, Any]:
    """Parse a Codex ``--json`` stdout stream into an evidence summary.

    Only actual content blocks are counted: a tool call requires a recorded
    ``function_call``/``custom_tool_call`` event, and an image requires an
    ``image`` content block.  A path on disk never counts as an image.

    Transport errors are only treated as fatal infrastructure failures when
    they are not followed by a successful ``turn.completed``.  An error that
    precedes a completed turn was recovered from and is kept as a warning in
    ``recovered_errors`` instead of stopping dispatch.
    """
    hit: Dict[str, Any] = {
        "events": 0,
        "event_types": {},
        "calls": [],
        "images": 0,
        "errors": [],
        "error_seqs": [],
        "usage": [],
        "models": set(),
        "messages": [],
        "recovered_errors": [],
    }
    #: ``(seq, event_type)`` for terminal turn events, in stream order.
    turn_terminals: List[tuple[int, str]] = []
    seq = 0
    if path.is_file():
        with path.open("r", encoding="utf-8", errors="replace") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                hit["events"] += 1
                seq += 1
                event_type = str(event.get("type"))
                hit["event_types"][event_type] = (
                    hit["event_types"].get(event_type, 0) + 1
                )
                if event_type in ("turn.completed", "turn.failed"):
                    turn_terminals.append((seq, event_type))
                if event.get("type") == "message" and event.get("role") == "assistant":
                    hit["messages"].append(event)
                # Native Codex exec emits item.started + item.completed for
                # the same MCP call. Count completed calls exactly once.
                if event.get("type") == "item.completed" and event.get("item", {}).get("type") == "agent_message":
                    hit["messages"].append({"content": [{"type": "text", "text": event["item"].get("text", "")}]})
                if event.get("type") not in ("item.started", "item.updated"):
                    _walk(event, hit, seq)

    # Codex encodes the MCP server inside the tool name (``mcp__<server>__<tool>``);
    # the function_call event carries no separate ``server`` field.
    mcp_calls: List[Dict[str, Any]] = []
    for call in hit["calls"]:
        name = call.get("name") or ""
        if name.startswith("mcp__"):
            if not call.get("server"):
                rest = name[len("mcp__"):]
                call = dict(call, server=rest.split("__", 1)[0] if "__" in rest else rest)
            mcp_calls.append(call)
    hit["mcp_calls"] = mcp_calls
    hit["mcp_call_count"] = len(mcp_calls)
    hit["mcp_servers"] = sorted({c.get("server") for c in mcp_calls if c.get("server")})
    hit["tool_calls"] = [c for c in hit["calls"] if not (c.get("name") or "").startswith("mcp__")]
    hit["models"] = sorted(hit["models"])

    # An error is recovered only when a successful turn.completed follows it.
    # Errors after the last completed turn (or with no completed turn at all)
    # remain unrecovered and keep their infra classification, including a later
    # terminal error/turn.failed that follows an earlier completed turn.
    last_completed = max((s for s, t in turn_terminals if t == "turn.completed"), default=-1)
    recovered: List[Any] = []
    unrecovered: List[Any] = []
    for err, err_seq in zip(hit["errors"], hit["error_seqs"]):
        if err_seq < last_completed:
            recovered.append(err)
        else:
            unrecovered.append(err)
    hit["recovered_errors"] = recovered
    hit.pop("error_seqs", None)

    final_answer = ""
    if hit["messages"]:
        content = hit["messages"][-1].get("content") or []
        texts = []
        for block in content:
            if isinstance(block, dict) and block.get("type") in ("output_text", "text"):
                texts.append(block.get("text", ""))
            elif isinstance(block, str):
                texts.append(block)
        final_answer = "\n".join(t for t in texts if t)
    hit["final_answer"] = final_answer
    hit["infra_error"], hit["infra_reason"] = _detect_infra(hit, unrecovered)
    if turn_terminals and turn_terminals[-1][1] == "turn.failed":
        hit["infra_error"], hit["infra_reason"] = True, "turn.failed"
    return hit


def _detect_infra(hit: Dict[str, Any], errors: List[Any]) -> tuple[bool, Optional[str]]:
    blob = json.dumps(errors, ensure_ascii=False).lower()
    for keyword in _INFRA_KEYWORDS:
        if keyword in blob:
            return True, keyword
    # Mechanical prose often mentions connections, drivers or authorship.
    # Infrastructure classification requires actual error events, not prose.
    return False, None


# ---------------------------------------------------------------------------
# File lock (single scheduler per campaign)
# ---------------------------------------------------------------------------


class FileLock:
    """Cross-platform, non-blocking exclusive lock on one byte of a file."""

    def __init__(self, path: Path):
        self.path = path
        self._handle = None

    def acquire(self) -> bool:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        handle = open(self.path, "a+b")
        try:
            if os.name == "nt":
                import msvcrt

                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            handle.close()
            return False
        self._handle = handle
        return True

    def release(self) -> None:
        if self._handle is None:
            return
        try:
            if os.name == "nt":
                import msvcrt

                self._handle.seek(0)
                msvcrt.locking(self._handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(self._handle.fileno(), fcntl.LOCK_UN)
        finally:
            self._handle.close()
            self._handle = None

    def __enter__(self) -> "FileLock":
        if not self.acquire():
            raise SystemExit(f"campaign already locked: {self.path}")
        return self

    def __exit__(self, *exc: Any) -> None:
        self.release()


# ---------------------------------------------------------------------------
# Durable state helpers
# ---------------------------------------------------------------------------


def _atomic_write(path: Path, payload: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(payload, encoding="utf-8")
    os.replace(tmp, path)


def load_state(campaign_dir: Path) -> Dict[str, Any]:
    path = campaign_dir / "campaign.json"
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def save_state(campaign_dir: Path, state: Dict[str, Any]) -> None:
    state["updated_at"] = _now()
    _atomic_write(campaign_dir / "campaign.json", json.dumps(state, indent=2, ensure_ascii=False))


def append_result(campaign_dir: Path, record: Dict[str, Any]) -> None:
    with (campaign_dir / "results.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def stop_file(campaign_dir: Path) -> Path:
    return campaign_dir / "STOP"


# ---------------------------------------------------------------------------
# Workspace / attempt preparation
# ---------------------------------------------------------------------------


def prepare_workspace(
    case: Dict[str, Any],
    campaign_dir: Path,
    attempt: int,
    hints: str,
) -> Path:
    """Return the fresh workspace for ``attempt``, archiving any previous one."""
    case_dir = campaign_dir / case["id"]
    case_dir.mkdir(parents=True, exist_ok=True)
    workspace = case_dir / "workspace"
    if attempt > 1 and workspace.exists():
        archive = case_dir / f"workspace-attempt-{attempt - 1}"
        if archive.exists():
            archive = case_dir / f"workspace-attempt-{attempt - 1}-{int(time.time())}"
        workspace.rename(archive)

    workspace.mkdir(parents=True, exist_ok=True)
    (workspace / "upstream-agentcad").mkdir(parents=True, exist_ok=True)

    agends = [
        f"# {case.get('title', case['id'])} ({case['id']})\n",
        f"\nCampaign: mechanical-v1. This file is scoped to this case; see below for the generic workflow contract.\n",
        "\n## Task\n\n",
        case.get("prompt", "").strip() + "\n",
        "\n---\n\n",
        hints,
    ]
    (workspace / "AGENTS.md").write_text("".join(agends), encoding="utf-8")
    return workspace


def kill_tree(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    try:
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        else:
            proc.kill()
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Dispatch (runs one case's Codex process and verifies it)
# ---------------------------------------------------------------------------


def _verifier_to_case_status(status: str) -> str:
    """Map a ``verify_case`` status to a campaign case status."""
    return "passed" if status == "pass" else (status if status in CASE_STATUSES else "failed")


def dispatch_case(
    case: Dict[str, Any],
    tasks: Dict[str, Any],
    campaign_dir: Path,
    attempt: int,
    hints: str,
    codex: str,
    python: str,
    timeout_s: Optional[int] = None,
) -> Dict[str, Any]:
    workspace = prepare_workspace(case, campaign_dir, attempt, hints)
    log_dir = campaign_dir / case["id"] / "logs" / f"attempt-{attempt}"
    log_dir.mkdir(parents=True, exist_ok=True)

    prompt = case.get("prompt", "").strip()
    final_answer_path = log_dir / "final_answer.txt"
    argv = build_codex_argv(case, tasks, workspace, prompt, codex, python, str(final_answer_path))
    timeout_s = int(timeout_s or case.get("timeout_s") or tasks["defaults"]["timeout_s"])

    before = hash_files(protected_files())
    config = {
        "argv": argv,
        "model_request": {
            "model": tasks["codex"]["model"],
            "model_reasoning_effort": tasks["codex"]["model_reasoning_effort"],
            "service_tier": tasks["codex"]["service_tier"],
            "model_provider": tasks["codex"]["model_provider"],
            "forced_login_method": tasks["codex"]["forced_login_method"],
            "web_search": tasks["codex"]["web_search"],
            "approval_policy": tasks["codex"]["approval_policy"],
            "sandbox": tasks["codex"]["sandbox"],
        },
        "mcp_servers": tasks.get("mcp_servers", {}),
        "tools": tasks.get("tools", {}),
        "prompt": prompt,
        "workspace": _forward(workspace),
        "codex_exe": codex,
        "python_exe": python,
        "timeout_s": timeout_s,
        "protected_before": before,
    }
    (log_dir / "config.json").write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")
    (log_dir / "prompt.md").write_text(prompt, encoding="utf-8")

    stdout_path = log_dir / "stdout.jsonl"
    stderr_path = log_dir / "stderr.log"
    started_at = time.time()
    timed_out = False
    exit_code: Optional[int] = None

    creationflags = _CREATE_NO_WINDOW if os.name == "nt" else 0
    with stdout_path.open("wb") as out, stderr_path.open("wb") as err:
        proc = subprocess.Popen(
            argv,
            cwd=str(workspace),
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=err,
            creationflags=creationflags,
        )
        pid = proc.pid
        try:
            exit_code = proc.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            timed_out = True
            kill_tree(proc)
            try:
                exit_code = proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                exit_code = None

    finished_at = time.time()
    duration_s = round(finished_at - started_at, 2)
    after = hash_files(protected_files())
    mutation = before != after

    usage = parse_codex_jsonl(stdout_path)
    # Prefer Codex's own ``-o`` last-message file; fall back to the parsed stream.
    final_answer = ""
    if final_answer_path.is_file():
        final_answer = final_answer_path.read_text(encoding="utf-8", errors="replace")
    if not final_answer:
        final_answer = usage.get("final_answer", "")
        final_answer_path.write_text(final_answer, encoding="utf-8")
    usage["final_answer"] = final_answer
    usage_summary = {
        "events": usage["events"],
        "event_types": usage["event_types"],
        "mcp_call_count": usage["mcp_call_count"],
        "mcp_calls": usage["mcp_calls"],
        "mcp_servers": usage["mcp_servers"],
        "tool_calls": usage["tool_calls"],
        "images": usage["images"],
        "models": usage["models"],
        "usage": usage["usage"],
        "infra_error": usage["infra_error"],
        "infra_reason": usage["infra_reason"],
        "recovered_errors": usage["recovered_errors"],
    }
    (log_dir / "usage.json").write_text(json.dumps(usage_summary, indent=2, ensure_ascii=False), encoding="utf-8")

    record: Dict[str, Any] = {
        "campaign": tasks["campaign"],
        "case": case["id"],
        "attempt": attempt,
        "started_at": _now(),
        "finished_at": _now(),
        "duration_s": duration_s,
        "pid": pid,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "runtime_mutation": mutation,
        "workspace": _forward(workspace),
        "logs": _forward(log_dir),
        "usage": usage_summary,
    }

    # Provider/adapter failure: keep the record, mark infra_error, stop dispatch.
    if usage["infra_error"] or (exit_code not in (0,) and not timed_out):
        record["status"] = "infra_error"
        record["error"] = usage.get("infra_reason") or "codex exited without a message"
        return record

    # Normal task outcome: run the verifier against the actual workspace.
    from verify_case import verify_case  # local import keeps module importable in tests

    try:
        verification = verify_case(workspace, case_id=case["id"], tasks=tasks)
    except Exception as exc:  # verifier crash is an infra problem, not a pass/fail
        record["status"] = "infra_error"
        record["error"] = f"verifier crashed: {exc!r}"
        return record

    record["verification"] = verification
    status = verification.get("status", "failed")
    if mutation:
        verification["runtime_mutation"] = True
        if status == "pass":
            status = "failed"
            verification["note"] = "runtime/verifier files mutated during the trial"
    record["status"] = _verifier_to_case_status(status)
    return record


# ---------------------------------------------------------------------------
# Scheduler loop
# ---------------------------------------------------------------------------


def run_campaign(args: argparse.Namespace) -> int:
    tasks = load_tasks(Path(args.tasks))
    runs_root = Path(args.runs_root or tasks["defaults"].get("runs_root", "runs"))
    if not runs_root.is_absolute():
        runs_root = ROOT / runs_root
    campaign_dir = runs_root / tasks["campaign"]
    campaign_dir.mkdir(parents=True, exist_ok=True)

    selection = resolve_selection(tasks, args.case, args.cases, args.pilot)
    codex = args.codex or codex_exe()
    python = python_exe(tasks, args.python)
    hints = (Path(args.hints) if getattr(args, "hints", None) else DEFAULT_HINTS).read_text(encoding="utf-8")

    lock = FileLock(campaign_dir / "campaign.lock")
    with lock:
        state = load_state(campaign_dir)
        state.setdefault("campaign", tasks["campaign"])
        state.setdefault("created_at", _now())
        state.setdefault("cases", {})
        plan = reconcile(tasks, state, selection, bool(args.rerun))

        if args.verify_only:
            return _verify_only(campaign_dir, state, plan, tasks)

        stopped_early = False
        for item in plan:
            if item["action"] == "skip":
                continue
            cid = item["case_id"]
            if stop_file(campaign_dir).exists():
                for rest in plan[plan.index(item):]:
                    if rest["action"] == "run":
                        state["cases"].setdefault(rest["case_id"], {})["status"] = "stopped"
                save_state(campaign_dir, state)
                print(f"[{cid}] STOP file present; remaining cases marked stopped", flush=True)
                stopped_early = True
                break

            case = next(c for c in tasks["cases"] if c["id"] == cid)
            case_state = state["cases"].setdefault(cid, {"status": "pending", "attempt": 0, "history": []})
            case_state["status"] = "running"
            case_state["attempt"] = int(case_state.get("attempt", 0)) + 1
            attempt = case_state["attempt"]
            case_state["started_at"] = _now()
            save_state(campaign_dir, state)

            print(f"[{cid}] attempt {attempt} starting (pid will be emitted below)", flush=True)
            record = dispatch_case(
                case, tasks, campaign_dir, attempt, hints, codex, python, args.timeout
            )
            record["case"] = cid
            record["attempt"] = attempt

            case_state["status"] = record["status"]
            case_state["finished_at"] = _now()
            case_state["last_result"] = {
                "status": record["status"],
                "attempt": attempt,
                "exit_code": record.get("exit_code"),
                "timed_out": record.get("timed_out"),
                "runtime_mutation": record.get("runtime_mutation"),
            }
            case_state.setdefault("history", []).append(
                {k: record.get(k) for k in ("attempt", "status", "exit_code", "duration_s", "runtime_mutation")}
            )
            save_state(campaign_dir, state)
            append_result(campaign_dir, record)
            print(
                f"[{cid}] attempt {attempt} -> {record['status']} "
                f"(exit={record.get('exit_code')}, {record.get('duration_s')}s)",
                flush=True,
            )

            if record["status"] == "infra_error":
                print(
                    f"[{cid}] provider/adapter failure ({record.get('error')}); stopping dispatch",
                    flush=True,
                )
                for rest in plan[plan.index(item) + 1:]:
                    if rest["action"] == "run":
                        state["cases"].setdefault(rest["case_id"], {})["status"] = "skipped"
                save_state(campaign_dir, state)
                break

    return 0


def _verify_only(campaign_dir: Path, state: Dict[str, Any], plan: List[Dict[str, str]], tasks: Dict[str, Any]) -> int:
    from verify_case import verify_case

    cases = state.setdefault("cases", {})
    for item in plan:
        cid = item["case_id"]
        workspace = campaign_dir / cid / "workspace"
        if not (workspace / "deliverable.json").is_file():
            print(f"[{cid}] no deliverable.json; cannot verify", flush=True)
            continue
        case_state = cases.setdefault(cid, {"status": "pending", "attempt": 0, "history": []})
        attempt = int(case_state.get("attempt", 0))
        previous_status = case_state.get("status")
        previous_result = dict(case_state.get("last_result") or {})
        verification = verify_case(workspace, case_id=cid, tasks=tasks)
        status = _verifier_to_case_status(verification.get("status", "failed"))
        if previous_result.get("runtime_mutation") and status == "passed":
            status = "failed"
            verification["runtime_mutation"] = True
            verification["note"] = "The original trial mutated runtime/verifier files; re-verification cannot clear that condition."
        # Append the correction event first; the authoritative state is then
        # updated without rewriting any existing results.jsonl record.
        record = {
            "campaign": tasks["campaign"],
            "case": cid,
            "attempt": attempt,
            "status": status,
            "previous_status": previous_status,
            "verification": verification,
            "verify_only": True,
            "finished_at": _now(),
        }
        append_result(campaign_dir, record)

        case_state["status"] = status
        case_state["finished_at"] = _now()
        case_state["last_result"] = {
            **previous_result,
            "status": status,
            "attempt": attempt,
            "verify_only": True,
            "previous_status": previous_status,
        }
        case_state.setdefault("history", []).append(
            {
                "attempt": attempt,
                "status": status,
                "verify_only": True,
                "previous_status": previous_status,
            }
        )
        save_state(campaign_dir, state)
        print(f"[{cid}] verification -> {status} (was {previous_status})", flush=True)
    return 0


# ---------------------------------------------------------------------------
# Background start (detached process, CREATE_NO_WINDOW)
# ---------------------------------------------------------------------------


def start_background(args: argparse.Namespace) -> int:
    tasks = load_tasks(Path(args.tasks))
    runs_root = Path(args.runs_root or tasks["defaults"].get("runs_root", "runs"))
    if not runs_root.is_absolute():
        runs_root = ROOT / runs_root
    campaign_dir = runs_root / tasks["campaign"]
    campaign_dir.mkdir(parents=True, exist_ok=True)

    runner_log = campaign_dir / "runner.log"
    runner_err = campaign_dir / "runner.err.log"
    cmd = [
        python_exe(tasks, args.python),
        str(SCRIPTS / "test_campaign.py"),
        "run",
        "--tasks", str(Path(args.tasks)),
        "--runs-root", str(runs_root),
    ]
    if args.case:
        cmd += ["--case", *args.case]
    if args.cases:
        cmd += ["--cases", args.cases]
    if args.pilot:
        cmd.append("--pilot")
    if args.rerun:
        cmd.append("--rerun")
    if args.timeout is not None:
        cmd += ["--timeout", str(args.timeout)]
    if args.codex:
        cmd += ["--codex", args.codex]
    if args.python:
        cmd += ["--python", args.python]

    flags = 0
    if os.name == "nt":
        flags = _CREATE_NO_WINDOW | _DETACHED_PROCESS | _CREATE_NEW_PROCESS_GROUP
    with runner_log.open("wb") as out, runner_err.open("wb") as err:
        proc = subprocess.Popen(
            cmd,
            cwd=str(ROOT),
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=err,
            creationflags=flags,
        )

    print(
        json.dumps(
            {
                "pid": proc.pid,
                "campaign_dir": _forward(campaign_dir),
                "runner_log": _forward(runner_log),
                "runner_err_log": _forward(runner_err),
                "campaign_json": _forward(campaign_dir / "campaign.json"),
            },
            indent=2,
        )
    )
    return 0


# ---------------------------------------------------------------------------
# Status / stop
# ---------------------------------------------------------------------------


def print_status(args: argparse.Namespace) -> int:
    tasks = load_tasks(Path(args.tasks))
    runs_root = Path(args.runs_root or tasks["defaults"].get("runs_root", "runs"))
    if not runs_root.is_absolute():
        runs_root = ROOT / runs_root
    campaign_dir = runs_root / tasks["campaign"]
    state = load_state(campaign_dir)
    cases = state.get("cases", {})
    print(f"campaign={tasks['campaign']}  dir={_forward(campaign_dir)}")
    print(f"STOP={'present' if stop_file(campaign_dir).exists() else 'absent'}  "
          f"lock={'held' if (campaign_dir / 'campaign.lock').exists() else 'free'}")
    for cid in case_ids(tasks):
        c = cases.get(cid, {})
        last = c.get("last_result", {})
        print(
            f"  {cid:16s} {str(c.get('status', 'pending')):12s} "
            f"attempt={c.get('attempt', 0)} exit={last.get('exit_code')} "
            f"mut={last.get('runtime_mutation')}"
        )
    return 0


def write_stop(args: argparse.Namespace) -> int:
    tasks = load_tasks(Path(args.tasks))
    runs_root = Path(args.runs_root or tasks["defaults"].get("runs_root", "runs"))
    if not runs_root.is_absolute():
        runs_root = ROOT / runs_root
    campaign_dir = runs_root / tasks["campaign"]
    campaign_dir.mkdir(parents=True, exist_ok=True)
    stop_file(campaign_dir).write_text(_now() + "\n", encoding="utf-8")
    print(f"STOP written: {stop_file(campaign_dir)}")
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="test_campaign", description="mechanical-v1 Codex campaign scheduler")
    sub = parser.add_subparsers(dest="command", required=True)

    def add_common(p: argparse.ArgumentParser, include_selection: bool = True) -> None:
        p.add_argument("--tasks", default=str(DEFAULT_TASKS))
        p.add_argument("--runs-root", default=None)
        p.add_argument("--python", default=None)
        if include_selection:
            p.add_argument("--case", action="append", default=None)
            p.add_argument("--cases", default=None)
            p.add_argument("--pilot", action="store_true")
            p.add_argument("--rerun", action="store_true")

    p_run = sub.add_parser("run", help="run the scheduler loop in the foreground")
    add_common(p_run)
    p_run.add_argument("--timeout", type=int, default=None)
    p_run.add_argument("--codex", default=None)
    p_run.add_argument("--verify-only", action="store_true")
    p_run.add_argument("--hints", default=None)

    p_start = sub.add_parser("start", help="launch the scheduler detached and return its PID")
    add_common(p_start)
    p_start.add_argument("--timeout", type=int, default=None)
    p_start.add_argument("--codex", default=None)

    p_status = sub.add_parser("status", help="print campaign status")
    p_status.add_argument("--tasks", default=str(DEFAULT_TASKS))
    p_status.add_argument("--runs-root", default=None)

    p_stop = sub.add_parser("stop", help="write the STOP file to pause dispatch")
    p_stop.add_argument("--tasks", default=str(DEFAULT_TASKS))
    p_stop.add_argument("--runs-root", default=None)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "status":
        return print_status(args)
    if args.command == "stop":
        return write_stop(args)
    if args.command == "start":
        return start_background(args)
    return run_campaign(args)


if __name__ == "__main__":
    raise SystemExit(main())
