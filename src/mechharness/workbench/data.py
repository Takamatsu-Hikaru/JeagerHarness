"""Read the repository and project files used by the dashboard."""

from html import escape
from pathlib import Path, PureWindowsPath
from urllib.parse import unquote, urlencode, urlsplit

from .. import mechanism_library
from . import markdown, runs
from .paths import OutsideRoot, project_titles, read_json, read_text, relative, within


VIEWER = "docs/proposals/2026-11-18-demo3/VIEWER.md"
TEXT_EXTENSIONS = {".md", ".txt", ".py", ".json", ".log", ".csv", ".toml", ".yaml", ".yml"}


STATUS_WORDS = {"pass": "已完成，通过", "fail": "已做，未通过", "error": "出错", "not_checked": "已做，未检查"}


def _step_labels(status: dict) -> dict:
    """What to print in the status column of a proposal's order table.

    Two shapes are read: ``{"1": "text"}`` and ``{"steps": {"1": {"label": ..., "status": ...}}}``.
    A step record without a label is described by its status word.
    """
    labels = {key: value for key, value in status.items() if isinstance(value, str) and value.strip() and key != "date"}
    steps = status.get("steps")
    for key, record in (steps.items() if isinstance(steps, dict) else ()):
        if isinstance(record, str) and record.strip():
            labels[key] = record
        elif isinstance(record, dict):
            label = record.get("label")
            word = STATUS_WORDS.get(record.get("status"))
            if isinstance(label, str) and label.strip():
                labels[key] = label
            elif word:
                labels[key] = word
    return labels


