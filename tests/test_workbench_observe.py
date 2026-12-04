"""The project view of the workbench: pictures, references, scene packages, thumbnails and static files."""

import json
import os
import struct
from urllib.error import HTTPError

import pytest
from PIL import Image

from mechharness.workbench import observe
from mechharness.workbench.data import Data
from mechharness.workbench.paths import project_roots
from test_workbench import http, workspace, write, write_json  # noqa: F401  (fixtures)

BASE = 1_700_000_000


def picture(path, when, size=(64, 48), colour=(200, 40, 30)):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, colour).save(path)
    os.utime(path, (when, when))
    return path


def stl(path, triangles=1):
    path.parent.mkdir(parents=True, exist_ok=True)
    facet = struct.pack("<12fH", 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0)
    path.write_bytes(b"test".ljust(80, b"\0") + struct.pack("<I", triangles) + facet * triangles)
    return path


@pytest.fixture
def observed(workspace):
    repo, project = workspace
    picture(project / "notes/round1/front.png", BASE)
    picture(project / "notes/round1/side.png", BASE + 60)
    picture(project / "notes/round1/later.png", BASE + 60 + observe.GAP_SECONDS + 5)
    picture(project / "film/frames/0001.png", BASE)                    # a frame dump is not a work picture
    picture(project / "references/sheet.jpg", BASE - 500)
    picture(project / "references/crops/head.jpg", BASE - 400)
    write(project, "references/crops/urls.txt", "https://example.com/a")
    check = write_json(project, "checks/review/path.json", {"status": "pass", "frames_checked": 4, "hits": []})
    os.utime(check, (BASE + 30, BASE + 30))
    stl(project / "export/scene/meshes/body.stl")
    stl(project / "export/scene/meshes/unlisted.stl")
    write_json(project, "export/scene/scene.json", {
        "unit": "mm", "materials": {"red": {"color": [0.7, 0, 0]}},
        "parts": [{"id": "body", "pieces": [{"name": "body", "material": "red", "mesh": "meshes/body.stl"},
                                            {"name": "gone", "material": "red", "mesh": "meshes/missing.stl"},
                                            {"name": "out", "material": "red", "mesh": "../../checks/review/path.json"}]},
                  {"id": "arm", "pieces": []}]})
    identity = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    moved = [1, 0, 0, 5, 0, 1, 0, 6, 0, 0, 1, 7, 0, 0, 0, 1]
    write_json(project, "export/scene/animation.json", {
        "fps": 24, "frame_count": 2, "tracks": {"body": [identity, moved]}, "events": [{"frame": 1, "name": "land"}]})
    return repo, project


def test_timeline_groups_pictures_and_orders_facts(observed, http):
    _, project = observed
    before = sorted(p.as_posix() for p in project.rglob("*"))
    summary = json.load(http("/api/observe", {"project": 0}))
    assert (summary["pictures"], summary["references"], summary["checks"]) == (3, 2, {"total": 1, "pass": 1})
    assert summary["scene"]["part_count"] == 2 and summary["scene"]["frame_count"] == 2

    timeline = json.load(http("/api/timeline", {"project": 0}))
    assert timeline["counts"]["images"] == 3 and timeline["counts"]["check"] == 1
    times = [event["t"] for event in timeline["events"]]
    assert times == sorted(times)
    groups = [event for event in timeline["events"] if event["kind"] == "images"]
    assert [(group["folder"], group["count"]) for group in groups] == [("notes/round1", 2), ("notes/round1", 1)]
    assert [image["name"] for image in groups[0]["images"]] == ["front.png", "side.png"]
    assert not any("film" in image["path"] for group in groups for image in group["images"])
    check = next(event for event in timeline["events"] if event["kind"] == "check")
    assert (check["path"], check["status"], check["frames_checked"], check["hits"]) == ("checks/review/path.json", "pass", 4, 0)

    window = json.load(http("/api/timeline", {"project": 0, "since": BASE + 100}))
    assert [event["kind"] for event in window["events"] if event["t"] < BASE + 10_000] == ["images"]
    assert window["events"][0]["images"][0]["name"] == "later.png"

    references = json.load(http("/api/references", {"project": 0}))
    assert [(group["folder"], len(group["images"])) for group in references["groups"]] == [("references", 1), ("references/crops", 1)]
    assert references["notes"][0]["url"].startswith("/#document?")
    assert before == sorted(p.as_posix() for p in project.rglob("*"))      # read-only


def test_run_detail_names_where_and_when_the_work_happened(workspace):
    repo, _ = workspace
    detail = Data(repo, project_roots(repo)).run("0", "first")
    assert detail["work_project"] == 0
    assert detail["window"]["until"] - detail["window"]["since"] == 90


