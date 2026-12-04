"""How a project's model came to be, read from its files: reference pictures, dated work products, scene packages.

Nothing is inferred. Three folder conventions are all this module knows:

- reference pictures live under ``references/`` (or ``refs/``, ``reference/``);
- pictures made along the way live under ``notes/``, ``preview/``, ``previews/``, ``renders/``, ``evidence/``,
  ``output/`` or ``candidates/``;
- a scene package is a folder that holds ``scene.json`` (``export/scene`` unless another is named);
- videos are found anywhere in the project: under a reference folder they are reference footage, under
  ``releases/``, ``film/`` or ``output/`` they are finished films, elsewhere they are work in progress.
"""

import array
import hashlib
import json
import os
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from .deliverables import IMAGE, VIDEO
from .git_state import git
from .paths import OutsideRoot, read_json, relative, within

REFERENCE_DIRS = ("references", "refs", "reference")
PROCESS_DIRS = ("notes", "preview", "previews", "renders", "evidence", "output", "candidates")
FILM_DIRS = ("releases", "film", "output")
NOTE_SUFFIXES = {".txt", ".md"}
GAP_SECONDS = 600          # a quiet gap this long starts a new group of pictures in the same folder
GROUP_IMAGES = 60          # pictures listed per group; the count is always the full number
FILE_LIMIT = 6000          # files looked at per project, so a frame dump cannot stall the page
THUMB_WIDTHS = (240, 480, 960)
SCENE_DEFAULT = "export/scene"

_thumb_slots = threading.BoundedSemaphore(2)
_animation_cache: dict[tuple, bytes] = {}
_animation_lock = threading.Lock()
_meta_cache: dict[Path, tuple[float, dict]] = {}
_video_cache: dict[Path, tuple[float, dict]] = {}


def _iso(seconds: float) -> str:
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat(timespec="seconds")


def _walk(root: Path, top: str):
    """Yield (path, stat) for regular files below ``root/top`` that stay inside the project."""
    try:
        base = within(root, root / top)
    except OutsideRoot:
        return
    seen = 0
    for folder, folders, files in os.walk(base):
        folders[:] = sorted(name for name in folders if not name.startswith((".", "__")))
        for name in sorted(files):
            seen += 1
            if seen > FILE_LIMIT:
                return
            path = Path(folder) / name
            try:
                if path.is_symlink():
                    continue
                yield path, path.stat()
            except OSError:
                continue


def _picture(root: Path, path: Path, stat) -> dict:
    return {"path": path.relative_to(root).as_posix(), "name": path.name, "size": stat.st_size,
            "modified": _iso(stat.st_mtime), "t": round(stat.st_mtime, 3)}


def _pictures(root: Path, tops) -> list[dict]:
    return [_picture(root, path, stat) for top in tops for path, stat in _walk(root, top)
            if path.suffix.lower() in IMAGE]


def references(root: Path) -> dict:
    """Reference pictures grouped by folder, the top-level overview sheets first."""
    groups: dict[str, list] = {}
    notes = []
    for top in REFERENCE_DIRS:
        for path, stat in _walk(root, top):
            suffix = path.suffix.lower()
            if suffix in IMAGE:
                groups.setdefault(path.parent.relative_to(root).as_posix(), []).append(_picture(root, path, stat))
            elif suffix in NOTE_SUFFIXES:
                notes.append({"path": path.relative_to(root).as_posix(), "name": path.name})
    ordered = sorted(groups.items(), key=lambda item: (item[0].count("/"), item[0]))
    return {"groups": [{"folder": folder, "images": images} for folder, images in ordered],
            "count": sum(len(images) for images in groups.values()), "notes": notes}


def _picture_groups(root: Path) -> list[dict]:
    by_folder: dict[str, list] = {}
    for picture in _pictures(root, PROCESS_DIRS):
        by_folder.setdefault(picture["path"].rpartition("/")[0], []).append(picture)
    events = []
    for folder, pictures in by_folder.items():
        pictures.sort(key=lambda item: item["t"])
        start = 0
        for index in range(1, len(pictures) + 1):
            if index == len(pictures) or pictures[index]["t"] - pictures[index - 1]["t"] > GAP_SECONDS:
                batch = pictures[start:index]
                events.append({"kind": "images", "t": batch[-1]["t"], "time": batch[-1]["modified"],
                               "started": batch[0]["modified"], "folder": folder, "count": len(batch),
                               "images": batch[-GROUP_IMAGES:]})
                start = index
    return events


