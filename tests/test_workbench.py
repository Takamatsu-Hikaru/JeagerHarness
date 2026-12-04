import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import pytest

import mechharness
from mechharness.workbench import markdown
from mechharness.workbench.data import Data
from mechharness.workbench.git_state import changes, snapshot
from mechharness.workbench.paths import OutsideRoot, project_roots
from mechharness.workbench.runs import now, run_status, tail
from mechharness.workbench.server import make_server


REPO = Path(mechharness.__file__).resolve().parents[2]


def write(root, name, text):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def write_json(root, name, data):
    return write(root, name, json.dumps(data, ensure_ascii=False))


@pytest.fixture
def workspace(tmp_path):
    repo = tmp_path / "repo"
    project = tmp_path / "project"
    write_json(repo, "config/workbench.json", {"projects": ["../project", "."]})
    write(repo, "methods/mechanism-library/catalog.json",
          (REPO / "methods/mechanism-library/catalog.json").read_text(encoding="utf-8"))
    write(repo, "docs/proposals/demo/README.md", """# 实施提案

| 顺序 | 做什么 |
| --- | --- |
| 1 | 复用 |
| 2 | 检查 |
""")
    write(repo, "docs/proposals/demo/LESSONS.md", """# 两组经验

## 通用

| 证据 | 规则 | 进 harness 的位置 |
| --- | --- | --- |
| [样件](<../../../evidence/test data.txt>) | 复查轨迹 | [入口](README.md#实施提案) |

## 专用

| 证据 | 规则 | 进 harness 的位置 |
| --- | --- | --- |
| [现场](https://example.com) | 折叠时对齐 | 检查 |
""")
    write(repo, "evidence/test data.txt", "零件对 A/B")
    write(repo, "docs/proposals/2026-11-18-demo3/VIEWER.md", "# 查看器方案")
    write(project, "orders/first/order.md", "# 示例任务")
    write(project, "orders/first/log.txt", "\n".join(f"测试 {i}" for i in range(45)) + "\n")
    write(project, "orders/first/report.md", "# 已完成\n\n**实测通过**")
    write_json(project, "orders/first/run.json", {
        "id": "first", "model": "test-model", "started": "2026-11-01T00:00:00+00:00",
        "finished": "2026-11-01T00:01:30+00:00", "exit_code": 0, "cwd": str(project),
    })
    return repo, project


def test_config_and_run_readers(workspace, tmp_path):
    repo, project = workspace
    other = tmp_path / "another"
    scope = project_roots(repo, (other, project))
    assert scope == (project, repo, other)
    write(project, "orders/recent/order.md", "# 较新的任务")
    write_json(project, "orders/recent/run.json", {"started": now(), "status": "running", "pid": os.getpid()})
    data = Data(repo, scope)
    records = data.run_list()["runs"]
    assert [run["id"] for run in records] == ["recent", "first"]
    assert [run["status"] for run in records] == ["unknown", "done"]
    info = data.run("0", "first")
    assert info["elapsed_seconds"] == 90
    assert info["log"] == [f"测试 {i}" for i in range(5, 45)]
    assert "<strong>实测通过</strong>" in info["report_html"]


def test_run_status_observed_pid_and_exit():
    running = {"status": "running", "pid": os.getpid()}
    assert run_status(running, True, True) == "running"
    assert run_status({**running, "pid_identity": "different"}, True, True) == "unknown"
    assert run_status({**running, "pid": -1}, True, True) == "unknown"
    assert run_status({"exit_code": 0}, True, True) == "done"
    assert run_status({"exit_code": 5}, True, True) == "failed"
    assert run_status({"exit_code": 0}, False, True) == "unknown"
    assert run_status({"status": "done"}, True, True) == "unknown"


def test_tail_reads_large_and_utf16_logs(tmp_path):
    lines = ["早期" * 5000, *(f"行 {i}" for i in range(100))]
    for encoding in ("utf-8", "utf-16"):
        path = tmp_path / "log.txt"
        path.write_text("\n".join(lines), encoding=encoding)
        assert tail(path) == lines[-40:]