class Data:
    def __init__(self, repository: Path, projects: tuple[Path, ...]):
        self.repository = repository
        self.projects = projects
        self.repository_id = projects.index(repository)
        self.titles = project_titles(repository)

    def project(self, identifier: str) -> Path:
        try:
            if not identifier.isascii() or not identifier.isdecimal():
                raise ValueError
            return self.projects[int(identifier)]
        except (ValueError, IndexError):
            raise OutsideRoot("项目编号无效") from None

    def project_list(self) -> dict:
        return {
            "projects": [{"id": index, "name": path.name, "path": str(path), "title": self.titles.get(path, "")}
                         for index, path in enumerate(self.projects)],
            "viewer": self.document_url(self.repository / VIEWER),
        }

    def document_url(self, path: Path, anchor="") -> str | None:
        if path.suffix.lower() not in TEXT_EXTENSIONS:
            return None
        for index, root in enumerate(self.projects):
            if path.is_relative_to(root):
                name = path.relative_to(root)
                if any(part.startswith(".") or ":" in part for part in name.parts):
                    continue
                query = {"project": index, "path": name.as_posix()}
                if anchor:
                    query["anchor"] = unquote(anchor)
                return "/#document?" + urlencode(query)
        return None

    def link_from(self, source: Path):
        def link(target: str) -> str | None:
            remote = markdown.web_link(target)
            if remote:
                return remote
            try:
                location, _, anchor = target.partition("#")
                location = unquote(location)
                windows = PureWindowsPath(location)
                if windows.drive and not windows.is_absolute():
                    return None
                if not windows.drive and urlsplit(location).scheme:
                    return None
                if location.startswith(("//", "\\\\")):
                    return None
                candidate = (source.parent / location).resolve() if location else source
                if not any(candidate.is_relative_to(root) for root in self.projects):
                    return None
                return self.document_url(candidate, anchor)
            except (OSError, RuntimeError, ValueError):
                return None
        return link

    def run_list(self) -> dict:
        items = [item for i, project in enumerate(self.projects) for item in runs.records(project, i)]
        return {"runs": [run for _, run in sorted(items, key=lambda item: item[0], reverse=True)]}

    def run(self, project_id: str, identifier: str) -> dict:
        if not identifier or any(c in identifier for c in ("/", "\\", "\0")) or identifier.startswith("."):
            raise OutsideRoot("任务编号无效")
        project = self.project(project_id)
        entries = runs.records(project, int(project_id), detail_id=identifier)
        if not entries:
            raise FileNotFoundError("找不到任务")
        detail = entries[0][1]
        detail["work_project"] = self._work_project(detail.get("cwd"), int(project_id))
        detail["window"] = {"since": runs.timestamp(detail.get("started")),
                            "until": runs.timestamp(detail.get("finished"))}
        for key in ("order", "last_message", "report", "addendum"):
            source = detail["source_files"].get(key)
            if source:
                detail[key + "_html"] = markdown.render(detail[key], self.link_from(Path(source)))
        return detail

    def deliverables(self) -> dict:
        from . import deliverables

        result = []
        for index, root in enumerate(self.projects):
            versions = deliverables.releases(root)
            for version in versions:
                note = version.pop("note")
                source = Path(version.pop("note_path"))
                version["note_html"] = markdown.render(note, self.link_from(source)) if note else ""
            result.append({"id": index, "name": root.name, "path": str(root), "releases": versions,
                           "checks": deliverables.checks(root), "previews": deliverables.previews(root)})
        return {"projects": result}

    def media(self, project_id: str, name: str):
        from . import deliverables

        return deliverables.media(self.project(project_id), name)

    def library(self, query: str, tier: str) -> dict:
        directory = within(self.repository, self.repository / "methods/mechanism-library")
        catalog = within(directory, directory / "catalog.json")
        if tier and tier not in mechanism_library.TIERS:
            raise ValueError("素材层级无效")
        result = mechanism_library.action("search", {
            "library_path": directory, "query": query, "tier": tier or None,
        })
        listed = read_json(catalog)
        full = {entry.get("id"): entry for entry in listed.get("entries", []) if isinstance(entry, dict)}
        for hit in result["entries"]:
            entry = full.get(hit["id"], {})
            hit["status"] = entry.get("status")
            hit["counterexample"] = any(key in (entry.get("files") or {}) for key in ("bad", "verify", "checks"))
            hit["images"] = self._entry_images(directory, entry)
            hit["external"] = entry.get("tier") == "reference" and bool((entry.get("source") or {}).get("url"))
        counts = {tag: sum(1 for entry in full.values() if tag in entry.get("uses", ()))
                  for tag in listed.get("use_tags", [])}
        return {**result, "use_tags": listed.get("use_tags", []), "use_counts": counts,
                "total": len(full), "tiers": sorted(mechanism_library.TIERS)}

    def _entry_images(self, directory: Path, entry: dict) -> list[dict]:
        """Preview pictures an entry lists, as files that exist inside the library folder."""
        preview = entry.get("preview") if isinstance(entry.get("preview"), dict) else {}
        images = []
        for item in preview.get("images") or []:
            name = item.get("file") if isinstance(item, dict) else None
            if not isinstance(name, str):
                continue
            try:
                path = within(directory, directory / name)
                stamp = int(path.stat().st_mtime)
            except (OutsideRoot, OSError):
                continue
            images.append({"project": self.repository_id, "path": path.relative_to(self.repository).as_posix(),
                           "caption": item.get("caption", ""), "v": stamp})
        return images

    def _entry_view(self, directory: Path, entry: dict) -> dict | None:
        """Where the 3D viewer can show this entry: a registered project, a scene package and a part list."""
        preview = entry.get("preview") if isinstance(entry.get("preview"), dict) else {}
        view = preview.get("view")
        if not isinstance(view, dict) or not isinstance(view.get("scene"), str):
            return None
        try:
            scene = Path(view["scene"])
            scene = scene.resolve() if scene.is_absolute() else within(directory, directory / scene)
        except (OutsideRoot, OSError, ValueError):
            return None
        owner = self._work_project(str(scene), None)
        if owner is None or not (scene / "scene.json").is_file():
            return None
        return {"project": owner, "scene": scene.relative_to(self.projects[owner]).as_posix(),
                "parts": [name for name in view.get("parts") or [] if isinstance(name, str)],
                "anchor": view.get("anchor") if isinstance(view.get("anchor"), str) else None,
                "focus": [name for name in view.get("focus") or [] if isinstance(name, str)],
                "frames": [{"label": str(item.get("label", "")), "frame": int(item["frame"])}
                           for item in view.get("frames") or []
                           if isinstance(item, dict) and isinstance(item.get("frame"), int)]}

    def entry(self, identifier: str) -> dict:
        directory = within(self.repository, self.repository / "methods/mechanism-library")
        within(directory, directory / "catalog.json")
        try:
            entry = mechanism_library.action("get", {"library_path": directory, "id": identifier})["entry"]
        except ValueError:
            raise FileNotFoundError("找不到素材条目") from None
        files = [{"role": key, "path": f"methods/mechanism-library/{name}",
                  "url": self.link_from(directory / "catalog.json")(name)}
                 for key, name in entry.get("files", {}).items()]
        result = {**entry, "source_files": files, "images": self._entry_images(directory, entry),
                  "view": self._entry_view(directory, entry)}
        source = entry.get("source", {}).get("path") if isinstance(entry.get("source"), dict) else None
        if isinstance(source, str):
            for index, root in enumerate(self.projects):
                try:
                    inside = Path(source).resolve().is_relative_to(root)
                except (OSError, ValueError):
                    inside = False
                if inside and root != self.repository:
                    result["deliverables"] = f"/#observe?project={index}&tab=deliverables"
        return result

    def _work_project(self, cwd, fallback):
        """The registered project that contains a path; the deepest one when projects are nested."""
        try:
            path = Path(cwd).resolve() if isinstance(cwd, str) and Path(cwd).is_absolute() else None
        except (OSError, ValueError):
            path = None
        owners = [index for index, root in enumerate(self.projects) if path is not None and path.is_relative_to(root)]
        return max(owners, key=lambda index: len(self.projects[index].parts)) if owners else fallback

    def _run_events(self, project_index: int) -> list[dict]:
        events = []
        for index, root in enumerate(self.projects):
            for _, run in runs.records(root, index):
                if self._work_project(run.get("cwd"), index) != project_index:
                    continue
                started = runs.timestamp(run.get("started"))
                if started is not None:
                    events.append({"kind": "run", "t": started, "time": run["started"], "id": run["id"],
                                   "project": index, "title": run["title"], "status": run["status"],
                                   "model": run.get("model"), "elapsed_seconds": run.get("elapsed_seconds")})
        return events

    def observe(self, project_id: str) -> dict:
        from . import observe

        root = self.project(project_id)
        index = int(project_id)
        active = [event for event in self._run_events(index) if event["status"] == "running"]
        return {"id": index, "name": root.name, "title": self.titles.get(root, ""), "path": str(root),
                **observe.summary(root), "running": active}

    def demos(self) -> dict:
        """One card per registered project: what there is to look at."""
        from . import observe

        cards = []
        for index, root in enumerate(self.projects):
            scene = observe.scene_meta(root, observe.SCENE_DEFAULT)
            found = observe.videos(root)
            cards.append({
                "id": index, "name": root.name, "title": self.titles.get(root, ""), "path": str(root),
                "scene": None if scene is None else {key: scene[key] for key in ("part_count", "frame_count", "fps", "modified")},
                "cover": observe.cover(root), "films": len(found["films"]), "videos": found["count"], "latest": found["latest"],
            })
        return {"projects": cards}

    def videos(self, project_id: str) -> dict:
        from . import observe

        return observe.videos(self.project(project_id))

    def references(self, project_id: str) -> dict:
        from . import observe

        root = self.project(project_id)
        result = observe.references(root)
        for note in result["notes"]:
            note["url"] = self.document_url(root / note["path"])
        return result

    def timeline(self, project_id: str, since: str, until: str) -> dict:
        from . import observe

        root = self.project(project_id)
        window = [float(value) if value else None for value in (since, until)]
        return observe.timeline(root, *window, runs=self._run_events(int(project_id)))

    def scene(self, project_id: str, name: str) -> dict:
        from . import observe

        meta = observe.scene_meta(self.project(project_id), name or observe.SCENE_DEFAULT)
        if meta is None:
            raise FileNotFoundError("找不到场景包")
        return meta

    def _proposal_sets(self):
        root = within(self.repository, self.repository / "docs/proposals")
        for folder in sorted(root.glob("*"), reverse=True):
            try:
                resolved = within(root, folder)
                if resolved.is_dir():
                    yield resolved
            except OutsideRoot:
                continue

    def proposals(self) -> dict:
        groups = []
        for folder in self._proposal_sets():
            try:
                readme = within(folder, folder / "README.md")
                if not readme.is_file():
                    continue
                docs = []
                for path in sorted(folder.glob("*.md"), key=lambda item: (item.name != "README.md", item.name)):
                    doc = within(folder, path)
                    docs.append({"name": path.name, "title": runs._title(read_text(doc), path.stem),
                                 "path": doc.relative_to(self.repository).as_posix()})
            except (OSError, OutsideRoot):
                continue
            groups.append({"id": folder.name, "title": docs[0]["title"], "documents": docs})
        return {"project": self.repository_id, "proposals": groups}

    def lessons(self, query: str) -> dict:
        lessons = []
        term = query.strip().casefold()
        for folder in self._proposal_sets():
            try:
                doc = within(folder, folder / "LESSONS.md")
                if not doc.is_file():
                    continue
                lines = read_text(doc).splitlines()
            except (OSError, OutsideRoot):
                continue
            group = None
            i = 0
            while i < len(lines):
                match = markdown.HEADING.match(lines[i])
                if match and len(match[1]) == 2:
                    group = next((name for name in ("通用", "专用") if match[2].startswith(name)), None)
                table = markdown.table_at(lines, i) if group else None
                if table is None:
                    i += 1
                    continue
                headers, rows, i = table
                for row in rows:
                    if term in " ".join((group, folder.name, *row)).casefold():
                        lessons.append({
                            "group": group, "proposal": folder.name, "source": self.document_url(doc),
                            "columns": [{"label": label, "html": markdown.inline(text, self.link_from(doc))}
                                        for label, text in zip(headers, row)],
                        })
        return {"lessons": lessons}

    def document(self, project_id: str, name: str) -> dict:
        project = self.project(project_id)
        if any(part.startswith(".") for part in PureWindowsPath(name).parts):
            raise OutsideRoot("该路径无法在工作台打开")
        path = relative(project, name)
        if self.document_url(path) is None:
            raise OutsideRoot("该文件类型无法在工作台打开")
        if not path.is_file():
            raise FileNotFoundError("找不到文档")
        text = read_text(path)
        title = path.name
        if path.suffix.lower() == ".md":
            steps = None
            if path.name == "README.md" and path.parent.parent == self.repository / "docs/proposals":
                status = read_json(within(path.parent, path.parent / "status.json"))
                steps = _step_labels(status)
            html = markdown.render(text, self.link_from(path), steps)
            title = runs._title(text, title)
        else:
            html = f"<pre><code>{escape(text)}</code></pre>"
        return {"title": title, "path": path.relative_to(project).as_posix(), "html": html}
