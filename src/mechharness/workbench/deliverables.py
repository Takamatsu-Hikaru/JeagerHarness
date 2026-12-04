"""Read-only listing of what a project has produced: releases, check reports and preview sheets."""

from datetime import datetime, timezone
from pathlib import Path

from .paths import OutsideRoot, read_json, read_text, relative, within

VIDEO = {".mp4": "video/mp4", ".webm": "video/webm"}
IMAGE = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
MEDIA = {**VIDEO, **IMAGE}
MODEL = {".step", ".stp", ".stl", ".glb", ".gltf", ".blend", ".3mf"}
DOCUMENT = {".md", ".json"}
LIMIT = 300          # files listed per release, so a huge folder cannot stall the page


def _iso(seconds: float) -> str:
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat(timespec="seconds")


def _item(root: Path, path: Path) -> dict | None:
    try:
        inside = within(root, path)
        stat = inside.stat()
    except (OutsideRoot, OSError):
        return None          # a link that leaves the project, or a file that vanished
    return {"path": inside.relative_to(root).as_posix(), "name": path.name, "size": stat.st_size,
            "modified": _iso(stat.st_mtime)}


def _files(root: Path, folder: Path) -> list[tuple[Path, dict]]:
    found = []
    for path in sorted(folder.rglob("*")):
        if len(found) >= LIMIT:
            break
        if path.is_file():
            item = _item(root, path)
            if item is not None:
                found.append((path, item))
    return found


def releases(root: Path) -> list[dict]:
    """Every ``releases/<version>/`` folder, newest first, with its files grouped by kind."""
    base = root / "releases"
    try:
        folders = [p for p in base.iterdir() if p.is_dir()]
    except OSError:
        return []
    result = []
    for folder in sorted(folders, key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            within(root, folder)
        except OutsideRoot:
            continue
        groups = {"videos": [], "images": [], "models": [], "documents": []}
        for path, item in _files(root, folder):
            suffix = path.suffix.lower()
            kind = ("videos" if suffix in VIDEO else "images" if suffix in IMAGE else
                    "models" if suffix in MODEL else "documents" if suffix in DOCUMENT else None)
            if kind is not None:
                groups[kind].append(item)
        note = folder / "NOTE.md"
        result.append({"name": folder.name, "path": folder.relative_to(root).as_posix(),
                       "modified": _iso(folder.stat().st_mtime),
                       "note": read_text(note) if note.is_file() else "", "note_path": str(note), **groups})
    return result


def checks(root: Path, limit: int = 12) -> list[dict]:
    """Newest check reports that state a status; counts only, never an interpretation."""
    try:
        files = sorted((root / "checks").glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    except OSError:
        return []
    result = []
    for path in files:
        if len(result) >= limit:
            break
        data = read_json(path)
        item = _item(root, path)
        if item is None or not isinstance(data.get("status"), str):
            continue
        count = lambda key: len(data[key]) if isinstance(data.get(key), list) else None  # noqa: E731
        result.append({**item, "status": data["status"], "frames_checked": data.get("frames_checked"),
                       "frames_total": data.get("frames_total"), "hits": count("hits"),
                       "limit_violations": count("limit_violations"), "ground": count("ground")})
    return result


def previews(root: Path, limit: int = 12) -> list[dict]:
    """Newest overview sheets under ``notes/`` (files named sheet* or cmp*, plus top-level preview sheets)."""
    notes = root / "notes"
    try:
        found = [p for p in notes.rglob("*") if p.is_file() and p.suffix.lower() in IMAGE
                 and (p.stem.startswith(("sheet", "cmp")) or p.parent == notes / "preview")]
    except OSError:
        return []
    found.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return [item for item in (_item(root, p) for p in found[:limit]) if item is not None]


def media(root: Path, name: str) -> tuple[Path, str]:
    """Resolve a project-relative image or video for serving; anything else is refused."""
    path = relative(root, name)
    kind = MEDIA.get(path.suffix.lower())
    if kind is None:
        raise OutsideRoot("只能在工作台打开图片和视频")
    if not path.is_file():
        raise FileNotFoundError("找不到文件")
    return path, kind


def byte_range(header: str | None, size: int) -> tuple[int, int] | None:
    """Parse a single ``bytes=a-b`` range. None means the whole file; ValueError means unsatisfiable."""
    if not header:
        return None
    unit, _, spec = header.partition("=")
    if unit.strip() != "bytes" or "," in spec:
        return None
    first, _, last = spec.strip().partition("-")
    if not first:                                   # suffix range: the last N bytes
        length = int(last)
        if length <= 0:
            raise ValueError("empty range")
        return max(size - length, 0), size - 1
    start = int(first)
    end = min(int(last), size - 1) if last else size - 1
    if start >= size or start > end:
        raise ValueError("range outside file")
    return start, end