def test_legacy_flat_files(workspace):
    repo, project = workspace
    legacy = ("harness_feedback", "step2_appearance_gate", "refine1")
    for key in legacy:
        write(project, f"orders/ORDER_{key}.md", f"# {key}\n\n原始任务")
    write(project, "orders/ORDER_refine1_addendum.md", "# 任务补充")
    log = write(project, "orders/codex_harness.log", f"""日志
OpenAI Codex v0.1
--------
workdir: {project}
model: gpt-test
reasoning effort: high
--------
user
model: not-the-model
""")
    write(project, "orders/codex_step2.log", "")
    last = write(project, "orders/codex_harness_last.md", "最终答复")
    report = write(project, "orders/REPORT_refine1.md", "# 报告\n\n完成一项复查。")
    before = {path.name: path.read_bytes() for path in (project / "orders").iterdir() if path.is_file()}
    data = Data(repo, project_roots(repo))
    imported = {run["id"]: run for run in data.run_list()["runs"] if run["legacy"]}
    assert set(imported) == {f"legacy:{key}" for key in legacy}
    assert all(run["exit_code"] is None for run in imported.values())
    # facts only: a last-message file means the run ended; a fresh log means it is alive; otherwise unknown
    done = imported["legacy:harness_feedback"]
    assert done["status"] == "done" and done["finished"] and "退出码未记录" in done["status_basis"]
    assert imported["legacy:step2_appearance_gate"]["status"] == "running"
    assert imported["legacy:refine1"]["status"] == "unknown" and imported["legacy:refine1"]["started"] is None
    stale = project / "orders/codex_step2.log"
    os.utime(stale, (time.time() - 3600, time.time() - 3600))
    again = {run["id"]: run for run in data.run_list()["runs"] if run["legacy"]}
    assert again["legacy:step2_appearance_gate"]["status"] == "unknown"
    info = data.run("0", "legacy:harness_feedback")
    assert info["model"] == "gpt-test" and info["effort"] == "high"
    assert info["source_files"]["log"] == str(log) and info["source_files"]["last_message"] == str(last)
    refine = data.run("0", "legacy:refine1")
    assert refine["source_files"]["report"] == str(report) and "任务补充" in refine["addendum_html"]
    assert before == {path.name: path.read_bytes() for path in (project / "orders").iterdir() if path.is_file()}


def test_markdown_formats_tables_and_escapes_html():
    text = """## 标题

| 顺序 | 内容 |
| --- | --- |
| 1 | **量测** 和 `a < b` |
| 2 | [危险](javascript:alert) <img src=x> |

一段话。

1. 第一项
2. [资料](https://example.com/a?x=1&y=2)

- 另外一项

```python
<script>alert(1)</script>
```
"""
    rendered = markdown.render(text, step_status={"1": "已验收"})
    for expected in ("<h2", "<table>", "<th>状态</th>", "<td>已验收</td>", "<td>未开始</td>",
                     "<strong>量测</strong>", "<code>a &lt; b</code>", "<p>一段话。</p>",
                     "<ol", "<ul", "a?x=1&amp;y=2", "<pre><code>&lt;script&gt;"):
        assert expected in rendered
    assert "<img" not in rendered and "javascript:" not in rendered and "<script>" not in rendered


def test_lessons_preserve_links_and_proposal_status(workspace):
    repo, _ = workspace
    data = Data(repo, project_roots(repo))
    assert {row["group"] for row in data.lessons("")["lessons"]} == {"通用", "专用"}
    rows = data.lessons("轨迹")["lessons"]
    assert len(rows) == 1
    assert "test+data.txt" in rows[0]["columns"][0]["html"]
    assert "anchor=" in rows[0]["columns"][2]["html"]
    assert data.proposals()["proposals"][0]["documents"][0]["name"] == "README.md"
    name = "docs/proposals/demo/README.md"
    assert data.document("1", name)["html"].count("未开始") == 2
    write_json(repo, "docs/proposals/demo/status.json", {"1": "已验收"})
    rendered = data.document("1", name)["html"]
    assert rendered.count("未开始") == 1 and "已验收" in rendered


@pytest.mark.parametrize("name", ["../secret.md", r"..\secret.md", "C:/secret.md", "/etc/secret.md",
                                  "x/../../../secret.md", "order.md:payload", ".git/config"])
