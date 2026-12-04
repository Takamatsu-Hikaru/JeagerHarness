"""Read dispatched runs and the original flat orders."""

import os
import re
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

from .git_state import changes
from .paths import OutsideRoot, read_json, read_text, within


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def timestamp(value) -> float | None:
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is not None:
            return parsed.timestamp()
    except (TypeError, ValueError, OverflowError, OSError):
        pass
    return None


def modified(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return 0


def pid_identity(pid: int) -> str | None:
    if type(pid) is not int or not 0 < pid < 2**31:
        return None
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        kernel = ctypes.WinDLL("kernel32")
        kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
        kernel.WaitForSingleObject.restype = wintypes.DWORD
        kernel.GetProcessTimes.argtypes = (wintypes.HANDLE, *(ctypes.POINTER(wintypes.FILETIME),) * 4)
        kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
        handle = kernel.OpenProcess(0x101000, False, pid)  # SYNCHRONIZE | QUERY_LIMITED_INFORMATION
        if not handle:
            return None
        try:
            times = [wintypes.FILETIME() for _ in range(4)]
            if kernel.WaitForSingleObject(handle, 0) == 258 and kernel.GetProcessTimes(handle, *times):
                created = times[0]
                return str((created.dwHighDateTime << 32) | created.dwLowDateTime)
        finally:
            kernel.CloseHandle(handle)
        return None
    if Path("/proc").is_dir():
        try:
            fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
            return fields[19] if fields[0] != "Z" else None
        except (OSError, IndexError):
            return None
    try:
        os.kill(pid, 0)
    except OSError:
        return None
    return "alive"


def run_status(data: dict, order_exists: bool, log_exists: bool) -> str:
    if not order_exists or not log_exists:
        return "unknown"
    code = data.get("exit_code")
    if type(code) is int:
        return "done" if code == 0 else "failed"
    if data.get("status") == "running" and not data.get("finished"):
        identity = pid_identity(data.get("pid"))
        if identity and data.get("pid_identity", identity) == identity:
            return "running"
    return "unknown"


def tail(path: Path, count: int = 40) -> list[str]:
    try:
        with path.open("rb") as stream:
            if stream.read(2) in (b"\xff\xfe", b"\xfe\xff"):
                with path.open(encoding="utf-16", errors="replace") as text:
                    return [line.rstrip("\r\n") for line in deque(text, maxlen=count)]
            offset = stream.seek(0, os.SEEK_END)
            blocks = []
            lines = 0
            while offset and lines <= count:
                size = min(offset, 8192)
                offset -= size
                stream.seek(offset)
                block = stream.read(size)
                blocks.append(block)
                lines += block.count(b"\n")
        body = b"".join(reversed(blocks)).decode("utf-8-sig", errors="replace")
        return body.splitlines()[-count:]
    except OSError:
        return []


def _safe(root: Path, path: Path) -> Path | None:
    try:
        return within(root, path)
    except OutsideRoot:
        return None


def _file(root: Path, name: str) -> Path | None:
    path = _safe(root, root / name)
    return path if path is not None and path.is_file() else None


def _content(path: Path | None) -> str:
    try:
        return read_text(path) if path is not None else ""
    except OSError:
        return ""


def _legacy_header(log: Path | None) -> dict:
    if log is None:
        return {}
    try:
        with log.open("rb") as stream:
            text = stream.read(8192)
    except OSError:
        return {}
    encoding = "utf-16" if text.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    lines = text.decode(encoding, errors="replace").splitlines()
    keys = {"workdir": "cwd", "model": "model", "reasoning effort": "effort"}
    data = {}
    in_header = False
    for line in lines:
        if line.startswith("OpenAI Codex v"):
            in_header = True
        if not in_header:
            continue
        if line.strip() == "user" or (line.strip() == "--------" and data):
            break
        key, _, value = line.partition(": ")
        if key in keys:
            data[keys[key]] = value
    return data


def records(project: Path, project_id: int, *, detail_id=None) -> list[tuple[float, dict]]:
    orders = _safe(project, project / "orders")
    if orders is None or not orders.is_dir():
        return []
    found = []
    for entry in orders.iterdir():
        directory = _safe(orders, entry)
        if directory is not None and directory.is_dir() and not entry.name.startswith("."):
            if detail_id is None or entry.name == detail_id:
                found.append(_native(project, project_id, entry.name, directory, detail_id is not None))

    for order in orders.glob("ORDER_*.md"):
        key = order.stem.removeprefix("ORDER_")
        if key.endswith("_addendum") and _file(orders, f"ORDER_{key.removesuffix('_addendum')}.md"):
            continue
        if detail_id is None or detail_id == f"legacy:{key}":
            found.append(_legacy(project, project_id, orders, key, detail_id is not None))
    return found


def _details(order, log, last, report, **extra) -> dict:
    return {
        "order": _content(order), "log": tail(log) if log else [],
        "last_message": _content(last), "report": _content(report), **extra,
        "source_files": {
            key: str(path) for key, path in (
                ("order", order), ("log", log), ("last_message", last), ("report", report)
            ) if path is not None
        },
    }


def _title(text: str, fallback: str) -> str:
    match = re.search(r"^#\s+(.+)$", text, re.M)
    return match[1].strip() if match else fallback


def _native(project: Path, project_id: int, run_id: str, directory: Path, detail: bool):
    metadata = _file(directory, "run.json")
    data = read_json(metadata) if metadata is not None else {}
    order = _file(directory, "order.md")
    log = _file(directory, "log.txt")
    status = run_status(data, order is not None, log is not None)
    started, finished = timestamp(data.get("started")), timestamp(data.get("finished"))
    end = datetime.now(timezone.utc).timestamp() if status == "running" else finished
    result = {
        "id": run_id, "project": project_id, "legacy": False,
        "title": data.get("title") or _title(_content(order), run_id), "status": status,
        **{key: data.get(key) for key in ("model", "effort", "cwd", "started", "finished", "pid", "exit_code")},
        "elapsed_seconds": max(0, int(end - started)) if end is not None and started is not None else None,
    }
    if detail:
        state = {"available": False}
        final = _file(directory, "git_finish.json")
        start = _file(directory, "git_start.json")
        cwd = data.get("cwd")
        working = _safe(project, Path(cwd)) if isinstance(cwd, str) and Path(cwd).is_absolute() else None
        if final is not None:
            state = read_json(final) or state
        elif status == "running" and working is not None and start is not None:
            state = changes(working, read_json(start).get("baseline"))
        result.update(_details(
            order, log, _file(directory, "last_message.md"), _file(directory, "report.md"),
            git=state, error=data.get("error"),
        ))
    return started if started is not None else modified(order or directory), result


def _legacy(project: Path, project_id: int, orders: Path, key: str, detail: bool):
    order = _file(orders, f"ORDER_{key}.md")
    alias = {"harness_feedback": "harness", "step2_appearance_gate": "step2"}.get(key, key)
    if _file(orders, f"codex_{key}.log") is not None:
        alias = key
    log = _file(orders, f"codex_{alias}.log")
    text = _content(order)
    header = _legacy_header(log)
    result = {
        "id": f"legacy:{key}", "project": project_id, "legacy": True, "title": _title(text, key),
        "status": "unknown", "started": None, "finished": None, "elapsed_seconds": None,
        "pid": None, "exit_code": None, **{key: header.get(key) for key in ("cwd", "model", "effort")},
    }
    # Facts only: `codex exec -o` writes the last-message file when the run ends; a log that is still
    # being written means the run is alive. Exit codes of these early runs were never recorded.
    last = _file(orders, f"codex_{alias}_last.md")
    if log is not None:
        try:
            created = min(log.stat().st_ctime, log.stat().st_mtime)
            stamp = lambda value: datetime.fromtimestamp(value, timezone.utc).isoformat(timespec="seconds")  # noqa: E731
            current = datetime.now(timezone.utc).timestamp()
            result["started"] = stamp(created)
            end = None
            if last is not None:
                end = modified(last)
                result.update(status="done", status_basis="收尾消息文件已生成；退出码未记录", finished=stamp(end))
            elif current - modified(log) < 180:
                end = current
                result.update(status="running", status_basis="日志在 3 分钟内有更新")
            else:
                result["status_basis"] = "没有收尾消息，日志超过 3 分钟未更新"
            if end is not None:
                result["elapsed_seconds"] = max(int(end - created), 0)
        except OSError:
            pass
    if detail:
        result.update(_details(order, log, last,
                               _file(orders, f"REPORT_{alias}.md"), git={"available": False}))
        extra = _file(orders, f"ORDER_{key}_addendum.md")
        if extra is not None:
            result["addendum"] = _content(extra)
            result["source_files"]["addendum"] = str(extra)
    return modified(order or orders), result