def test_scene_package_serves_only_listed_meshes(observed, http):
    _, project = observed
    scene = json.load(http("/api/scene", {"project": 0}))
    assert [part["id"] for part in scene["parts"]] == ["body", "arm"]
    assert [piece["mesh"] for piece in scene["parts"][0]["pieces"]] == ["meshes/body.stl"]     # missing and outside ones dropped
    assert (scene["frame_count"], scene["fps"], scene["events"]) == (2, 24, [{"frame": 1, "name": "land"}])

    mesh = http("/scene/mesh", {"project": 0, "scene": "export/scene", "mesh": "meshes/body.stl", "v": scene["version"]})
    assert mesh.read() == (project / "export/scene/meshes/body.stl").read_bytes()
    assert "immutable" in mesh.headers["Cache-Control"]
    for name in ("meshes/unlisted.stl", "../../checks/review/path.json", "scene.json"):
        with pytest.raises(HTTPError) as refused:
            http("/scene/mesh", {"project": 0, "scene": "export/scene", "mesh": name})
        assert refused.value.code == 403
    for name in ("export/none", "../repo"):
        with pytest.raises(HTTPError) as missing:
            http("/api/scene", {"project": 0, "scene": name})
        assert missing.value.code in (403, 404)

    packed = http("/scene/animation", {"project": 0, "scene": "export/scene"}).read()
    values = struct.unpack("<48f", packed)                     # 2 frames x 2 parts x 12 numbers
    assert values[:12] == (1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0)                 # body, frame 0
    assert values[24:36] == (1, 0, 0, 5, 0, 1, 0, 6, 0, 0, 1, 7)               # body, frame 1
    assert values[12:24] == values[36:48] == (1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0)   # a part without a track stays put


def test_thumbnails_and_static_files(observed, http):
    _, project = observed
    picture(project / "notes/big.png", BASE, size=(1200, 600))
    small = http("/thumb", {"project": 0, "path": "notes/big.png", "w": 240})
    assert small.headers["Content-Type"] == "image/jpeg"
    path = project / "thumb.jpg"
    path.write_bytes(small.read())
    with Image.open(path) as image:
        assert image.size == (240, 120)
    path.unlink()
    same = http("/thumb", {"project": 0, "path": "notes/round1/front.png", "w": 240})     # already small: served as is
    assert same.headers["Content-Type"] == "image/png"
    for params, code in (({"project": 0, "path": "notes/big.png", "w": 241}, 400),
                         ({"project": 0, "path": "notes/big.png", "w": "x"}, 400),
                         ({"project": 0, "path": "checks/review/path.json", "w": 240}, 403),
                         ({"project": 0, "path": "../repo/config/workbench.json", "w": 240}, 403),
                         ({"project": 0, "path": "notes/none.png", "w": 240}, 404)):
        with pytest.raises(HTTPError) as refused:
            http("/thumb", params)
        assert refused.value.code == code

    for name, kind in (("app.js", "text/javascript"), ("viewer.js", "text/javascript"), ("app.css", "text/css")):
        with http("/static/" + name) as response:
            assert response.headers["Content-Type"].startswith(kind) and len(response.read()) > 1000
            assert "script-src 'self'" in response.headers["Content-Security-Policy"]
    for name in ("server.py", "../server.py", "none.js"):
        with pytest.raises(HTTPError) as missing:
            http("/static/" + name)
        assert missing.value.code == 404


def test_library_pictures_and_view(workspace):
    repo, _ = workspace
    library = repo / "methods/mechanism-library"
    catalog = json.loads((library / "catalog.json").read_text(encoding="utf-8"))
    entry = next(item for item in catalog["entries"] if item["id"] == "native.captured-hinge")
    entry["preview"] = {
        "images": [{"file": "previews/hinge.png", "caption": "合拢"}, {"file": "../../outside.png", "caption": "越界"},
                   {"file": "previews/missing.png", "caption": "不存在"}],
        "view": {"scene": "previews/scenes/hinge", "parts": ["fork"], "anchor": None, "focus": ["leaf"],
                 "frames": [{"label": "合拢", "frame": 0}, {"label": "坏", "frame": "x"}]}}
    write_json(repo, "methods/mechanism-library/catalog.json", catalog)
    picture(library / "previews/hinge.png", BASE)
    picture(repo / "outside.png", BASE)
    write_json(library, "previews/scenes/hinge/scene.json", {"parts": []})
    data = Data(repo, project_roots(repo))
    listing = data.library("", "")
    hit = next(item for item in listing["entries"] if item["id"] == entry["id"])
    assert [image["caption"] for image in hit["images"]] == ["合拢"] and hit["counterexample"] and not hit["external"]
    assert listing["total"] == len(catalog["entries"]) and listing["use_counts"]["翻折"] > 0
    assert data.entry(entry["id"])["view"] == {
        "project": 1, "scene": "methods/mechanism-library/previews/scenes/hinge", "parts": ["fork"], "anchor": None,
        "focus": ["leaf"], "frames": [{"label": "合拢", "frame": 0}]}
    other = next(item for item in catalog["entries"] if item["id"] == "reference.bosl2-gears")
    assert data.entry(other["id"])["view"] is None and data.entry(other["id"])["images"] == []
    assert next(item for item in listing["entries"] if item["id"] == other["id"])["external"]