def test_traversal_rejected(workspace, name):
    repo, _ = workspace
    data = Data(repo, project_roots(repo))
    with pytest.raises(OutsideRoot):
        data.document("0", name)


def test_external_symlink_stays_outside_api(workspace, tmp_path):
    repo, project = workspace
    secret = write(tmp_path, "outside.md", "# 不应读取")
    try:
        (project / "escape.md").symlink_to(secret)
        (project / "orders/first/report.md").unlink()
        (project / "orders/first/report.md").symlink_to(secret)
    except OSError:
        pytest.skip("当前 Windows 会话无法创建符号链接")
    data = Data(repo, project_roots(repo))
    with pytest.raises(OutsideRoot):
        data.document("0", "escape.md")
    assert data.run("0", "first")["report"] == ""


@pytest.fixture
def http(workspace):
    repo, _ = workspace
    with make_server(repo, project_roots(repo), 0) as server:
        worker = threading.Thread(target=server.serve_forever)
        worker.start()
        assert server.server_address[0] == "127.0.0.1"

        def fetch(path, params=None, **kwargs):
            url = f"http://127.0.0.1:{server.server_port}{path}"
            if params:
                url += "?" + urlencode(params)
            return urlopen(Request(url, **kwargs), timeout=5)

        try:
            yield fetch
        finally:
            server.shutdown()
            worker.join()


def test_page_and_api(http):
    with http("/") as response:
        assert "机构工作台" in response.read().decode()
        assert "default-src 'none'" in response.headers["Content-Security-Policy"]
    assert json.load(http("/api/projects"))["viewer"].startswith("/#document?")
    assert json.load(http("/api/runs"))["runs"][0]["title"] == "示例任务"
    assert len(json.load(http("/api/run", {"project": 0, "id": "first"}))["log"]) == 40
    assert json.load(http("/api/entry", {"id": "native.captured-hinge"}))["coverage"]
    assert json.load(http("/api/lessons", {"q": "折叠"}))["lessons"][0]["group"] == "专用"
    assert json.load(http("/api/proposals"))["project"] == 1
    assert "零件对 A/B" in json.load(http("/api/document", {"project": 1, "path": "evidence/test data.txt"}))["html"]
    for route, params, kwargs, code in (
        ("/api/document", {"project": 0, "path": "..\\outside.md"}, {}, 403),
        ("/api/run", {"project": 0, "id": "../first"}, {}, 403),
        ("/api/entry", {"id": "missing"}, {}, 404),
        ("/api/library", {"tier": "missing"}, {}, 400),
        ("/api/runs", {}, {"headers": {"Host": "elsewhere.test"}}, 403),
        ("/api/runs", {}, {"method": "POST"}, 405),
    ):
        with pytest.raises(HTTPError) as rejected:
            http(route, params, **kwargs)
        assert rejected.value.code == code


def test_tag_search_and_tier_through_api(http):
    result = json.load(http("/api/library", {"q": "翻折"}))
    assert "翻折" in result["use_tags"] and result["count"] == len(result["entries"]) > 0
    assert all("翻折" in entry["uses"] for entry in result["entries"])
    filtered = json.load(http("/api/library", {"q": "翻折", "tier": "native_template"}))
    assert 0 < filtered["count"] < result["count"]
    assert all(entry["tier"] == "native_template" for entry in filtered["entries"])


def git_command(root, *args):
    subprocess.run(["git", *args], cwd=root, capture_output=True, check=True, timeout=15)


def setup_git(root):
    git_command(root, "init", "-q")
    git_command(root, "add", ".")
    commit(root, "initial")


def commit(root, message):
    git_command(root, "-c", "user.name=Workbench Test", "-c", "user.email=test@example.invalid",
                "-c", "commit.gpgsign=false", "commit", "-qm", message)


