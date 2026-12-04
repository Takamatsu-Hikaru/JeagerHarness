"""The reading guide may only name files, functions and tools that exist."""

import importlib.util
from pathlib import Path


def _checker():
    script = Path(__file__).resolve().parents[1] / "scripts" / "check_reading_guide.py"
    spec = importlib.util.spec_from_file_location("check_reading_guide", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_reading_guide_names_exist():
    assert _checker().check() == []


def test_checker_flags_names_that_do_not_exist(tmp_path, monkeypatch):
    module = _checker()
    fake = tmp_path / "guide.md"
    lines = [
        "`backend.no_such_function` `Store.no_such_method` `_no_such_helper` `no/such/file.py`",
        "`store.py`（7）",
        "工具名：build、nothing。",
    ]
    fake.write_text(chr(10).join(lines), encoding="utf-8")
    monkeypatch.setattr(module, "GUIDE", fake)
    problems = module.check()
    for expected in ("function not found: backend.no_such_function", "method not found: Store.no_such_method",
                     "private helper not found: _no_such_helper", "path not found: no/such/file.py"):
        assert expected in problems
    assert any(p.startswith("line count for store.py") for p in problems)
    assert any(p.startswith("MCP tools differ") for p in problems)