def _check_events(root: Path) -> list[dict]:
    events = []
    for path, stat in _walk(root, "checks"):
        if path.suffix.lower() != ".json" or stat.st_size > 50_000_000:
            continue
        data = read_json(path)
        if not isinstance(data.get("status"), str):
            continue
        count = lambda key: len(data[key]) if isinstance(data.get(key), list) else None  # noqa: E731
        events.append({"kind": "check", "t": round(stat.st_mtime, 3), "time": _iso(stat.st_mtime),
                       "path": path.relative_to(root).as_posix(), "name": path.name, "status": data["status"],
                       "frames_checked": data.get("frames_checked"), "frames_total": data.get("frames_total"),
                       "hits": count("hits"), "limit_violations": count("limit_violations"),
                       "ground": count("ground")})
    return events


def _commit_events(root: Path) -> list[dict]:
    if not (root / ".git").exists():        # only a project's own history, never a parent repository's
        return []
    log = git(root, "log", "-n", "300", "--format=%H%x1f%ct%x1f%s")
    events = []
    for line in (log or "").splitlines():
        commit, _, rest = line.partition("\x1f")
        stamp, _, subject = rest.partition("\x1f")
        if stamp.isdecimal():
            events.append({"kind": "commit", "t": int(stamp), "time": _iso(int(stamp)),
                           "commit": commit[:10], "subject": subject})
    return events


def _release_events(root: Path) -> list[dict]:
    try:
        folders = [path for path in within(root, root / "releases").iterdir() if path.is_dir()]
    except (OSError, OutsideRoot):
        return []
    events = []
    for folder in folders:
        note = folder / "NOTE.md"
        try:
            stamp = (note if note.is_file() else folder).stat().st_mtime
        except OSError:
            continue
        events.append({"kind": "release", "t": round(stamp, 3), "time": _iso(stamp), "name": folder.name})
    return events


def timeline(root: Path, since: float | None = None, until: float | None = None, runs=()) -> dict:
    """Dated facts in the order they happened: pictures, check reports, commits, releases and dispatched runs."""
    events = [*_picture_groups(root), *_check_events(root), *_commit_events(root), *_release_events(root), *runs]
    if since is not None:
        events = [event for event in events if event["t"] >= since]
    if until is not None:
        events = [event for event in events if event["t"] <= until]
    events.sort(key=lambda event: event["t"])
    counts: dict[str, int] = {}
    for event in events:
        counts[event["kind"]] = counts.get(event["kind"], 0) + (event["count"] if event["kind"] == "images" else 1)
    return {"events": events, "counts": counts,
            "conventions": {"pictures": list(PROCESS_DIRS), "references": list(REFERENCE_DIRS)}}


def videos(root: Path) -> dict:
    """Every video in the project, newest first, sorted into finished films, reference footage and the rest."""
    cached = _video_cache.get(root)
    if cached is not None and time.monotonic() - cached[0] < 20:
        return cached[1]
    groups = {"films": [], "references": [], "process": []}
    for folder, folders, files in os.walk(root):
        folders[:] = [name for name in folders if not name.startswith((".", "__"))]
        for name in files:
            path = Path(folder) / name
            if path.suffix.lower() not in VIDEO:
                continue
            try:
                if path.is_symlink():
                    continue
                item = _picture(root, path, path.stat())
            except OSError:
                continue
            top = item["path"].split("/", 1)[0]
            kind = "references" if top in REFERENCE_DIRS else "films" if top in FILM_DIRS else "process"
            groups[kind].append(item)
    for items in groups.values():
        items.sort(key=lambda item: item["t"], reverse=True)
    result = {**groups, "latest": groups["films"][0] if groups["films"] else None,
              "count": sum(len(items) for items in groups.values())}
    _video_cache[root] = (time.monotonic(), result)
    return result


def cover(root: Path) -> dict | None:
    """The picture that stands for a project: ``export/scene/cover.png`` when it exists."""
    for name in ("export/scene/cover.png", "export/scene/cover.jpg"):
        path = root / name
        try:
            if path.is_file() and not path.is_symlink():
                return _picture(root, path, path.stat())
        except OSError:
            continue
    return None