def test_git_baseline_compares_dirty_files_and_commits(tmp_path):
    write(tmp_path, "sub/changed.txt", "original")
    write(tmp_path, "sub/existing.txt", "original")
    write(tmp_path, "sub/committed.txt", "original")
    setup_git(tmp_path)
    write(tmp_path, "sub/existing.txt", "older edit")
    write(tmp_path, "sub/changed.txt", "older edit")
    cwd = tmp_path / "sub"
    baseline = snapshot(cwd)
    write(tmp_path, "sub/changed.txt", "new edit")
    write(tmp_path, "sub/new.txt", "new")
    write(tmp_path, "sub/committed.txt", "new")
    write(tmp_path, "outside.txt", "out of scope")
    git_command(tmp_path, "add", "sub/committed.txt")
    commit(tmp_path, "during run")
    result = changes(cwd, baseline)
    assert result["files"] == ["sub/changed.txt", "sub/committed.txt", "sub/new.txt"]
    assert "committed.txt" in result["stat"] and "existing.txt" not in result["stat"]


def fake_codex(root, exit_code, wait):
    if os.name == "nt":
        if not shutil.which("node.exe"):
            pytest.skip("Windows 测试用 npm 形式模拟 Codex，需要本地 Node")
        write(root, "codex.cmd", "@echo off\nexit /b 49\n")
        write(root, "node_modules/@openai/codex/bin/codex.js", f"""
const fs = require('fs');
const args = process.argv.slice(2);
console.log(JSON.stringify(args));
console.log(fs.readFileSync(0, 'utf8'));
fs.writeFileSync(args[args.indexOf('-o') + 1], '模拟完成');
fs.writeFileSync('changed.txt', 'new content');
const timer = setInterval(() => {{
  if ({str(not wait).lower()} || fs.existsSync('allow-exit')) {{
    clearInterval(timer);
    process.exitCode = {exit_code};
  }}
}}, 30);
""")
    else:
        executable = write(root, "codex", f"""#!/usr/bin/env python3
import json, sys, time
from pathlib import Path
args = sys.argv[1:]
print(json.dumps(args), flush=True)
print(sys.stdin.buffer.read().decode('utf-8'), flush=True)
Path(args[args.index('-o') + 1]).write_text('模拟完成', encoding='utf-8')
Path('changed.txt').write_text('new content')
while {wait} and not Path('allow-exit').exists():
    time.sleep(.03)
raise SystemExit({exit_code})
""")
        executable.chmod(0o755)