def test_real_catalogue_previews_exist():
    """Every picture and scene the shipped catalogue names is in the repository."""
    library = observe.Path(__file__).resolve().parents[1] / "methods/mechanism-library"
    catalog = json.loads((library / "catalog.json").read_text(encoding="utf-8"))
    with_pictures = [entry for entry in catalog["entries"] if entry.get("preview")]
    assert len(with_pictures) >= 14
    for entry in with_pictures:
        for image in entry["preview"]["images"]:
            assert (library / image["file"]).is_file(), image["file"]
        scene = entry["preview"]["view"]["scene"]
        if not observe.Path(scene).is_absolute():
            assert (library / scene / "scene.json").is_file(), scene


def test_proposal_status_reads_step_records(workspace):
    repo, _ = workspace
    write_json(repo, "docs/proposals/demo/status.json", {"date": "2026-01-01", "steps": {
        "1": {"status": "pass", "label": "已完成，验收通过"}, "2": {"status": "fail"}}})
    html = Data(repo, project_roots(repo)).document("1", "docs/proposals/demo/README.md")["html"]
    assert "已完成，验收通过" in html and "已做，未通过" in html and "未开始" not in html
    write_json(repo, "docs/proposals/demo/status.json", {"steps": {"2": {"status": "pass"}}})
    html = Data(repo, project_roots(repo)).document("1", "docs/proposals/demo/README.md")["html"]
    assert html.count("未开始") == 1 and "已完成，通过" in html


def test_videos_are_sorted_into_films_references_and_the_rest(observed, http):
    _, project = observed
    for name, when in (("film/old.mp4", BASE), ("releases/v2/demo.mp4", BASE + 500), ("output/clip.webm", BASE + 100),
                       ("references/videos/toy.mp4", BASE + 900), ("candidates/a/try.mp4", BASE + 950),
                       (".cache/hidden.mp4", BASE + 999)):
        path = write(project, name, "video")
        os.utime(path, (when, when))
    found = json.load(http("/api/videos", {"project": 0}))
    assert [item["path"] for item in found["films"]] == ["releases/v2/demo.mp4", "output/clip.webm", "film/old.mp4"]
    assert found["latest"]["path"] == "releases/v2/demo.mp4"          # newest finished film, not newest video
    assert [item["path"] for item in found["references"]] == ["references/videos/toy.mp4"]
    assert [item["path"] for item in found["process"]] == ["candidates/a/try.mp4"]
    assert found["count"] == 5


def test_demo_cards_and_project_titles(observed):
    repo, project = observed
    write_json(repo, "config/workbench.json", {"projects": [{"path": "../project", "title": "示例 demo"}, "."]})
    picture(project / "export/scene/cover.png", BASE)
    write(project, "film/demo.mp4", "video")
    observe._video_cache.clear()
    data = Data(repo, project_roots(repo))
    assert [item["title"] for item in data.project_list()["projects"]] == ["示例 demo", ""]
    first, second = data.demos()["projects"]
    assert (first["title"], first["scene"]["part_count"], first["scene"]["frame_count"], first["films"]) == ("示例 demo", 2, 2, 1)
    assert first["cover"]["path"] == "export/scene/cover.png" and first["latest"]["name"] == "demo.mp4"
    assert second["scene"] is None and second["cover"] is None and second["films"] == 0
    assert data.observe("0")["title"] == "示例 demo" and data.observe("0")["videos"]["films"] == 1
    for bad in ({"projects": [3]}, {"projects": [{"title": "没有路径"}]}, {"projects": "x"}):
        write_json(repo, "config/workbench.json", bad)
        with pytest.raises(ValueError):
            project_roots(repo)


def test_scene_parts_can_start_hidden_and_leave_for_some_frames(observed, http):
    _, project = observed
    scene = json.loads((project / "export/scene/scene.json").read_text(encoding="utf-8"))
    scene["parts"][1].update(group="CAD 骨架", hidden=True)
    scene["warnings"] = ["arm: has shape keys"]
    write_json(project, "export/scene/scene.json", scene)
    animation = json.loads((project / "export/scene/animation.json").read_text(encoding="utf-8"))
    animation["hidden"] = {"body": [[1, 1], ["x", 2]], "nobody": [[0, 1]]}
    write_json(project, "export/scene/animation.json", animation)
    observe._meta_cache.clear()
    meta = json.load(http("/api/scene", {"project": 0}))
    assert [(part["group"], part["hidden"]) for part in meta["parts"]] == [("", False), ("CAD 骨架", True)]
    assert meta["hidden_frames"] == {"body": [[1, 1]]} and meta["warnings"] == ["arm: has shape keys"]