def summary(root: Path) -> dict:
    """Counts for a project's header. Each number is a count of files that exist now."""
    found = videos(root)
    checks = _check_events(root)
    process = _pictures(root, PROCESS_DIRS)
    latest = max((item["t"] for item in (*process, *checks)), default=None)
    scene = scene_meta(root, SCENE_DEFAULT)
    return {
        "references": references(root)["count"], "pictures": len(process),
        "checks": {"total": len(checks), **{status: sum(1 for item in checks if item["status"] == status)
                                           for status in {item["status"] for item in checks}}},
        "releases": len(_release_events(root)),
        "scene": None if scene is None else {key: scene[key] for key in ("scene", "part_count", "piece_count",
                                                                        "frame_count", "modified", "fps")},
        "latest": _iso(latest) if latest else None,
        "videos": {"count": found["count"], "films": len(found["films"]), "latest": found["latest"]},
        "cover": cover(root),
    }


# ---------------------------------------------------------------- scene packages

def _scene_dir(root: Path, name: str) -> Path:
    folder = relative(root, name or SCENE_DEFAULT)
    if not (folder / "scene.json").is_file():
        raise FileNotFoundError("找不到场景包")
    return folder


def scene_meta(root: Path, name: str = SCENE_DEFAULT) -> dict | None:
    """Parts, pieces and materials of a scene package, plus the size of its animation if it has one."""
    try:
        folder = _scene_dir(root, name)
    except (FileNotFoundError, OutsideRoot):
        return None
    cached = _meta_cache.get(folder)
    if cached is not None and time.monotonic() - cached[0] < 2:      # a page load asks once per mesh
        return cached[1]
    result = _read_scene(root, folder)
    _meta_cache[folder] = (time.monotonic(), result)
    return result


def _read_scene(root: Path, folder: Path) -> dict:
    data = read_json(folder / "scene.json")
    materials = data.get("materials") if isinstance(data.get("materials"), dict) else {}
    parts, pieces = [], 0
    for part in data.get("parts") or []:
        if not isinstance(part, dict) or not isinstance(part.get("id"), str):
            continue
        listed = []
        for piece in part.get("pieces") or []:
            mesh = piece.get("mesh") if isinstance(piece, dict) else None
            if not isinstance(mesh, str) or not mesh.lower().endswith(".stl"):
                continue
            try:
                size = within(folder, folder / mesh).stat().st_size
            except (OutsideRoot, OSError):
                continue
            listed.append({"name": piece.get("name") or Path(mesh).stem, "material": piece.get("material"),
                           "mesh": mesh, "size": size})
        pieces += len(listed)
        parts.append({"id": part["id"], "pieces": listed,
                      "matrix": part.get("matrix") if isinstance(part.get("matrix"), list) else None,
                      "group": part.get("group") if isinstance(part.get("group"), str) else "",
                      "hidden": part.get("hidden") is True})
    result = {
        "scene": folder.relative_to(root).as_posix(), "unit": data.get("unit", "mm"), "up": data.get("up", "+Z"),
        "front": data.get("front", "-Y"), "materials": materials, "parts": parts, "part_count": len(parts),
        "piece_count": pieces, "modified": _iso((folder / "scene.json").stat().st_mtime),
        "bytes": sum(piece["size"] for part in parts for piece in part["pieces"]),
        "frame_count": 0, "fps": None, "events": [], "hidden_frames": {},
        "version": int((folder / "scene.json").stat().st_mtime),
        "warnings": [str(item) for item in data.get("warnings") or []][:50],
        "source": data.get("source") if isinstance(data.get("source"), dict) else None,
    }
    packed = _animation(folder, [part["id"] for part in parts])
    if packed is not None:
        result.update(frame_count=packed["frame_count"], fps=packed["fps"], events=packed["events"],
                      hidden_frames=packed["hidden"], version=max(result["version"], packed["version"]))
    return result


