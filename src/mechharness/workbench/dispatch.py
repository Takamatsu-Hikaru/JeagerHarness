"""Launch and reap Codex independently of the terminal and HTTP server."""

import json
import os
import shutil
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .git_state import changes, git, snapshot
from .paths import OutsideRoot, read_json, read_text, within
from .runs import now, pid_identity


def write_json(path: Path, data: dict) -> None:
    temp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for attempt in range(10):
        try:
            temp.replace(path)
            return
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(0.02)


def _codex_command() -> list[str]:
    if os.name != "nt":
        executable = shutil.which("codex")
        if executable:
            return [executable]
    else:
        for name in filter(None, os.get_exec_path()):
            parent = Path(name.strip('"')).absolute()
            native = parent / "codex.exe"
            if native.is_file():
                return [str(native)]
            if not (parent / "codex.cmd").is_file():
                continue
            # Use the npm entry directly so cmd.exe doesn't reinterpret arguments.
            entry = parent / "node_modules/@openai/codex/bin/codex.js"
            bundled_node = parent / "node.exe"
            node = str(bundled_node) if bundled_node.is_file() else shutil.which("node.exe")
            if entry.is_file() and node:
                return [node, str(entry)]
            raise FileNotFoundError(f"无法运行 {parent / 'codex.cmd'}，请使用 Codex 的 npm 安装或 codex.exe")
    raise FileNotFoundError("找不到可运行的 Codex CLI，请检查 PATH")


def dispatch(projects: tuple[Path, ...], order: Path, cwd: Path,
             model: str, effort: str, title: str | None) -> dict:
    order, cwd = order.resolve(), cwd.resolve()
    if not cwd.is_dir() or not order.is_file():
        raise ValueError("请提供存在的工作目录和任务文件")
    owning = [root for root in projects if cwd.is_relative_to(root)]
    if not owning or not any(order.is_relative_to(root) for root in projects):
        raise OutsideRoot("任务文件和工作目录必须在登记的目录内，可用 --project 登记")
    project = max(owning, key=lambda root: len(root.parts))
    orders = within(project, project / "orders")
    orders.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    run_id = f"{stamp}-{uuid.uuid4().hex[:8]}"
    folder = orders / run_id
    folder.mkdir()
    text = read_text(order)
    (folder / "order.md").write_text(text, encoding="utf-8")
    (folder / "log.txt").touch()
    heading = next((line[2:].strip() for line in text.splitlines() if line.startswith("# ")), order.stem)
    data = {
        "id": run_id, "title": title or heading, "model": model, "effort": effort, "cwd": str(cwd),
        "started": None, "pid": None, "status": "unknown", "finished": None, "exit_code": None,
    }
    metadata = folder / "run.json"
    write_json(metadata, data)
    detached = ({"creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP}
                if os.name == "nt" else {"start_new_session": True})
    # Inherit the current import path, including editable/check-out based invocations.
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(
        str(Path(path).resolve()) for path in sys.path if path
    )}
    try:
        with (folder / "log.txt").open("ab", buffering=0) as log:
            watcher = subprocess.Popen(
                [sys.executable, "-m", "mechharness.workbench.dispatch", str(folder)],
                stdin=subprocess.DEVNULL, stdout=log, stderr=log, env=env, **detached,
            )
    except OSError as exc:
        write_json(metadata, {**data, "error": "无法启动任务监视进程"})
        raise ValueError("无法启动任务监视进程") from exc
    # Return the real child PID when available, without waiting for Codex to finish.
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        state = read_json(metadata)
        if state.get("pid") is not None or state.get("error") or watcher.poll() is not None:
            break
        time.sleep(0.04)
    state = read_json(metadata) or data
    return {**state, "run_dir": str(folder), "watcher_pid": watcher.pid}


def watch(folder: Path) -> int:
    metadata = folder / "run.json"
    data = read_json(metadata)
    cwd = Path(data["cwd"])
    try:
        base = snapshot(cwd)
        if base is not None:
            write_json(folder / "git_start.json", {"baseline": base})
        command = _codex_command() + [
            "exec", "-m", data["model"], "-c", f'model_reasoning_effort={json.dumps(data["effort"])}',
            "-c", 'service_tier="standard"', "-s", "workspace-write", "--add-dir", "D:/Temp",
            "--color", "never", "-o", str(folder / "last_message.md"),
        ]
        if git(cwd, "rev-parse", "--is-inside-work-tree") != "true":
            command.append("--skip-git-repo-check")
        started = now()
        with (folder / "order.md").open("rb") as order, (folder / "log.txt").open("ab", buffering=0) as log:
            process = subprocess.Popen([*command, "-"], stdin=order, stdout=log, stderr=log, cwd=cwd)
            data.update(started=started, pid=process.pid, status="running", pid_identity=pid_identity(process.pid))
            write_json(metadata, data)
            code = process.wait()
    except (OSError, ValueError) as exc:
        write_json(metadata, {**data, "status": "unknown", "error": f"派发进程出错：{exc}"})
        return 1
    finished = now()
    try:
        if base is not None:
            write_json(folder / "git_finish.json", changes(cwd, base))
    finally:
        write_json(metadata, {**data, "finished": finished, "exit_code": code,
                              "status": "done" if code == 0 else "failed"})
    return 0


if __name__ == "__main__":
    raise SystemExit(watch(Path(sys.argv[1])))
