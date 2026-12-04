"""Read Git state and compare it with a dispatch-time baseline."""

import hashlib
import os
import re
import subprocess
from pathlib import Path

from .paths import OutsideRoot, within


def git(cwd: Path, *args: str) -> str | None:
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"}
    try:
        result = subprocess.run(
            ["git", "-c", "core.fsmonitor=false", "-c", "core.quotePath=false", *args],
            cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            encoding="utf-8", errors="replace", timeout=10, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout.rstrip("\n") if result.returncode == 0 else None


# The workbench's own run files are out of scope for its Git comparisons.
SCOPE = ("--", ".", ":(exclude)orders/**")


def _fingerprint(root: Path, cwd: Path, name: str) -> str | None:
    try:
        path = root / name
        within(cwd, path.parent)
        if path.is_symlink():
            return "link:" + os.readlink(path)
        within(cwd, path)
        if path.is_dir():
            return git(path, "rev-parse", "--verify", "HEAD")
        if path.is_file():
            with path.open("rb") as stream:
                return hashlib.file_digest(stream, "sha256").hexdigest()
    except (OSError, OutsideRoot):
        pass
    return None


def snapshot(cwd: Path) -> dict | None:
    top = git(cwd, "rev-parse", "--show-toplevel")
    if top is None:
        return None
    status = git(cwd, "status", "--porcelain=v1", "-z", "--no-renames", "-uall", *SCOPE)
    if status is None:
        return None
    root = Path(top).resolve()
    entries = {line[3:]: line[:2] for line in status.split("\0") if line}
    staged = {}
    if any(flags[0] not in (" ", "?") for flags in entries.values()):
        index = git(cwd, "ls-files", "--full-name", "--stage", "-z", *SCOPE) or ""
        for line in filter(None, index.split("\0")):
            metadata, _, path = line.partition("\t")
            if path in entries:
                staged.setdefault(path, []).append(metadata)
    return {
        "head": git(cwd, "rev-parse", "--verify", "HEAD"),
        "dirty": {
            name: [flags, _fingerprint(root, cwd, name), staged.get(name)]
            for name, flags in entries.items()
        },
    }


def changes(cwd: Path, baseline: dict | None) -> dict:
    current = snapshot(cwd) if baseline is not None else None
    if current is None:
        return {"available": False}
    before, after = baseline["dirty"], current["dirty"]
    paths = {name for name in before.keys() | after.keys() if before.get(name) != after.get(name)}
    head = baseline.get("head")
    if head is not None and not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", head):
        return {"available": False}
    # Git's empty tree also covers runs that started before the first commit.
    tree = head or "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
    if head != current["head"] and current["head"]:
        committed = git(cwd, "diff", "--relative", "--no-ext-diff", "--no-textconv", "--no-renames",
                        "--name-only", "-z", tree, "HEAD", *SCOPE)
        if committed is None:
            return {"available": False}
        prefix = git(cwd, "rev-parse", "--show-prefix") or ""
        paths.update(prefix + name for name in committed.split("\0") if name)
    stat = ""
    if paths:
        stat = git(cwd, "diff", "--no-ext-diff", "--no-textconv", "--no-renames",
                   "--stat", tree, "--", *(f":(top,literal){name}" for name in sorted(paths)))
    return {
        "available": True, "files": sorted(paths), "stat": stat,
        "status": [f"{flags} {name}" for name, (flags, _, _) in after.items() if name in paths],
    }