def _animation(folder: Path, order: list[str]) -> dict | None:
    """Pack ``animation.json`` once per file version: float32, frame by frame, 12 numbers per part.

    The numbers are the first three rows of each row-major 4x4 world matrix, in the scene's part order.
    A part without a track keeps the identity matrix.
    """
    path = folder / "animation.json"
    try:
        stat = path.stat()
    except OSError:
        return None
    key = (str(path), stat.st_mtime_ns, stat.st_size, tuple(order))
    with _animation_lock:
        cached = _animation_cache.get(key)
        if cached is None:
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                tracks = data["tracks"]
                count = int(data.get("frame_count") or max(len(track) for track in tracks.values()))
            except (OSError, ValueError, KeyError, TypeError):
                return None
            identity = [1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0, 0]
            values = array.array("f")
            for frame in range(count):
                for name in order:
                    track = tracks.get(name)
                    matrix = track[min(frame, len(track) - 1)] if track else None
                    values.extend(matrix[:12] if matrix and len(matrix) >= 12 else identity)
            if values.itemsize != 4:
                return None
            if sys.byteorder != "little":
                values.byteswap()
            events = [{"frame": int(event["frame"]), "name": str(event.get("name", ""))}
                      for event in data.get("events") or [] if isinstance(event, dict) and "frame" in event]
            hidden = {}
            for name, spans in (data.get("hidden") or {}).items() if isinstance(data.get("hidden"), dict) else ():
                kept = [[int(span[0]), int(span[1])] for span in spans
                        if isinstance(span, list) and len(span) == 2 and all(isinstance(edge, int) for edge in span)]
                if name in order and kept:
                    hidden[name] = kept
            cached = {"frame_count": count, "fps": data.get("fps") or 30, "events": events, "hidden": hidden,
                      "version": int(stat.st_mtime), "bytes": values.tobytes()}
            _animation_cache.clear()        # one animation in memory at a time
            _animation_cache[key] = cached
    return cached


def scene_animation(root: Path, name: str) -> bytes:
    folder = _scene_dir(root, name)
    meta = scene_meta(root, name)
    packed = _animation(folder, [part["id"] for part in meta["parts"]]) if meta else None
    if packed is None:
        raise FileNotFoundError("这个场景包没有动画")
    return packed["bytes"]


def scene_mesh(root: Path, name: str, mesh: str) -> Path:
    """A mesh is served only when the scene file lists it."""
    folder = _scene_dir(root, name)
    meta = scene_meta(root, name)
    listed = {piece["mesh"] for part in meta["parts"] for piece in part["pieces"]} if meta else set()
    if mesh not in listed:
        raise OutsideRoot("场景包没有登记这个网格")
    return within(folder, folder / mesh)


# ---------------------------------------------------------------- thumbnails

def thumbnail(root: Path, name: str, width: int) -> tuple[Path, str]:
    """A cached, downscaled JPEG of a project picture. Falls back to the original when it cannot be made."""
    path = relative(root, name)
    kind = IMAGE.get(path.suffix.lower())
    if kind is None:
        raise OutsideRoot("只能给图片生成缩略图")
    if not path.is_file():
        raise FileNotFoundError("找不到文件")
    if width not in THUMB_WIDTHS:
        raise ValueError("缩略图宽度无效")
    stat = path.stat()
    digest = hashlib.sha256(f"{path}|{stat.st_mtime_ns}|{stat.st_size}|{width}".encode("utf-8")).hexdigest()[:32]
    cache = Path(tempfile.gettempdir()) / "mechharness-workbench-thumbs"
    target = cache / f"{digest}.jpg"
    if target.is_file():
        return target, "image/jpeg"
    try:
        from PIL import Image
    except ImportError:
        return path, kind
    with _thumb_slots:
        try:
            cache.mkdir(parents=True, exist_ok=True)
            with Image.open(path) as image:
                image.draft("RGB", (width, width))
                if image.width <= width:
                    return path, kind
                image.thumbnail((width, width * 4))
                if image.mode in ("RGBA", "LA", "P"):
                    image = image.convert("RGBA")
                    flat = Image.new("RGB", image.size, (20, 20, 22))
                    flat.paste(image, mask=image.getchannel("A"))
                    image = flat
                elif image.mode != "RGB":
                    image = image.convert("RGB")
                partial = target.with_name(f"{digest}.{os.getpid()}.{threading.get_ident()}.tmp")
                image.save(partial, "JPEG", quality=82)
                partial.replace(target)
        except (OSError, ValueError, SyntaxError):
            return path, kind
    return target, "image/jpeg"
