"""Deterministic tests for the campaign scheduler config and reconciliation.

These tests exercise only command-flag parsing, selection/reconciliation, the
Codex/MCP command builder, JSONL evidence parsing, the file lock and workspace
attempt preservation.  They never launch a real LLM, never touch auth, and never
commit to Git.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import test_campaign as tc  # noqa: E402
import verify_case as vc  # noqa: E402


@pytest.fixture(scope="module")
def tasks():
    return tc.load_tasks()


def _argv_to_config(argv):
    config = {}
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "-c" and i + 1 < len(argv):
            key, _, value = argv[i + 1].partition("=")
            config[key] = value
            i += 2
        else:
            i += 1
    return config


# ---------------------------------------------------------------------------
# Task list schema
# ---------------------------------------------------------------------------


def test_tasks_have_six_ordered_cases(tasks):
    ids = tc.case_ids(tasks)
    assert ids == ["part-revision", "vise", "slider-crank", "compound-drive", "track-drive", "robot-arm"]


def test_first_three_are_pilot(tasks):
    pilots = [c["id"] for c in tasks["cases"] if c.get("pilot")]
    assert pilots == ["part-revision", "vise", "slider-crank"]


def test_exact_model_parameters_preserved(tasks):
    cx = tasks["codex"]
    assert cx["model"] == "gpt-6.1-terra"
    assert cx["model_reasoning_effort"] == "high"
    assert cx["service_tier"] == "default"
    assert cx["model_provider"] == "openai"
    assert cx["forced_login_method"] == "chatgpt"
    assert cx["web_search"] == "disabled"
    assert cx["approval_policy"] == "never"
    assert cx["sandbox"] == "danger-full-access"
    assert cx["ignore_user_config"] is True
    # Never fast/priority or a substitute model.
    blob = json.dumps(tasks)
    assert "fast" not in blob
    assert "priority" not in blob
    assert "gpt-5" not in blob


def test_mcp_servers_are_required_and_approved(tasks):
    for name in ("mechanical", "agentcad"):
        spec = tasks["mcp_servers"][name]
        assert spec["required"] is True
        assert spec["default_tools_approval_mode"] == "approve"
        assert spec["startup_timeout_sec"] == 120
        assert spec["tool_timeout_sec"] == 300
    # AgentCAD uses the real discovery profile + case-scoped root.
    agentcad = tasks["mcp_servers"]["agentcad"]
    assert agentcad["env"]["AGENTCAD_ROOT"] == "${CASE_ROOT}/upstream-agentcad"
    assert agentcad["env"]["AGENTCAD_TOOL_PROFILE"] == "discovery"


def test_every_case_has_a_prompt_and_timeout(tasks):
    for case in tasks["cases"]:
        assert case["prompt"].strip()
        assert case["timeout_s"] > 0


# ---------------------------------------------------------------------------
# Selection
# ---------------------------------------------------------------------------


def test_resolve_selection_all_default(tasks):
    assert tc.resolve_selection(tasks) == tc.case_ids(tasks)


def test_resolve_selection_pilot(tasks):
    assert tc.resolve_selection(tasks, pilot=True) == ["part-revision", "vise", "slider-crank"]


def test_resolve_selection_single_case(tasks):
    assert tc.resolve_selection(tasks, case=["vise"]) == ["vise"]


def test_resolve_selection_comma_list_preserves_order(tasks):
    assert tc.resolve_selection(tasks, cases="robot-arm,part-revision") == ["part-revision", "robot-arm"]


def test_resolve_selection_unknown_id_rejected(tasks):
    with pytest.raises(SystemExit):
        tc.resolve_selection(tasks, case=["does-not-exist"])


# ---------------------------------------------------------------------------
# Reconciliation
# ---------------------------------------------------------------------------


def test_reconcile_empty_state_runs_everything(tasks):
    plan = tc.reconcile(tasks, {}, tc.case_ids(tasks))
    assert all(p["action"] == "run" for p in plan)
    assert [p["case_id"] for p in plan] == tc.case_ids(tasks)


def test_reconcile_keeps_terminal_and_skips_running(tasks):
    state = {
        "cases": {
            "part-revision": {"status": "passed"},
            "vise": {"status": "failed"},
            "slider-crank": {"status": "running"},
            "compound-drive": {"status": "infra_error"},
        }
    }
    plan = tc.reconcile(tasks, state, tc.case_ids(tasks))
    actions = {p["case_id"]: p for p in plan}
    assert actions["part-revision"]["action"] == "skip"
    assert actions["vise"]["action"] == "skip"
    assert actions["slider-crank"]["action"] == "skip"
    assert actions["compound-drive"]["action"] == "skip"  # infra error is kept, not auto-retried
    assert actions["track-drive"]["action"] == "run"
    assert actions["robot-arm"]["action"] == "run"


def test_reconcile_resumes_pending_and_stopped(tasks):
    state = {"cases": {"part-revision": {"status": "stopped"}, "vise": {"status": "pending"}}}
    plan = tc.reconcile(tasks, state, tc.case_ids(tasks))
    assert {p["case_id"]: p["action"] for p in plan}["part-revision"] == "run"
    assert {p["case_id"]: p["action"] for p in plan}["vise"] == "run"


def test_reconcile_rerun_forces_terminal_but_not_running(tasks):
    state = {
        "cases": {
            "part-revision": {"status": "passed"},
            "vise": {"status": "running"},
        }
    }
    plan = tc.reconcile(tasks, state, ["part-revision", "vise"], rerun=True)
    actions = {p["case_id"]: p["action"] for p in plan}
    assert actions["part-revision"] == "run"
    assert actions["vise"] == "skip"


# ---------------------------------------------------------------------------
# Codex command builder
# ---------------------------------------------------------------------------


def test_codex_argv_exact_model_flags(tasks):
    case = tasks["cases"][0]
    argv = tc.build_codex_argv(
        case, tasks, Path("D:/runs/mechanical-v1/part-revision/workspace"),
        "PROMPT", "codex.exe", "D:/cadjeagerbench-runtime/venv/Scripts/python.exe",
    )
    assert argv[0] == "codex.exe"
    assert argv[1] == "exec"
    assert "--ignore-user-config" in argv
    assert "--json" in argv
    assert "--sandbox" in argv and "danger-full-access" in argv
    assert argv[argv.index("-m") + 1] == "gpt-6.1-terra"
    cfg = _argv_to_config(argv)
    assert cfg["approval_policy"] == '"never"'
    assert cfg["model_reasoning_effort"] == '"high"'
    assert cfg["service_tier"] == '"default"'
    assert cfg["model_provider"] == '"openai"'
    assert cfg["forced_login_method"] == '"chatgpt"'
    assert cfg["web_search"] == '"disabled"'
    assert argv[-1] == "PROMPT"
    # No fast/priority tokens anywhere in the invocation.
    assert "fast" not in " ".join(argv)
    assert "priority" not in " ".join(argv)


def test_codex_argv_mcp_servers_required_and_approve(tasks):
    argv = tc.build_codex_argv(
        tasks["cases"][0], tasks, Path("D:/runs/mechanical-v1/part-revision/workspace"),
        "P", "codex.exe", "D:/py/python.exe",
    )
    mcp = [a for a in argv if a.startswith("mcp_servers.")]
    assert len(mcp) == 2
    for table in mcp:
        assert "required=true" in table
        assert 'default_tools_approval_mode="approve"' in table
        assert "startup_timeout_sec=120" in table
        assert "tool_timeout_sec=300" in table
    agentcad = next(t for t in mcp if t.startswith("mcp_servers.agentcad="))
    assert "AGENTCAD_TOOL_PROFILE" in agentcad and "discovery" in agentcad
    assert "upstream-agentcad" in agentcad


def test_codex_argv_disables_unrelated_tools_and_hooks(tasks):
    argv = tc.build_codex_argv(
        tasks["cases"][0], tasks, Path("D:/runs/mechanical-v1/part-revision/workspace"),
        "P", "codex.exe", "D:/py/python.exe",
    )
    cfg = _argv_to_config(argv)
    assert cfg["hooks.enabled"] == "false"
    for feature in ("browser_use", "computer_use", "image_generation", "plugins", "apps"):
        assert cfg[f"features.{feature}"] == "false"


def test_mcp_inline_toml_is_parseable_shape(tasks):
    table = tc.mcp_inline_toml(
        tasks["mcp_servers"]["mechanical"], Path("D:/ws"), "D:/py/python.exe"
    )
    assert table.startswith("{") and table.endswith("}")
    assert 'command="D:/py/python.exe"' in table
    assert '"--root","D:/ws"' in table
    assert "required=true" in table


# ---------------------------------------------------------------------------
# Codex stdout JSONL parsing (actual calls/images only)
# ---------------------------------------------------------------------------


def _write_jsonl(tmp_path, lines):
    path = tmp_path / "stdout.jsonl"
    path.write_text("\n".join(json.dumps(line) for line in lines) + "\n", encoding="utf-8")
    return path


def test_parse_codex_jsonl_counts_real_mcp_calls_and_images(tmp_path):
    path = _write_jsonl(
        tmp_path,
        [
            {"type": "response_item", "payload": {"type": "function_call", "name": "mcp__mechanical__measure", "arguments": "{}"}},
            {"type": "response_item", "payload": {"type": "function_call", "name": "shell", "arguments": "{}"}},
            {"type": "message", "role": "assistant", "content": [{"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "AAAA"}}]},
            {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": "saved render.png to disk"}]},
        ],
    )
    parsed = tc.parse_codex_jsonl(path)
    assert parsed["mcp_call_count"] == 1
    assert parsed["mcp_calls"][0]["name"] == "mcp__mechanical__measure"
    assert parsed["mcp_servers"] == ["mechanical"]
    assert [c["name"] for c in parsed["tool_calls"]] == ["shell"]
    # Only the actual image content block counts; a PNG path in text does not.
    assert parsed["images"] == 1
    assert parsed["final_answer"] == "saved render.png to disk"


def test_parse_codex_jsonl_detects_provider_infra(tmp_path):
    path = _write_jsonl(
        tmp_path,
        [
            {"type": "error", "payload": {"error": "provider authentication failed"}},
        ],
    )
    parsed = tc.parse_codex_jsonl(path)
    assert parsed["infra_error"] is True
    assert parsed["infra_reason"] in ("authentication", "provider", "auth")


def test_parse_codex_jsonl_recovers_tls_error_before_turn_completed(tmp_path):
    # Exact recorded-event shape from the real vise attempt: a transport error
    # followed by a successful turn.completed must be a warning, not infra.
    path = _write_jsonl(
        tmp_path,
        [
            {"type": "turn.started"},
            {"type": "item.completed", "item": {"id": "item_0", "type": "agent_message", "text": "bench vise modeled"}},
            {"type": "error", "message": "Reconnecting... 2/5 (stream disconnected before completion: IO error: peer closed connection without sending TLS close_notify: https://docs.rs/rustls/latest/rustls/manual/_03_howto/index.html#unexpected-eof)"},
            {"type": "turn.completed", "usage": {"input_tokens": 10, "output_tokens": 2}},
        ],
    )
    parsed = tc.parse_codex_jsonl(path)
    assert parsed["infra_error"] is False
    assert parsed["infra_reason"] is None
    assert len(parsed["recovered_errors"]) == 1
    assert "connection" in parsed["recovered_errors"][0]["message"].lower()
    assert parsed["final_answer"] == "bench vise modeled"


def test_parse_codex_jsonl_unrecovered_tls_error_is_infra(tmp_path):
    path = _write_jsonl(
        tmp_path,
        [
            {"type": "turn.started"},
            {"type": "error", "message": "Reconnecting... 5/5 (stream disconnected before completion: IO error: peer closed connection without sending TLS close_notify)"},
        ],
    )
    parsed = tc.parse_codex_jsonl(path)
    assert parsed["infra_error"] is True
    assert parsed["recovered_errors"] == []


def test_parse_codex_jsonl_terminal_error_after_completed_turn_not_swallowed(tmp_path):
    # A completed turn earlier in the stream must not hide a later terminal error.
    path = _write_jsonl(
        tmp_path,
        [
            {"type": "turn.started"},
            {"type": "turn.completed", "usage": {"input_tokens": 5, "output_tokens": 1}},
            {"type": "turn.started"},
            {"type": "error", "message": "stream disconnected: connection reset by peer"},
            {"type": "turn.failed"},
        ],
    )
    parsed = tc.parse_codex_jsonl(path)
    assert parsed["infra_error"] is True
    assert parsed["recovered_errors"] == []


def test_parse_codex_jsonl_completed_turn_without_errors_is_not_infra(tmp_path):
    path = _write_jsonl(
        tmp_path,
        [
            {"type": "turn.started"},
            {"type": "item.completed", "item": {"id": "item_0", "type": "agent_message", "text": "could not finish"}},
            {"type": "turn.completed", "usage": {"input_tokens": 5, "output_tokens": 1}},
        ],
    )
    parsed = tc.parse_codex_jsonl(path)
    assert parsed["infra_error"] is False
    assert parsed["recovered_errors"] == []


def test_parse_codex_jsonl_missing_file_is_empty():
    parsed = tc.parse_codex_jsonl(Path("does-not-exist.jsonl"))
    assert parsed["mcp_call_count"] == 0
    assert parsed["images"] == 0
    assert parsed["infra_error"] is False


# ---------------------------------------------------------------------------
# File lock and workspace preservation
# ---------------------------------------------------------------------------


def test_file_lock_is_exclusive(tmp_path):
    lock_path = tmp_path / "campaign.lock"
    first = tc.FileLock(lock_path)
    assert first.acquire() is True
    second = tc.FileLock(lock_path)
    assert second.acquire() is False  # non-blocking, no second scheduler
    first.release()
    third = tc.FileLock(lock_path)
    assert third.acquire() is True
    third.release()


def test_prepare_workspace_preserves_previous_attempt(tmp_path):
    case = {"id": "part-revision", "title": "plate", "prompt": "do the task"}
    campaign = tmp_path / "mechanical-v1"
    case_dir = campaign / "part-revision"
    workspace = case_dir / "workspace"
    workspace.mkdir(parents=True)
    (workspace / "old_attempt.py").write_text("# old", encoding="utf-8")

    fresh = tc.prepare_workspace(case, campaign, attempt=2, hints="# hints")
    assert fresh == case_dir / "workspace"
    assert (case_dir / "workspace-attempt-1" / "old_attempt.py").is_file()
    assert (fresh / "AGENTS.md").is_file()
    assert "do the task" in (fresh / "AGENTS.md").read_text(encoding="utf-8")
    assert (fresh / "upstream-agentcad").is_dir()


def test_protected_files_include_runtime_and_verifier():
    paths = {Path(p).name for p in tc.protected_files()}
    assert {"verify_case.py", "test_campaign.py"} <= paths
    assert "backend.py" in paths
    assert "store.py" in paths


# ---------------------------------------------------------------------------
# Verifier helpers stay importable and side-effect free
# ---------------------------------------------------------------------------


def test_verify_case_missing_deliverable_is_a_task_failure(tmp_path):
    result = vc.verify_case(tmp_path, case_id="part-revision", tasks=tc.load_tasks())
    assert result["status"] == "failed"
    assert any(c["name"] == "gather" for c in result["criteria"])


def test_verify_statuses_contract():
    assert vc.VERIFY_STATUSES == ("pass", "failed", "not_checked", "infra_error", "unsupported")


def test_verify_only_updates_state_and_appends_correction(tmp_path, monkeypatch):
    campaign_dir = tmp_path / "mechanical-v1"
    workspace = campaign_dir / "vise" / "workspace"
    workspace.mkdir(parents=True)
    (workspace / "deliverable.json").write_text("{}", encoding="utf-8")

    original = {"campaign": "mechanical-v1", "case": "vise", "attempt": 1, "status": "infra_error"}
    (campaign_dir / "results.jsonl").write_text(json.dumps(original) + "\n", encoding="utf-8")

    state = {
        "campaign": "mechanical-v1",
        "cases": {
            "vise": {
                "status": "infra_error",
                "attempt": 1,
                "history": [{"attempt": 1, "status": "infra_error", "exit_code": 0}],
                "last_result": {
                    "status": "infra_error",
                    "attempt": 1,
                    "exit_code": 0,
                    "timed_out": False,
                    "runtime_mutation": False,
                },
            }
        },
    }
    tasks = {"campaign": "mechanical-v1", "cases": [{"id": "vise"}]}

    monkeypatch.setattr(
        vc,
        "verify_case",
        lambda workspace, case_id=None, tasks=None: {"case": case_id, "status": "pass", "criteria": []},
    )

    assert tc._verify_only(campaign_dir, state, [{"case_id": "vise", "action": "skip", "reason": "infra_error"}], tasks) == 0

    # results.jsonl stays append-only: the original record is untouched.
    lines = (campaign_dir / "results.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0]) == original
    correction = json.loads(lines[1])
    assert correction["verify_only"] is True
    assert correction["previous_status"] == "infra_error"
    assert correction["status"] == "passed"
    assert correction["verification"]["status"] == "pass"

    # Authoritative state is persisted: pass -> passed, prior history preserved.
    saved = tc.load_state(campaign_dir)
    vise = saved["cases"]["vise"]
    assert vise["status"] == "passed"
    assert vise["last_result"]["status"] == "passed"
    assert vise["last_result"]["previous_status"] == "infra_error"
    assert vise["last_result"]["verify_only"] is True
    assert vise["history"][0]["status"] == "infra_error"
    assert vise["history"][1] == {
        "attempt": 1,
        "status": "passed",
        "verify_only": True,
        "previous_status": "infra_error",
    }

def test_current_codex_exec_event_layout(tmp_path):
    call = {'id':'tool_0','type':'mcp_tool_call','server':'mechanical','tool':'observe','status':'completed','result':{'content':[{'type':'image','mimeType':'image/png','data':'abcd'}]}}
    p = _write_jsonl(tmp_path,[{'type':'item.started','item':{**call,'status':'in_progress'}},{'type':'item.completed','item':call},{'type':'item.completed','item':{'type':'agent_message','text':'Connections and driver authored successfully.'}},{'type':'turn.completed','usage':{'input_tokens':10,'output_tokens':2}}])
    parsed = tc.parse_codex_jsonl(p)
    assert parsed['mcp_call_count'] == 1
    assert parsed['mcp_servers'] == ['mechanical']
    assert parsed['images'] == 1
    assert parsed['final_answer'] == 'Connections and driver authored successfully.'
    assert not parsed['infra_error']

def test_turn_failed_after_completed_turn_is_terminal_even_without_separate_error(tmp_path):
    p = _write_jsonl(tmp_path,[{'type':'turn.completed','usage':{}},{'type':'turn.failed','error':{'message':'generation aborted'}}])
    parsed = tc.parse_codex_jsonl(p)
    assert parsed['infra_error'] is True
    assert parsed['infra_reason'] == 'turn.failed'