@pytest.mark.parametrize(("repo", "exit_code"), [(True, 0), (False, 4)])
def test_detached_cli_dispatch_with_fake_codex(tmp_path, repo, exit_code):
    project = tmp_path / "project"
    order = write(project, "instruction.md", "# 模拟任务\n\n验证标准输入。")
    if repo:
        setup_git(project)
    bin_dir = tmp_path / "bin"
    fake_codex(bin_dir, exit_code, wait=True)
    env = {**os.environ, "PYTHONPATH": str(REPO / "src"), "PYTHONUTF8": "1",
           "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}
    response = subprocess.run(
        [sys.executable, "-m", "mechharness", "workbench", "dispatch",
         "--project", str(project), "--order", str(order), "--cd", str(project),
         "--model", "fake-model", "--effort", "xhigh"],
        env=env, capture_output=True, encoding="utf-8", timeout=20, check=True,
    )
    launch = json.loads(response.stdout)
    run = Path(launch["run_dir"])
    data = Data(REPO, (project, REPO))
    try:
        assert launch["pid"] > 0 and launch["watcher_pid"] != launch["pid"]
        assert data.run("0", run.name)["status"] == "running"
    finally:
        write(project, "allow-exit", "")
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        meta = json.loads((run / "run.json").read_text(encoding="utf-8"))
        if meta["finished"]:
            break
        time.sleep(0.05)
    detail = data.run("0", run.name)
    assert meta["finished"] and detail["exit_code"] == exit_code
    assert detail["status"] == ("done" if exit_code == 0 else "failed")
    args = json.loads(detail["log"][0])
    assert args[0:3] == ["exec", "-m", "fake-model"]
    assert 'model_reasoning_effort="xhigh"' in args and 'service_tier="standard"' in args
    assert args[args.index("-s") + 1] == "workspace-write"
    assert args[args.index("--add-dir") + 1] == "D:/Temp"
    assert ("--skip-git-repo-check" in args) is not repo and args[-1] == "-"
    assert "验证标准输入。" in detail["log"] and detail["last_message"] == "模拟完成"
    assert detail["git"]["available"] is repo
    if repo:
        assert "changed.txt" in detail["git"]["files"]
        assert not any(path.startswith("orders/") for path in detail["git"]["files"])
        write(project, "later.txt", "写于任务完成之后")
        assert "later.txt" not in data.run("0", run.name)["git"]["files"]


def test_deliverables_listing_and_media(workspace, http):
    repo, project = workspace
    release = project / "releases/v1"
    write(release, "NOTE.md", "# 第一版\n\n留档说明")
    (release / "film").mkdir(parents=True)
    video = bytes(range(256)) * 40
    (release / "film/demo.mp4").write_bytes(video)
    (release / "preview").mkdir()
    (release / "preview/sheet.jpg").write_bytes(b"\xff\xd8jpeg")
    write(release, "model/part.step", "ISO-10303-21;")
    write(release, "notes.txt", "不在分类里")
    write_json(project, "checks/path.json", {"status": "fail", "frames_checked": 3, "frames_total": 9,
                                              "hits": [1, 2], "limit_violations": [], "ground": []})
    write_json(project, "checks/other.json", {"no": "status"})
    (project / "notes/demo").mkdir(parents=True)
    (project / "notes/demo/sheet.jpg").write_bytes(b"\xff\xd8jpeg")
    before = sorted(p.as_posix() for p in project.rglob("*"))

    listing = json.load(http("/api/deliverables"))["projects"][0]
    version = listing["releases"][0]
    assert version["name"] == "v1" and "留档说明" in version["note_html"]
    assert [v["path"] for v in version["videos"]] == ["releases/v1/film/demo.mp4"]
    assert [i["name"] for i in version["images"]] == ["sheet.jpg"]
    assert [m["name"] for m in version["models"]] == ["part.step"]
    assert len(listing["checks"]) == 1
    check = listing["checks"][0]
    assert (check["name"], check["status"], check["frames_checked"], check["frames_total"], check["hits"],
            check["limit_violations"], check["ground"]) == ("path.json", "fail", 3, 9, 2, 0, 0)
    assert [p["path"] for p in listing["previews"]] == ["notes/demo/sheet.jpg"]

    params = {"project": 0, "path": "releases/v1/film/demo.mp4"}
    whole = http("/file", params)
    assert whole.status == 200 and whole.headers["Content-Type"] == "video/mp4" and whole.read() == video
    part = http("/file", params, headers={"Range": "bytes=100-199"})
    assert part.status == 206 and part.headers["Content-Range"] == f"bytes 100-199/{len(video)}"
    assert part.read() == video[100:200]
    tail_part = http("/file", params, headers={"Range": "bytes=-16"})
    assert tail_part.status == 206 and tail_part.read() == video[-16:]
    with pytest.raises(HTTPError) as beyond:
        http("/file", params, headers={"Range": f"bytes={len(video)}-"})
    assert beyond.value.code == 416
    for bad in ("releases/v1/model/part.step", "releases/v1/NOTE.md", "../repo/config/workbench.json",
                "C:/Windows/win.ini"):
        with pytest.raises(HTTPError) as refused:
            http("/file", {"project": 0, "path": bad})
        assert refused.value.code == 403
    with pytest.raises(HTTPError) as missing:
        http("/file", {"project": 0, "path": "releases/v1/film/none.mp4"})
    assert missing.value.code == 404
    assert before == sorted(p.as_posix() for p in project.rglob("*"))      # read-only


def test_library_entry_links_to_project_deliverables(workspace):
    repo, project = workspace
    catalog = json.loads((repo / "methods/mechanism-library/catalog.json").read_text(encoding="utf-8"))
    entry = next(e for e in catalog["entries"] if e["id"].startswith("reference.demo3"))
    entry["source"]["path"] = str(project / "cad/limbs.py")
    write_json(repo, "methods/mechanism-library/catalog.json", catalog)
    data = Data(repo, project_roots(repo))
    assert data.entry(entry["id"])["deliverables"] == "/#observe?project=0&tab=deliverables"
    native = next(e for e in catalog["entries"] if e["tier"] == "native_template")
    assert "deliverables" not in data.entry(native["id"])
