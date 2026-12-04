"""Filesystem boundaries for the local workbench."""

import json
from pathlib import Path, PureWindowsPath


REPOSITORY = Path(__file__).resolve().parents[3]


class OutsideRoot(ValueError):
    """A path is outside its registered root or uses unsafe syntax."""


def within(root: Path, path: Path) -> Path:
    try:
        resolved = path.resolve()
    except (OSError, RuntimeError, ValueError):
        raise OutsideRoot("无法解析路径") from None
    if not resolved.is_relative_to(root):
        raise OutsideRoot("路径超出登记的目录")
    return resolved


def relative(root: Path, name: str) -> Path:
    windows = PureWindowsPath(name)
    if windows.anchor or any(part == ".." or ":" in part for part in windows.parts):
        raise OutsideRoot("请输入目录内的相对路径")
    return within(root, root / Path(*windows.parts))


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig", errors="replace")


def read_json(path: Path) -> dict:
    try:
        data = json.loads(read_text(path))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _configured(config: Path) -> list[tuple[str, str]]:
    """(path, title) pairs. An entry is a path, or ``{"path": ..., "title": ...}``."""
    entries = read_json(config).get("projects", [])
    pairs = []
    for entry in entries if isinstance(entries, list) else [None]:
        if isinstance(entry, str):
            pairs.append((entry, ""))
        elif isinstance(entry, dict) and isinstance(entry.get("path"), str):
            pairs.append((entry["path"], entry["title"] if isinstance(entry.get("title"), str) else ""))
        else:
            raise ValueError("工作台配置的 projects 应为目录列表")
    return pairs


def project_titles(repository: Path) -> dict[Path, str]:
    try:
        config = within(repository, repository / "config/workbench.json")
        return {(repository / path).resolve(): title for path, title in _configured(config) if title}
    except (OutsideRoot, ValueError, OSError):
        return {}


def project_roots(repository: Path, extra=()) -> tuple[Path, ...]:
    config = within(repository, repository / "config/workbench.json")
    configured = [repository / path for path, _ in _configured(config)]
    return tuple(dict.fromkeys(path.resolve() for path in (
        *configured, repository, *(Path(path) for path in extra)
    )))
